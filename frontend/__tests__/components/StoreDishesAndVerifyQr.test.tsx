import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import StoreSurplusDishesPage from '@/app/store/dishes/page';
import StoreVerifyQrPage from '@/app/store/verify-qr/page';
import { dishService } from '@/services/dish.service';
import { menuService } from '@/services/menu.service';
import { orderService } from '@/services/order.service';
import { storeService } from '@/services/store.service';
import type { MenuItemResponse } from '@/types/api';

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: vi.fn(),
        replace: vi.fn(),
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

vi.mock('@/services/dish.service', () => ({
    dishService: {
        getActiveStoreDishes: vi.fn(),
        createSurplusDish: vi.fn(),
        updateDishQuantity: vi.fn(),
    },
}));

vi.mock('@/services/order.service', () => ({
    orderService: {
        getStoreOrders: vi.fn(),
        verifyOrderQr: vi.fn(),
    },
}));

const scannerStartMock = vi.fn();
const scannerStopMock = vi.fn();
const scannerClearMock = vi.fn();

vi.mock('html5-qrcode', () => ({
    Html5Qrcode: class MockHtml5Qrcode {
        start = scannerStartMock;
        stop = scannerStopMock;
        clear = scannerClearMock;
    },
}));

const MENU_ITEMS: MenuItemResponse[] = [
    {
        id: 'menu-1',
        store_id: 'store-1',
        name: 'Cơm tấm sườn bì',
        category: 'RICE',
        original_price: 50000,
        image_url: 'https://example.com/com-tam.jpg',
        standard_ingredients: ['Cơm tấm', 'Sườn'],
        base_allergens: ['Fish (Cá/Nước mắm)'],
        dietary_type: 'NON_VEGAN',
        is_active: true,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
    },
    {
        id: 'menu-2',
        store_id: 'store-1',
        name: 'Bánh mì pate',
        category: 'BAKERY',
        original_price: 30000,
        image_url: 'https://example.com/banh-mi.jpg',
        standard_ingredients: ['Bột mì', 'Pate'],
        base_allergens: ['GLUTEN', 'EGGS'],
        dietary_type: 'NON_VEGAN',
        is_active: true,
        created_at: '2026-12-01T00:00:00Z',
        updated_at: '2026-12-01T00:00:00Z',
    },
];

function loginAsStorePartner() {
    localStorage.setItem('access_token', 'partner-jwt');
    localStorage.setItem(
        'user',
        JSON.stringify({
            id: 'p1',
            email: 'partner@ecobite.vn',
            full_name: 'Chủ Quán',
            role: 'STORE_PARTNER',
        })
    );
}

