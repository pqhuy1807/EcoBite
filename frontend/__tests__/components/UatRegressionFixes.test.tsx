import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { DishCard, RescueDishItem } from '@/components/DishCard';
import { OrderModal } from '@/components/OrderModal';
import { parsePickupWindowState } from '@/lib/utils';
import StoreMenuPage from '@/app/store/menu/page';
import { storeService } from '@/services/store.service';

const mockReplace = vi.fn();

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: vi.fn(),
        replace: mockReplace,
        back: vi.fn(),
    }),
}));

vi.mock('@/services/store.service', () => ({
    storeService: {
        getMyStore: vi.fn(),
    },
}));

vi.mock('@/services/menu.service', () => ({
    menuService: {
        getStoreMenuItems: vi.fn(),
    },
}));

const SAMPLE_DISH: RescueDishItem = {
    id: 'dish-uat-1',
    name: 'Cơm Sườn Bì Chả (Ca Trưa)',
    storeName: 'Cơm Tấm Bụi Sài Gòn',
    storeAddress: '100 Hai Bà Trưng, Phường Bến Nghé, Quận 1, TP. Hồ Chí Minh',
    distanceText: '300m',
    originalPrice: 55000,
    discountedPrice: 30000,
    discountPercent: 45,
    remainingQuantity: 5,
    tagCaption: 'Nhận món: 06:00 - 23:59',
    countdownSeconds: 3600,
    imageUrl: 'https://example.com/comtam.jpg',
    category: 'RICE',
    lat: 10.7792,
    lng: 106.7005,
    pickupStartTime: '06:00',
    pickupEndTime: '23:59',
    isBeforePickupStart: true,
};

describe('UAT Regression Fixes (C2, C3, M2, M4 Option A)', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
    });

    it('parsePickupWindowState đánh dấu isBeforePickupStart=true trước 06:00 và false trong khung giờ mở đón', () => {
        const at0110 = parsePickupWindowState('06:00 - 23:59', new Date(2026, 11, 13, 1, 10));
        expect(at0110.isBeforePickupStart).toBe(true);
        expect(at0110.pickupStartTime).toBe('06:00');
        expect(at0110.pickupEndTime).toBe('23:59');

        const at1200 = parsePickupWindowState('06:00 - 23:59', new Date(2026, 11, 13, 12, 0));
        expect(at1200.isBeforePickupStart).toBe(false);

        const allDayAt0110 = parsePickupWindowState('00:00 - 23:59', new Date(2026, 11, 13, 1, 10));
        expect(allDayAt0110.isBeforePickupStart).toBe(false);
    });

    it('DishCard khóa nút đặt món và hiển thị "Mở đón từ 06:00" khi chưa đến khung giờ (Phương án A)', () => {
        const onRescue = vi.fn();
        render(<DishCard dish={SAMPLE_DISH} onRescueClick={onRescue} />);

        const btn = screen.getByRole('button', { name: /Mở đón từ 06:00/i });
        expect(btn).toBeDisabled();
        expect(screen.getByText(/Chưa đến khung giờ đón/i)).toBeInTheDocument();
    });

    it('OrderModal render backdrop với z-[1000] cao hơn lớp nổi Leaflet z-[400]', () => {
        const qc = new QueryClient();
        const { container } = render(
            <QueryClientProvider client={qc}>
                <OrderModal
                    dish={{ ...SAMPLE_DISH, isBeforePickupStart: false }}
                    onClose={vi.fn()}
                />
            </QueryClientProvider>
        );
        const backdrop = container.firstElementChild;
        expect(backdrop?.className).toContain('z-[1000]');
    });

    it('StoreMenuPage không gọi GET /stores/me trước khi AuthGuard chặn CONSUMER', () => {
        localStorage.setItem('access_token', 'tok');
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'u-1', role: 'CONSUMER', full_name: 'An' })
        );

        render(<StoreMenuPage />);

        expect(storeService.getMyStore).not.toHaveBeenCalled();
        expect(mockReplace).toHaveBeenCalledWith('/');
    });

    it('StoreMenuPage chặn cả ADMIN (R-04 RBAC alignment) và chuyển hướng về /', () => {
        localStorage.setItem('access_token', 'tok-admin');
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'u-admin', role: 'ADMIN', full_name: 'Admin' })
        );

        render(<StoreMenuPage />);

        expect(storeService.getMyStore).not.toHaveBeenCalled();
        expect(mockReplace).toHaveBeenCalledWith('/');
    });
});
