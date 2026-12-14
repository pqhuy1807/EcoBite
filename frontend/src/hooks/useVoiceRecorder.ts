'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

export const MAX_RECORDING_SECONDS = 60;
export const MAX_AUDIO_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

const PREFERRED_MIME_TYPES = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/mp4',
    'audio/wav',
] as const;

export type VoiceRecorderStatus = 'idle' | 'recording' | 'stopped' | 'error';

export type VoiceRecorderErrorCode =
    | 'PERMISSION_DENIED'
    | 'UNSUPPORTED'
    | 'FILE_TOO_LARGE'
    | 'NO_MICROPHONE'
    | 'UNKNOWN';

export function validateAudioFile(file: File | Blob): string | null {
    if (file.size > MAX_AUDIO_SIZE_BYTES) {
        const sizeMb = (file.size / (1024 * 1024)).toFixed(1);
        return `Tệp âm thanh (${sizeMb} MB) vượt quá giới hạn tối đa 10 MB. Vui lòng thu ngắn hơn hoặc nhập mô tả bằng chữ.`;
    }
    return null;
}

export function negotiateAudioMimeType(): string | null {
    if (typeof MediaRecorder === 'undefined') return null;
    if (typeof MediaRecorder.isTypeSupported !== 'function') return null;

    for (const candidate of PREFERRED_MIME_TYPES) {
        if (MediaRecorder.isTypeSupported(candidate)) {
            return candidate;
        }
    }
    return null;
}

function stopStreamTracks(stream: MediaStream | null): void {
    if (!stream) return;
    stream.getTracks().forEach((track) => {
        try {
            track.stop();
        } catch {
            // Ignore track stop errors during cleanup
        }
    });
}