describe('StoreDishes (H17) & StoreVerifyQr (H18)', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
        loginAsStorePartner();
        scannerStopMock.mockResolvedValue(undefined);
    });

    describe('StoreSurplusDishesPage (H17 - No refetch/reset on dropdown change)', () => {
        it('chọn món khác trong dropdown không gọi lại API và không reset các trường form đã nhập', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(menuService.getStoreMenuItems).mockResolvedValue(MENU_ITEMS);
            vi.mocked(dishService.getActiveStoreDishes).mockResolvedValue([]);

            render(<StoreSurplusDishesPage />);

            // Switch to manual publish tab
            const manualTab = await screen.findByRole('tab', {
                name: /Nhập thủ công/i,
            });
            fireEvent.click(manualTab);

            const selectEl = (await screen.findByLabelText(
                /Chọn món từ thực đơn gốc/i
            )) as HTMLSelectElement;
            const qtyInput = screen.getByLabelText(
                /Số lượng suất mở bán/i
            ) as HTMLInputElement;

            expect(selectEl.value).toBe('menu-1');
            expect(storeService.getMyStore).toHaveBeenCalledTimes(1);
            expect(menuService.getStoreMenuItems).toHaveBeenCalledTimes(1);
            expect(dishService.getActiveStoreDishes).toHaveBeenCalledTimes(1);

            // User edits quantity then switches dropdown to menu-2
            fireEvent.change(qtyInput, { target: { value: '12' } });
            fireEvent.change(selectEl, { target: { value: 'menu-2' } });

            expect(selectEl.value).toBe('menu-2');
            expect(qtyInput.value).toBe('12');
            expect(screen.getByText(/GLUTEN, EGGS/i)).toBeInTheDocument();

            // Must NOT refetch store/menu/dishes on selection change
            expect(storeService.getMyStore).toHaveBeenCalledTimes(1);
            expect(menuService.getStoreMenuItems).toHaveBeenCalledTimes(1);
            expect(dishService.getActiveStoreDishes).toHaveBeenCalledTimes(1);
        });
    });

    describe('StoreVerifyQrPage (H18 - Double-scan guard & scanner cleanup)', () => {
        it('chặn gọi verifyOrderQr trùng lặp khi camera bắn nhiều callback quét liên tiếp', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(orderService.getStoreOrders).mockResolvedValue([]);
            vi.mocked(orderService.verifyOrderQr).mockResolvedValue({
                success: true,
                order_id: 'ord-1',
                order_code: 'EB-001',
                status: 'COMPLETED',
                points_awarded: 25,
                co2_saved_kg: 2.5,
                message: 'OK',
            });

            let onDecodeCallback: ((text: string) => void | Promise<void>) | null = null;
            scannerStartMock.mockImplementation(
                async (
                    _camera: unknown,
                    _config: unknown,
                    onSuccess: (text: string) => void | Promise<void>
                ) => {
                    onDecodeCallback = onSuccess;
                }
            );

            const queryClient = new QueryClient({
                defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
            });

            render(
                <QueryClientProvider client={queryClient}>
                    <StoreVerifyQrPage />
                </QueryClientProvider>
            );

            fireEvent.click(await screen.findByRole('button', { name: /Bật Camera/i }));

            await waitFor(() => {
                expect(scannerStartMock).toHaveBeenCalledTimes(1);
                expect(onDecodeCallback).not.toBeNull();
            });

            // Fire 3 rapid 10fps decode callbacks synchronously
            await act(async () => {
                void onDecodeCallback?.('ecobite://pickup?order_id=1&sig=abc');
                void onDecodeCallback?.('ecobite://pickup?order_id=1&sig=abc');
                void onDecodeCallback?.('ecobite://pickup?order_id=1&sig=abc');
            });

            await waitFor(() => {
                expect(orderService.verifyOrderQr).toHaveBeenCalledTimes(1);
            });
            expect(orderService.verifyOrderQr).toHaveBeenCalledWith(
                'ecobite://pickup?order_id=1&sig=abc'
            );
            expect(scannerStopMock).toHaveBeenCalledTimes(1);
            expect(scannerClearMock).toHaveBeenCalledTimes(1);
        });

        it('gọi đúng thứ tự scanner.stop() -> scanner.clear() khi unmount lúc camera đang chạy', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(orderService.getStoreOrders).mockResolvedValue([]);
            scannerStartMock.mockResolvedValue(undefined);

            const callOrder: string[] = [];
            scannerStopMock.mockImplementation(async () => {
                callOrder.push('stop');
            });
            scannerClearMock.mockImplementation(() => {
                callOrder.push('clear');
            });

            const queryClient = new QueryClient({
                defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
            });

            const { unmount } = render(
                <QueryClientProvider client={queryClient}>
                    <StoreVerifyQrPage />
                </QueryClientProvider>
            );

            fireEvent.click(await screen.findByRole('button', { name: /Bật Camera/i }));

            await waitFor(() => {
                expect(scannerStartMock).toHaveBeenCalledTimes(1);
            });

            unmount();

            await waitFor(() => {
                expect(scannerStopMock).toHaveBeenCalledTimes(1);
                expect(scannerClearMock).toHaveBeenCalledTimes(1);
            });
            expect(callOrder).toEqual(['stop', 'clear']);
        });

        it('tự động stop() -> clear() nếu component unmount trong lúc html5Qr.start() đang chờ resolve', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(orderService.getStoreOrders).mockResolvedValue([]);

            let resolveStart!: () => void;
            scannerStartMock.mockImplementation(
                () =>
                    new Promise<void>((resolve) => {
                        resolveStart = resolve;
                    })
            );

            const queryClient = new QueryClient({
                defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
            });

            const { unmount } = render(
                <QueryClientProvider client={queryClient}>
                    <StoreVerifyQrPage />
                </QueryClientProvider>
            );

            fireEvent.click(await screen.findByRole('button', { name: /Bật Camera/i }));

            await waitFor(() => {
                expect(scannerStartMock).toHaveBeenCalledTimes(1);
            });

            // Unmount BEFORE start() resolves
            unmount();
            expect(scannerStopMock).not.toHaveBeenCalled();

            // Now start() resolves after unmount -> cancelled guard must stop & clear once
            await act(async () => {
                resolveStart();
            });

            await waitFor(() => {
                expect(scannerStopMock).toHaveBeenCalledTimes(1);
                expect(scannerClearMock).toHaveBeenCalledTimes(1);
            });
        });
    });
});
