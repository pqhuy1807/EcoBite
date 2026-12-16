import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { useGeolocation } from '@/hooks/useGeolocation';

describe('useGeolocation', () => {
    beforeEach(() => {
        vi.restoreAllMocks();
    });

    it('cập nhật tọa độ thực tế khi người dùng cho phép GPS và hỗ trợ refreshLocation', () => {
        const getCurrentPosition = vi.fn((success: PositionCallback) => {
            success({
                coords: {
                    latitude: 10.785,
                    longitude: 106.705,
                },
            } as GeolocationPosition);
        });

        Object.defineProperty(navigator, 'geolocation', {
            configurable: true,
            value: { getCurrentPosition },
        });

        const { result } = renderHook(() => useGeolocation());

        expect(result.current.coords).toEqual({ lat: 10.785, lng: 106.705 });
        expect(result.current.isFallback).toBe(false);
        expect(result.current.isLoading).toBe(false);

        act(() => {
            result.current.refreshLocation();
        });
        expect(getCurrentPosition).toHaveBeenCalledTimes(2);
    });

    it('fallback về tọa độ Quận 1 TP.HCM khi trình duyệt từ chối GPS hoặc không hỗ trợ geolocation', () => {
        const getCurrentPosition = vi.fn(
            (_success: PositionCallback, error?: PositionErrorCallback | null) => {
                error?.({ message: 'User denied' } as GeolocationPositionError);
            }
        );

        Object.defineProperty(navigator, 'geolocation', {
            configurable: true,
            value: { getCurrentPosition },
        });

        const { result } = renderHook(() => useGeolocation());
        expect(result.current.coords).toEqual({ lat: 10.7769, lng: 106.7009 });
        expect(result.current.isFallback).toBe(true);
        expect(result.current.error).toContain('User denied');

        Object.defineProperty(navigator, 'geolocation', {
            configurable: true,
            value: undefined,
        });

        const unsupported = renderHook(() => useGeolocation());
        expect(unsupported.result.current.isFallback).toBe(true);
        expect(unsupported.result.current.error).toContain('không hỗ trợ');
    });
});