export function useVoiceRecorder() {
    const [status, setStatus] = useState<VoiceRecorderStatus>('idle');
    const [elapsedSeconds, setElapsedSeconds] = useState(0);
    const [mimeType, setMimeType] = useState<string | null>(null);
    const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
    const [audioUrl, setAudioUrl] = useState<string | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [errorCode, setErrorCode] = useState<VoiceRecorderErrorCode | null>(null);

    const recorderRef = useRef<MediaRecorder | null>(null);
    const streamRef = useRef<MediaStream | null>(null);
    const chunksRef = useRef<BlobPart[]>([]);
    const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const elapsedRef = useRef(0);
    const audioUrlRef = useRef<string | null>(null);

    const isSupported =
        typeof navigator !== 'undefined' &&
        Boolean(navigator.mediaDevices?.getUserMedia) &&
        typeof MediaRecorder !== 'undefined';

    const clearTimer = useCallback(() => {
        if (timerRef.current !== null) {
            clearInterval(timerRef.current);
            timerRef.current = null;
        }
    }, []);

    const revokeCurrentAudioUrl = useCallback(() => {
        if (audioUrlRef.current && typeof URL !== 'undefined' && URL.revokeObjectURL) {
            URL.revokeObjectURL(audioUrlRef.current);
            audioUrlRef.current = null;
        }
        setAudioUrl(null);
    }, []);

    const stopRecording = useCallback(() => {
        clearTimer();
        const recorder = recorderRef.current;
        if (recorder && recorder.state !== 'inactive') {
            recorder.stop();
        } else {
            stopStreamTracks(streamRef.current);
            streamRef.current = null;
        }
    }, [clearTimer]);

    const resetRecording = useCallback(() => {
        clearTimer();
        if (recorderRef.current && recorderRef.current.state !== 'inactive') {
            recorderRef.current.onstop = null;
            recorderRef.current.stop();
        }
        recorderRef.current = null;
        stopStreamTracks(streamRef.current);
        streamRef.current = null;
        chunksRef.current = [];
        elapsedRef.current = 0;
        revokeCurrentAudioUrl();
        setElapsedSeconds(0);
        setMimeType(null);
        setAudioBlob(null);
        setError(null);
        setErrorCode(null);
        setStatus('idle');
    }, [clearTimer, revokeCurrentAudioUrl]);

    const startRecording = useCallback(async () => {
        if (
            typeof navigator === 'undefined' ||
            !navigator.mediaDevices?.getUserMedia ||
            typeof MediaRecorder === 'undefined'
        ) {
            setStatus('error');
            setErrorCode('UNSUPPORTED');
            setError(
                'Trình duyệt hiện tại không hỗ trợ ghi âm trực tiếp. Vui lòng tải tệp âm thanh hoặc nhập văn bản.'
            );
            return;
        }

        clearTimer();
        revokeCurrentAudioUrl();
        setError(null);
        setErrorCode(null);
        setAudioBlob(null);
        setElapsedSeconds(0);
        elapsedRef.current = 0;
        chunksRef.current = [];

        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            streamRef.current = stream;

            const negotiatedMime = negotiateAudioMimeType();
            const recorder = negotiatedMime
                ? new MediaRecorder(stream, { mimeType: negotiatedMime })
                : new MediaRecorder(stream);

            const resolvedMime = negotiatedMime || recorder.mimeType || 'audio/webm';
            if (resolvedMime.toLowerCase().includes('ogg')) {
                stopStreamTracks(stream);
                streamRef.current = null;
                setStatus('error');
                setErrorCode('UNSUPPORTED');
                setError(
                    'Trình duyệt chỉ hỗ trợ định dạng âm thanh .ogg chưa tương thích. Vui lòng tải tệp .webm/.m4a/.mp3/.wav hoặc nhập văn bản.'
                );
                return;
            }
            setMimeType(resolvedMime);
            recorderRef.current = recorder;

            recorder.ondataavailable = (event: BlobEvent) => {
                if (event.data && event.data.size > 0) {
                    chunksRef.current.push(event.data);
                }
            };

            recorder.onstop = () => {
                clearTimer();
                stopStreamTracks(streamRef.current);
                streamRef.current = null;
                recorderRef.current = null;

                const finalBlob = new Blob(chunksRef.current, { type: resolvedMime });
                const sizeError = validateAudioFile(finalBlob);
                if (sizeError) {
                    setAudioBlob(null);
                    setStatus('error');
                    setErrorCode('FILE_TOO_LARGE');
                    setError(sizeError);
                    return;
                }

                setAudioBlob(finalBlob);
                if (typeof URL !== 'undefined' && URL.createObjectURL) {
                    const objectUrl = URL.createObjectURL(finalBlob);
                    audioUrlRef.current = objectUrl;
                    setAudioUrl(objectUrl);
                }
                setStatus('stopped');
            };

            recorder.onerror = () => {
                clearTimer();
                stopStreamTracks(streamRef.current);
                streamRef.current = null;
                recorderRef.current = null;
                setStatus('error');
                setErrorCode('UNKNOWN');
                setError('Đã xảy ra lỗi khi thu âm. Vui lòng thử lại hoặc nhập văn bản.');
            };

            recorder.start();
            setStatus('recording');

            timerRef.current = setInterval(() => {
                elapsedRef.current += 1;
                setElapsedSeconds(elapsedRef.current);
                if (elapsedRef.current >= MAX_RECORDING_SECONDS) {
                    stopRecording();
                }
            }, 1000);
        } catch (err: unknown) {
            clearTimer();
            stopStreamTracks(streamRef.current);
            streamRef.current = null;

            const errName = err instanceof Error ? err.name : '';
            if (errName === 'NotAllowedError' || errName === 'PermissionDeniedError') {
                setStatus('error');
                setErrorCode('PERMISSION_DENIED');
                setError(
                    'Trình duyệt chưa được cấp quyền Microphone. Vui lòng bật quyền micro hoặc dùng ô nhập mô tả bằng chữ.'
                );
                return;
            }
            if (errName === 'NotFoundError' || errName === 'DevicesNotFoundError') {
                setStatus('error');
                setErrorCode('NO_MICROPHONE');
                setError('Không tìm thấy thiết bị microphone khả dụng.');
                return;
            }

            setStatus('error');
            setErrorCode('UNKNOWN');
            setError('Không thể khởi động ghi âm. Vui lòng thử lại hoặc nhập văn bản.');
        }
    }, [clearTimer, revokeCurrentAudioUrl, stopRecording]);

    useEffect(() => {
        return () => {
            clearTimer();
            if (recorderRef.current && recorderRef.current.state !== 'inactive') {
                recorderRef.current.onstop = null;
                recorderRef.current.stop();
            }
            stopStreamTracks(streamRef.current);
            streamRef.current = null;
            if (audioUrlRef.current && typeof URL !== 'undefined' && URL.revokeObjectURL) {
                URL.revokeObjectURL(audioUrlRef.current);
            }
        };
    }, [clearTimer]);

    return {
        isRecording: status === 'recording',
        isSupported,
        status,
        elapsedSeconds,
        maxSeconds: MAX_RECORDING_SECONDS,
        mimeType,
        audioBlob,
        audioUrl,
        error,
        errorCode,
        startRecording,
        stopRecording,
        resetRecording,
    };
}
