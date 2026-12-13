import React from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { act, render, waitFor } from '@testing-library/react';
import axios, { AxiosError, AxiosHeaders, InternalAxiosRequestConfig } from 'axios';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '@/lib/api-client';
import QueryProvider from '@/providers/QueryProvider';

function create401Error(config: InternalAxiosRequestConfig): AxiosError {
    return new AxiosError(
        'Request failed with status code 401',
        'ERR_BAD_REQUEST',
        config,
        undefined,
        {
            status: 401,
            statusText: 'Unauthorized',
            headers: {},
            config,
            data: { detail: 'Token expired' },
        }
    );
}

describe('apiClient 401 Refresh Deduplication & QueryProvider Cache Isolation', () => {
    const originalAdapter = apiClient.defaults.adapter;

    beforeEach(() => {
        localStorage.clear();
        vi.restoreAllMocks();
    });

    afterEach(() => {
        apiClient.defaults.adapter = originalAdapter;
    });

    it('chỉ gọi /auth/refresh đúng 1 lần khi nhiều request đồng thời nhận 401 và retry cả hai bằng token mới', async () => {
        localStorage.setItem('access_token', 'expired-token');
        localStorage.setItem('refresh_token', 'valid-refresh-token');

        let resolveRefresh!: (value: unknown) => void;
        const refreshPostSpy = vi.spyOn(axios, 'post').mockImplementation(
            () =>
                new Promise((resolve) => {
                    resolveRefresh = resolve;
                })
        );

        let adapter401Count = 0;
        apiClient.defaults.adapter = async (config) => {
            const headers = AxiosHeaders.from(config.headers);
            const authHeader = headers.get('Authorization');
            if (authHeader === 'Bearer fresh-access-token') {
                return {
                    status: 200,
                    statusText: 'OK',
                    headers: {},
                    config,
                    data: { url: config.url, ok: true },
                };
            }
            adapter401Count += 1;
            throw create401Error(config);
        };

        const req1 = apiClient.get('/orders/me');
        const req2 = apiClient.get('/users/me/preferences');

        await waitFor(() => {
            expect(adapter401Count).toBe(2);
            expect(refreshPostSpy).toHaveBeenCalledTimes(1);
        });

        expect(refreshPostSpy).toHaveBeenCalledWith(
            expect.stringMatching(/\/auth\/refresh$/),
            { refresh_token: 'valid-refresh-token' }
        );

        resolveRefresh({
            data: {
                access_token: 'fresh-access-token',
                refresh_token: 'rotated-refresh-token',
            },
        });

        const [res1, res2] = await Promise.all([req1, req2]);

        expect(refreshPostSpy).toHaveBeenCalledTimes(1);
        expect(res1.data).toEqual({ url: '/orders/me', ok: true });
        expect(res2.data).toEqual({ url: '/users/me/preferences', ok: true });
        expect(localStorage.getItem('access_token')).toBe('fresh-access-token');
        expect(localStorage.getItem('refresh_token')).toBe('rotated-refresh-token');
    });

    it('xóa access_token/user và bắn ecobite-auth-change khi 401 xảy ra nhưng thiếu refresh_token', async () => {
        localStorage.setItem('access_token', 'orphan-token');
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'u1', email: 'u1@ecobite.vn', role: 'CONSUMER' })
        );

        const authChangeListener = vi.fn();
        window.addEventListener('ecobite-auth-change', authChangeListener);

        apiClient.defaults.adapter = async (config) => {
            throw create401Error(config);
        };

        await expect(apiClient.get('/orders/me')).rejects.toThrow();

        expect(localStorage.getItem('access_token')).toBeNull();
        expect(localStorage.getItem('user')).toBeNull();
        expect(authChangeListener).toHaveBeenCalledTimes(1);

        window.removeEventListener('ecobite-auth-change', authChangeListener);
    });

    it('xóa auth và bắn ecobite-auth-change khi /auth/refresh thất bại', async () => {
        localStorage.setItem('access_token', 'expired-token');
        localStorage.setItem('refresh_token', 'revoked-refresh-token');
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'u1', email: 'u1@ecobite.vn', role: 'CONSUMER' })
        );

        const authChangeListener = vi.fn();
        window.addEventListener('ecobite-auth-change', authChangeListener);

        vi.spyOn(axios, 'post').mockRejectedValueOnce(new Error('Refresh failed'));
        apiClient.defaults.adapter = async (config) => {
            throw create401Error(config);
        };

        await expect(apiClient.get('/orders/me')).rejects.toThrow();

        expect(localStorage.getItem('access_token')).toBeNull();
        expect(localStorage.getItem('refresh_token')).toBeNull();
        expect(localStorage.getItem('user')).toBeNull();
        expect(authChangeListener).toHaveBeenCalledTimes(1);

        window.removeEventListener('ecobite-auth-change', authChangeListener);
    });

    it('QueryProvider tự động xóa toàn bộ cache khi có sự kiện ecobite-auth-change hoặc storage', () => {
        let capturedClient: ReturnType<typeof useQueryClient> | null = null;

        function CacheProbe() {
            capturedClient = useQueryClient();
            return React.createElement('div', null, 'Probe');
        }

        render(
            React.createElement(
                QueryProvider,
                null,
                React.createElement(CacheProbe, null)
            )
        );

        expect(capturedClient).not.toBeNull();
        capturedClient!.setQueryData(['my-orders'], [{ id: 'order-a' }]);
        expect(capturedClient!.getQueryData(['my-orders'])).toHaveLength(1);

        act(() => {
            window.dispatchEvent(new Event('ecobite-auth-change'));
        });
        expect(capturedClient!.getQueryData(['my-orders'])).toBeUndefined();

        capturedClient!.setQueryData(['user-preferences'], { max_budget: 50000 });
        act(() => {
            window.dispatchEvent(
                new StorageEvent('storage', { key: 'access_token', newValue: null })
            );
        });
        expect(capturedClient!.getQueryData(['user-preferences'])).toBeUndefined();
    });
});
