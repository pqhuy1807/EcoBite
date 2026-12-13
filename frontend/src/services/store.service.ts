import { apiClient } from '@/lib/api-client';
import type {
    PendingStoresResponse,
    ReviewKycResponse,
    StoreDetailResponse,
    StoreOnboardRequest,
    StoreOnboardResponse,
} from '@/types/api';

export type { PendingStoresResponse, ReviewKycResponse, StoreDetailResponse };

export const storeService = {
    async onboardStore(payload: StoreOnboardRequest): Promise<StoreOnboardResponse> {
        const { data } = await apiClient.post<StoreOnboardResponse>('/stores/onboard', payload);
        return data;
    },

    async getStoreById(storeId: string): Promise<StoreDetailResponse> {
        const { data } = await apiClient.get<StoreDetailResponse>(`/stores/${storeId}`);
        return data;
    },

    async getMyStore(): Promise<StoreDetailResponse> {
        const { data } = await apiClient.get<StoreDetailResponse>('/stores/me');
        return data;
    },

    async getPendingStores(): Promise<StoreDetailResponse[]> {
        const { data } = await apiClient.get<PendingStoresResponse>('/admin/stores/pending');
        return data.items;
    },

    async reviewStoreKyc(
        storeId: string,
        decision: 'APPROVED' | 'REJECTED',
        rejectReason?: string
    ): Promise<ReviewKycResponse> {
        const { data } = await apiClient.patch<ReviewKycResponse>(
            `/admin/stores/${storeId}/review`,
            {
                decision,
                reject_reason: rejectReason ?? null,
            }
        );
        return data;
    },
};
