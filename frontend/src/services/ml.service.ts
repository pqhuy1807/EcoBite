import { apiClient } from '@/lib/api-client';
import type { QuickPostExtractionResponse } from '@/types/api';

export interface ParseDishNlpParams {
    audioFile?: File | null;
    audioBlob?: Blob | null;
    rawText?: string;
    currentServerTime?: string;
}

function resolveAudioFilename(mimeType: string): string {
    const lower = mimeType.toLowerCase();
    if (lower.includes('mp4') || lower.includes('m4a')) return 'voice-quick-post.m4a';
    if (lower.includes('mpeg') || lower.includes('mp3')) return 'voice-quick-post.mp3';
    if (lower.includes('wav')) return 'voice-quick-post.wav';
    if (lower.includes('ogg')) return 'voice-quick-post.ogg';
    return 'voice-quick-post.webm';
}

export const mlService = {
    async parseDishNlp(
        params: ParseDishNlpParams
    ): Promise<QuickPostExtractionResponse> {
        const formData = new FormData();

        if (params.audioFile) {
            formData.append('audio_file', params.audioFile);
        } else if (params.audioBlob) {
            const filename = resolveAudioFilename(params.audioBlob.type || 'audio/webm');
            formData.append('audio_file', params.audioBlob, filename);
        }

        const trimmedText = params.rawText?.trim();
        if (trimmedText) {
            formData.append('raw_text', trimmedText);
        }

        if (params.currentServerTime) {
            formData.append('current_server_time', params.currentServerTime);
        }

        const { data } = await apiClient.post<QuickPostExtractionResponse>(
            '/ml/parse-dish-nlp',
            formData,
            { timeout: 20000 }
        );
        return data;
    },
};
