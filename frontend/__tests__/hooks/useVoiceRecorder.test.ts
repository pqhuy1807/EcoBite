import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MAX_AUDIO_SIZE_BYTES, useVoiceRecorder, validateAudioFile } from '@/hooks/useVoiceRecorder';

class MockMediaRecorder {
    static isTypeSupported = vi.fn(
        (mime: string): boolean => mime === 'audio/webm;codecs=opus'
    );
    static lastInstance: MockMediaRecorder | null = null;

    state: 'inactive' | 'recording' | 'paused' = 'inactive';
    mimeType: string;
    ondataavailable: ((event: { data: Blob }) => void) | null = null;
    onstop: (() => void) | null = null;
    onerror: ((event: unknown) => void) | null = null;
    private mockBlobSize = 1024;

    constructor(_stream: MediaStream, options?: { mimeType?: string }) {
        this.mimeType = options?.mimeType || 'audio/webm';
        MockMediaRecorder.lastInstance = this;
    }

    setMockBlobSize(bytes: number) {
        this.mockBlobSize = bytes;
    }

    start() {
        this.state = 'recording';
    }

    stop() {
        if (this.state === 'inactive') return;
        this.state = 'inactive';
        const chunk = new Blob([new Uint8Array(this.mockBlobSize)], {
            type: this.mimeType,
        });
        this.ondataavailable?.({ data: chunk });
        this.onstop?.();
    }
}

