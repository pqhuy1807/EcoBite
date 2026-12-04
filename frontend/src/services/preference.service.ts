import { apiClient } from '@/lib/api-client';
import type {
    UserPreferenceResponse,
    UserPreferenceUpdatePayload,
} from '@/types/api';

export const preferenceService = {
    async getMyPreferences(): Promise<UserPreferenceResponse> {
        const { data } = await apiClient.get<UserPreferenceResponse>(
            '/users/me/preferences'
        );
        return data;
    },

    async updateMyPreferences(
        payload: UserPreferenceUpdatePayload
    ): Promise<UserPreferenceResponse> {
        const { data } = await apiClient.put<UserPreferenceResponse>(
            '/users/me/preferences',
            payload
        );
        return data;
    },
};
