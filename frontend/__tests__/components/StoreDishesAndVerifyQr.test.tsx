import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import StoreSurplusDishesPage from '@/app/store/dishes/page';
import StoreVerifyQrPage from '@/app/store/verify-qr/page';
import { dishService } from '@/services/dish.service';
import { menuService } from '@/services/menu.service';
import { mlService } from '@/services/ml.service';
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
        batchCreateSurplusDishes: vi.fn(),
        updateDishQuantity: vi.fn(),
    },
}));

vi.mock('@/services/ml.service', () => ({
    mlService: {
        parseDishNlp: vi.fn(),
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

        it('hiển thị đúng cổng 404/PENDING/empty-menu và hoàn tất cả luồng AI Quick-Post batch publish + thủ công + chỉnh tồn kho +/-', async () => {
            // 404 store not found
            vi.mocked(storeService.getMyStore).mockRejectedValueOnce({
                response: { status: 404 },
            });
            const u1 = render(<StoreSurplusDishesPage />);
            expect(
                await screen.findByText(/Bạn chưa đăng ký thông tin cửa hàng/i)
            ).toBeInTheDocument();
            u1.unmount();

            // PENDING store
            vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
                id: 'store-1',
                name: 'Quán Pending',
                address: '10 Lê Lợi',
                kyc_status: 'PENDING',
            });
            const u2 = render(<StoreSurplusDishesPage />);
            expect(
                await screen.findByText(/Cửa hàng chưa được phê duyệt KYC \(PENDING\)/i)
            ).toBeInTheDocument();
            u2.unmount();

            // APPROVED with empty menu
            vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(menuService.getStoreMenuItems).mockResolvedValueOnce([]);
            vi.mocked(dishService.getActiveStoreDishes).mockResolvedValueOnce([]);
            const u3 = render(<StoreSurplusDishesPage />);
            expect(
                await screen.findByText(/Thực đơn gốc của quán đang trống/i)
            ).toBeInTheDocument();
            u3.unmount();

            // Full AI -> DraftEditor -> Batch Publish + Manual publish + Adjust Qty
            const activeDish = {
                id: 'active-d1',
                store_id: 'store-1',
                menu_item_id: 'menu-1',
                name: 'Cơm tấm sườn bì',
                category: 'RICE',
                original_price: 50000,
                rescue_price: 25000,
                current_price: 25000,
                is_rule_discount_active: true,
                pickup_start_time: '17:00:00',
                pickup_end_time: '21:00:00',
                ingredients: ['Cơm tấm'],
                allergens: [],
                dietary_notes: [],
                dietary_type: 'NON_VEGAN' as const,
                estimated_co2_kg_per_dish: 2.5,
                total_quantity: 5,
                remaining_quantity: 3,
                status: 'ACTIVE',
                created_at: '2026-12-16T10:00:00Z',
                updated_at: '2026-12-16T10:00:00Z',
            };

            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(menuService.getStoreMenuItems).mockResolvedValue(MENU_ITEMS);
            vi.mocked(dishService.getActiveStoreDishes)
                .mockResolvedValueOnce([])
                .mockResolvedValueOnce([activeDish]);

            vi.mocked(mlService.parseDishNlp).mockResolvedValueOnce({
                pickup_start: '17:00:00',
                pickup_end: '21:00:00',
                items: [
                    {
                        matched_menu_id: 'menu-1',
                        dish_name: 'Cơm tấm sườn bì',
                        quantity: 5,
                        original_price: 50000,
                        override_discounted_price: null,
                        side_components: [],
                        allergens: [],
                        dietary_notes: ['Ít mỡ'],
                        missing_fields_warning: [],
                    },
                ],
            });
            vi.mocked(dishService.batchCreateSurplusDishes).mockResolvedValueOnce({
                created_count: 1,
                dishes: [activeDish],
            });
            vi.mocked(dishService.updateDishQuantity).mockResolvedValueOnce({
                dish_id: 'active-d1',
                remaining_quantity: 2,
                message: 'ok',
            });
            vi.mocked(dishService.createSurplusDish).mockResolvedValueOnce({
                ...activeDish,
                id: 'active-d2',
                name: 'Bánh mì pate',
            });

            render(<StoreSurplusDishesPage />);

            const aiTextarea = await screen.findByLabelText(
                /Mô tả lô món dư bằng tiếng Việt/i
            );
            fireEvent.change(aiTextarea, {
                target: { value: 'Dư 5 phần cơm tấm ít mỡ nhận từ 17h đến 21h' },
            });
            fireEvent.click(
                screen.getByRole('button', { name: /Phân tích bằng AI/i })
            );

            fireEvent.click(
                await screen.findByRole('button', {
                    name: /Đăng toàn bộ lên Radar/i,
                })
            );

            expect(
                await screen.findByText(/Đã đăng hàng loạt 1 lô món dư lên Radar/i)
            ).toBeInTheDocument();
            expect(screen.getByText('Cơm tấm sườn bì')).toBeInTheDocument();

            // Adjust quantity (-1)
            fireEvent.click(
                screen.getByRole('button', {
                    name: /Giảm số lượng tồn kho cho Cơm tấm sườn bì/i,
                })
            );
            expect(
                await screen.findByText(/Đã cập nhật tồn kho "Cơm tấm sườn bì": còn 2 suất/i)
            ).toBeInTheDocument();

            // Switch to manual tab & publish one dish
            fireEvent.click(
                screen.getByRole('tab', { name: /Nhập thủ công/i })
            );
            fireEvent.click(
                screen.getByRole('button', { name: /Phát lên Radar Giải Cứu/i })
            );
            expect(
                await screen.findByText(/Đã mở bán 5 suất "Bánh mì pate" lên Radar!/i)
            ).toBeInTheDocument();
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

        it('hỗ trợ xác thực mã QR dán tay, báo lỗi Anti-Replay và chuyển tab bảng đơn hàng của quán', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 'store-1',
                name: 'Quán Xanh',
                address: '10 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(orderService.getStoreOrders).mockResolvedValue([
                {
                    id: 'so-1',
                    order_code: 'EB-WAIT-1',
                    consumer_id: 'c1',
                    store_id: 'store-1',
                    dish_id: 'd1',
                    dish_name: 'Cơm tấm',
                    quantity: 1,
                    unit_price: 25000,
                    total_amount: 25000,
                    payment_method: 'COD',
                    payment_status: 'PENDING',
                    status: 'CONFIRMED',
                    co2_saved_kg: 2.5,
                    green_points_earned: 25,
                    pickup_deadline: '2026-12-16T21:00:00Z',
                    created_at: '2026-12-16T12:00:00Z',
                },
                {
                    id: 'so-2',
                    order_code: 'EB-DONE-2',
                    consumer_id: 'c2',
                    store_id: 'store-1',
                    dish_id: 'd2',
                    dish_name: 'Phở bò',
                    quantity: 2,
                    unit_price: 30000,
                    total_amount: 60000,
                    payment_method: 'VNPAY',
                    payment_status: 'PAID',
                    status: 'COMPLETED',
                    co2_saved_kg: 5.0,
                    green_points_earned: 50,
                    pickup_deadline: '2026-12-16T21:00:00Z',
                    created_at: '2026-12-16T11:00:00Z',
                },
            ]);

            vi.mocked(orderService.verifyOrderQr)
                .mockResolvedValueOnce({
                    success: true,
                    order_id: 'so-1',
                    order_code: 'EB-WAIT-1',
                    status: 'COMPLETED',
                    points_awarded: 25,
                    co2_saved_kg: 2.5,
                    message: 'Hoàn tất giao đơn!',
                })
                .mockRejectedValueOnce({
                    response: { data: { detail: 'QR token đã được sử dụng!' } },
                });

            const queryClient = new QueryClient({
                defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
            });

            render(
                <QueryClientProvider client={queryClient}>
                    <StoreVerifyQrPage />
                </QueryClientProvider>
            );

            expect(await screen.findByText('EB-WAIT-1')).toBeInTheDocument();

            // Submit blank -> validation banner
            fireEvent.click(
                screen.getByRole('button', { name: /Xác thực & Hoàn tất đơn/i })
            );
            expect(
                screen.getByText(/Vui lòng nhập hoặc quét chuỗi mã QR/i)
            ).toBeInTheDocument();

            // Valid manual token -> success card
            fireEvent.change(
                screen.getByLabelText(/Hoặc dán chuỗi QR Payload để kiểm tra/i),
                { target: { value: 'ecobite://pickup?order_id=so-1&sig=ok' } }
            );
            fireEvent.click(
                screen.getByRole('button', { name: /Xác thực & Hoàn tất đơn/i })
            );
            expect(
                await screen.findByText('Giao món thành công!')
            ).toBeInTheDocument();

            // Replay scan -> error card
            fireEvent.click(
                screen.getByRole('button', { name: /Xác thực & Hoàn tất đơn/i })
            );
            expect(
                await screen.findByText('Từ chối xác thực mã QR')
            ).toBeInTheDocument();

            // Switch to Đã hoàn thành tab
            fireEvent.click(
                screen.getByRole('button', { name: /Đã hoàn thành \(1\)/i })
            );
            expect(screen.getByText('EB-DONE-2')).toBeInTheDocument();
        });
    });
});