describe('useVoiceRecorder', () => {
    const stopTrackMock = vi.fn();
    const getUserMediaMock = vi.fn();

    beforeEach(() => {
        vi.useFakeTimers();
        stopTrackMock.mockReset();
        getUserMediaMock.mockReset();
        MockMediaRecorder.lastInstance = null;
        MockMediaRecorder.isTypeSupported = vi.fn(
            (mime: string): boolean => mime === 'audio/webm;codecs=opus'
        );

        getUserMediaMock.mockResolvedValue({
            getTracks: () => [{ stop: stopTrackMock }],
        } as unknown as MediaStream);

        Object.defineProperty(globalThis, 'MediaRecorder', {
            writable: true,
            configurable: true,
            value: MockMediaRecorder,
        });

        Object.defineProperty(navigator, 'mediaDevices', {
            writable: true,
            configurable: true,
            value: {
                getUserMedia: getUserMediaMock,
            },
        });

        if (!URL.createObjectURL) {
            Object.defineProperty(URL, 'createObjectURL', {
                writable: true,
                configurable: true,
                value: vi.fn(() => 'blob:mock-audio-url'),
            });
        }
        if (!URL.revokeObjectURL) {
            Object.defineProperty(URL, 'revokeObjectURL', {
                writable: true,
                configurable: true,
                value: vi.fn(),
            });
        }
    });

    afterEach(() => {
        vi.useRealTimers();
    });

    it('thương lượng codec từ audio/webm;codecs=opus xuống audio/mp4 và ghi âm hoàn chỉnh', async () => {
        MockMediaRecorder.isTypeSupported = vi.fn(
            (mime: string): boolean => mime === 'audio/mp4'
        );

        const { result } = renderHook(() => useVoiceRecorder());

        await act(async () => {
            await result.current.startRecording();
        });

        expect(getUserMediaMock).toHaveBeenCalledWith({ audio: true });
        expect(result.current.isRecording).toBe(true);
        expect(result.current.mimeType).toBe('audio/mp4');

        act(() => {
            result.current.stopRecording();
        });

        expect(result.current.isRecording).toBe(false);
        expect(result.current.status).toBe('stopped');
        expect(result.current.audioBlob).not.toBeNull();
        expect(stopTrackMock).toHaveBeenCalledTimes(1);
    });

    it('tự động dừng ghi âm khi chạm ngưỡng tối đa 60 giây', async () => {
        const { result } = renderHook(() => useVoiceRecorder());

        await act(async () => {
            await result.current.startRecording();
        });

        expect(result.current.isRecording).toBe(true);

        await act(async () => {
            await vi.advanceTimersByTimeAsync(60_000);
        });

        expect(result.current.isRecording).toBe(false);
        expect(result.current.status).toBe('stopped');
        expect(result.current.audioBlob).not.toBeNull();
        expect(stopTrackMock).toHaveBeenCalled();
    });

    it('từ chối tệp ghi âm hoặc tải lên vượt quá 10 MB', async () => {
        const { result } = renderHook(() => useVoiceRecorder());

        await act(async () => {
            await result.current.startRecording();
        });

        MockMediaRecorder.lastInstance?.setMockBlobSize(MAX_AUDIO_SIZE_BYTES + 1024);

        act(() => {
            result.current.stopRecording();
        });

        expect(result.current.errorCode).toBe('FILE_TOO_LARGE');
        expect(result.current.audioBlob).toBeNull();
        expect(result.current.error).toContain('10 MB');

        const hugeFile = new File(
            [new Uint8Array(MAX_AUDIO_SIZE_BYTES + 1)],
            'huge.webm',
            { type: 'audio/webm' }
        );
        expect(validateAudioFile(hugeFile)).toContain('10 MB');
    });

    it('hiển thị trạng thái lỗi rõ ràng khi bị từ chối quyền Microphone (NotAllowedError)', async () => {
        const permissionErr = new Error('Permission denied');
        permissionErr.name = 'NotAllowedError';
        getUserMediaMock.mockRejectedValueOnce(permissionErr);

        const { result } = renderHook(() => useVoiceRecorder());

        await act(async () => {
            await result.current.startRecording();
        });

        expect(result.current.status).toBe('error');
        expect(result.current.errorCode).toBe('PERMISSION_DENIED');
        expect(result.current.error).toMatch(/Microphone|micro/i);
    });

    it('dọn dẹp các stream tracks khi unmount giữa lúc đang ghi âm', async () => {
        const { result, unmount } = renderHook(() => useVoiceRecorder());

        await act(async () => {
            await result.current.startRecording();
        });

        expect(stopTrackMock).not.toHaveBeenCalled();
        unmount();
        expect(stopTrackMock).toHaveBeenCalledTimes(1);
    });

    it('xử lý các nhánh UNSUPPORTED, NO_MICROPHONE, UNKNOWN, recorder.onerror và resetRecording', async () => {
        // NotFoundError -> NO_MICROPHONE
        const notFound = new Error('No mic');
        notFound.name = 'NotFoundError';
        getUserMediaMock.mockRejectedValueOnce(notFound);

        const { result } = renderHook(() => useVoiceRecorder());
        await act(async () => {
            await result.current.startRecording();
        });
        expect(result.current.errorCode).toBe('NO_MICROPHONE');

        // Generic error -> UNKNOWN
        getUserMediaMock.mockRejectedValueOnce(new Error('Hardware busy'));
        await act(async () => {
            await result.current.startRecording();
        });
        expect(result.current.errorCode).toBe('UNKNOWN');

        // Trigger recorder.onerror then resetRecording
        await act(async () => {
            await result.current.startRecording();
        });
        act(() => {
            MockMediaRecorder.lastInstance?.onerror?.(new Event('error'));
        });
        expect(result.current.errorCode).toBe('UNKNOWN');

        act(() => {
            result.current.resetRecording();
        });
        expect(result.current.status).toBe('idle');
        expect(result.current.audioBlob).toBeNull();

        // Unsupported MediaRecorder
        Object.defineProperty(globalThis, 'MediaRecorder', {
            writable: true,
            configurable: true,
            value: undefined,
        });
        const unsupported = renderHook(() => useVoiceRecorder());
        expect(unsupported.result.current.isSupported).toBe(false);
        await act(async () => {
            await unsupported.result.current.startRecording();
        });
        expect(unsupported.result.current.errorCode).toBe('UNSUPPORTED');
    });
});
