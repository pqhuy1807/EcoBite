'use client';

import React, { useRef, useState } from 'react';
import {
    AlertTriangle,
    FileAudio,
    Mic,
    RotateCcw,
    Sparkles,
    Square,
    Upload,
} from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { useVoiceRecorder, validateAudioFile } from '@/hooks/useVoiceRecorder';
import { extractApiErrorMessage } from '@/lib/api-client';
import { mlService } from '@/services/ml.service';
import type { QuickPostExtractionResponse } from '@/types/api';

interface VoiceQuickPostPanelProps {
    onExtracted: (result: QuickPostExtractionResponse, sourceText: string) => void;
    onFallbackToManual: (preservedText: string) => void;
}

const SAMPLE_PROMPT =
    'Hôm nay quán dư 5 tô bún bò Huế đặc biệt bán 25k, 3 ổ bánh mì chả lụa, nhận món từ 17h30 đến 21h';

function formatTimer(seconds: number): string {
    const mins = Math.floor(seconds / 60)
        .toString()
        .padStart(2, '0');
    const secs = (seconds % 60).toString().padStart(2, '0');
    return `${mins}:${secs}`;
}

function getHttpStatus(err: unknown): number | undefined {
    return (err as { response?: { status?: number } })?.response?.status;
}

export function VoiceQuickPostPanel({
    onExtracted,
    onFallbackToManual,
}: VoiceQuickPostPanelProps) {
    const {
        isRecording,
        isSupported,
        elapsedSeconds,
        maxSeconds,
        audioBlob,
        audioUrl,
        error: recorderError,
        startRecording,
        stopRecording,
        resetRecording,
    } = useVoiceRecorder();

    const fileInputRef = useRef<HTMLInputElement | null>(null);
    const [uploadedFile, setUploadedFile] = useState<File | null>(null);
    const [rawText, setRawText] = useState('');
    const [submitting, setSubmitting] = useState(false);
    const [errorBanner, setErrorBanner] = useState<string | null>(null);

    const hasAudioInput = Boolean(uploadedFile || audioBlob);
    const canSubmit = !submitting && !isRecording && (hasAudioInput || rawText.trim().length > 0);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        setErrorBanner(null);
        const file = e.target.files?.[0];
        if (!file) return;

        const sizeErr = validateAudioFile(file);
        if (sizeErr) {
            setErrorBanner(sizeErr);
            setUploadedFile(null);
            if (fileInputRef.current) {
                fileInputRef.current.value = '';
            }
            return;
        }

        resetRecording();
        setUploadedFile(file);
    };

    const handleClearAudio = () => {
        setUploadedFile(null);
        resetRecording();
        if (fileInputRef.current) {
            fileInputRef.current.value = '';
        }
    };

    const handleAnalyze = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!canSubmit) return;

        setSubmitting(true);
        setErrorBanner(null);

        try {
            const response = await mlService.parseDishNlp({
                audioFile: uploadedFile,
                audioBlob: uploadedFile ? null : audioBlob,
                rawText: rawText.trim() || undefined,
            });
            onExtracted(response, rawText.trim());
        } catch (err: unknown) {
            const status = getHttpStatus(err);
            if (status === 503) {
                setErrorBanner(
                    'Dịch vụ AI Quick-Post đang tạm quá tải hoặc mất kết nối (503). Hệ thống đã chuyển sang chế độ nhập thủ công và giữ nguyên ghi chú của bạn.'
                );
                onFallbackToManual(rawText.trim());
            } else {
                setErrorBanner(
                    extractApiErrorMessage(
                        err,
                        'Không thể phân tích nội dung món dư. Vui lòng thử lại hoặc chuyển sang nhập thủ công.'
                    )
                );
            }
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Card className="border-emerald-200 bg-gradient-to-br from-emerald-50/60 via-white to-white p-5">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                <div>
                    <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                        <Sparkles className="h-3.5 w-3.5" />
                        AI-1 Quick-Post • Giọng nói / Văn bản tiếng Việt
                    </div>
                    <h2 className="mt-2 text-lg font-bold text-gray-900">
                        Đọc hoặc mô tả nhanh các lô món dư cuối ca
                    </h2>
                    <p className="mt-0.5 text-xs text-gray-600">
                        AI tự động bóc tách số lượng, giá xả, khung giờ nhận và cảnh báo dị ứng 2 tầng để bạn rà soát trước khi mở bán.
                    </p>
                </div>

                <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => onFallbackToManual(rawText.trim())}
                >
                    Nhập thủ công thay thế →
                </Button>
            </div>

            <form onSubmit={handleAnalyze} className="space-y-4">
                {/* Khu vực ghi âm / chọn tệp âm thanh */}
                <div className="rounded-xl border border-gray-200 bg-white p-4">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2.5">
                            {!isRecording ? (
                                <Button
                                    type="button"
                                    variant="primary"
                                    disabled={!isSupported || submitting}
                                    onClick={() => {
                                        setUploadedFile(null);
                                        setErrorBanner(null);
                                        void startRecording();
                                    }}
                                >
                                    <Mic className="mr-2 h-4 w-4" />
                                    Bắt đầu ghi âm (tối đa {maxSeconds}s)
                                </Button>
                            ) : (
                                <Button
                                    type="button"
                                    variant="danger"
                                    onClick={stopRecording}
                                >
                                    <Square className="mr-2 h-4 w-4" />
                                    Dừng ghi âm ({formatTimer(elapsedSeconds)} / 01:00)
                                </Button>
                            )}

                            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-gray-300 bg-white px-3 py-2 text-xs font-medium text-gray-700 hover:bg-gray-50">
                                <Upload className="h-3.5 w-3.5" />
                                <span>Tải tệp âm thanh</span>
                                <input
                                    ref={fileInputRef}
                                    type="file"
                                    accept=".webm,.m4a,.mp3,.wav,audio/*"
                                    onChange={handleFileChange}
                                    className="hidden"
                                />
                            </label>
                        </div>

                        {hasAudioInput && !isRecording && (
                            <button
                                type="button"
                                onClick={handleClearAudio}
                                className="inline-flex items-center gap-1 text-xs font-medium text-gray-500 hover:text-red-600"
                            >
                                <RotateCcw className="h-3.5 w-3.5" />
                                Xóa âm thanh
                            </button>
                        )}
                    </div>

                    {isRecording && (
                        <div className="mt-3 flex items-center gap-2 text-xs font-semibold text-red-600">
                            <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-red-600" />
                            <span>Đang thu âm... Tự động dừng sau 60 giây.</span>
                        </div>
                    )}

                    {uploadedFile && (
                        <div className="mt-3 flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                            <FileAudio className="h-4 w-4 shrink-0" />
                            <span className="truncate font-medium">
                                Đã chọn tệp: {uploadedFile.name} (
                                {(uploadedFile.size / 1024).toFixed(0)} KB)
                            </span>
                        </div>
                    )}

                    {!uploadedFile && audioBlob && (
                        <div className="mt-3 space-y-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                            <div className="flex items-center justify-between">
                                <span className="font-medium">
                                    Đã ghi âm xong ({formatTimer(elapsedSeconds)}) •{' '}
                                    {(audioBlob.size / 1024).toFixed(0)} KB
                                </span>
                            </div>
                            {audioUrl && (
                                <audio controls src={audioUrl} className="h-8 w-full" />
                            )}
                        </div>
                    )}
                </div>

                {/* Ô mô tả bằng chữ tiếng Việt */}
                <div>
                    <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                        <label
                            htmlFor="quick-post-raw-text"
                            className="text-xs font-semibold text-gray-700"
                        >
                            Mô tả lô món dư bằng tiếng Việt (có thể dùng thay micro hoặc bổ sung thêm)
                        </label>
                        <button
                            type="button"
                            onClick={() => setRawText(SAMPLE_PROMPT)}
                            className="text-[11px] font-medium text-emerald-700 hover:underline"
                        >
                            Điền câu mẫu
                        </button>
                    </div>
                    <textarea
                        id="quick-post-raw-text"
                        rows={3}
                        value={rawText}
                        onChange={(e) => setRawText(e.target.value)}
                        placeholder={SAMPLE_PROMPT}
                        className="w-full rounded-xl border border-gray-300 bg-white px-3.5 py-2.5 text-sm text-gray-800 focus:border-emerald-500 focus:outline-none"
                    />
                </div>

                {(recorderError || errorBanner) && (
                    <div
                        role="alert"
                        className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-3 text-xs text-red-800"
                    >
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
                        <p>{errorBanner || recorderError}</p>
                    </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="text-[11px] text-gray-500">
                        Hỗ trợ định dạng .webm, .m4a, .mp3, .wav tối đa 10 MB hoặc nhập trực tiếp tiếng Việt.
                    </p>
                    <Button type="submit" disabled={!canSubmit} isLoading={submitting}>
                        <Sparkles className="mr-2 h-4 w-4" />
                        Phân tích bằng AI
                    </Button>
                </div>
            </form>
        </Card>
    );
}
