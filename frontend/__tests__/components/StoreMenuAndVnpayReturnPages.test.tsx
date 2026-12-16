import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import OrdersVnpayReturnPage from '@/app/orders/vnpay-return/page';
import PaymentVnpayReturnPage from '@/app/payment/vnpay-return/page';
import StoreMenuPage from '@/app/store/menu/page';
import { menuService } from '@/services/menu.service';
import { paymentService } from '@/services/payment.service';
import { storeService } from '@/services/store.service';
import type { MenuItemResponse } from '@/types/api';

let currentQuery = '';
const scrollToMock = vi.fn();

vi.mock('next/navigation', () => ({
    useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
    useSearchParams: () => new URLSearchParams(currentQuery),
}));

vi.mock('@/services/store.service', () => ({
    storeService: {
        getMyStore: vi.fn(),
    },
}));

vi.mock('@/services/menu.service', () => ({
    menuService: {
        getStoreMenuItems: vi.fn(),
        createMenuItem: vi.fn(),
        updateMenuItem: vi.fn(),
        deleteMenuItem: vi.fn(),
    },
}));

vi.mock('@/services/payment.service', () => ({
    paymentService: {
        verifyVnpayReturn: vi.fn(),
    },
}));

const SAMPLE_MENU_ITEM: MenuItemResponse = {
    id: 'm1',
    store_id: 's1',
    name: 'Phở bò đặc biệt',
    description: 'Nước dùng xương ống',
    category: 'NOODLES',
    original_price: 60000,
    image_url: 'https://example.com/pho.jpg',
    standard_ingredients: ['Thịt bò', 'Bánh phở'],
    base_allergens: ['Fish (Cá/Nước mắm)'],
    dietary_type: 'NON_VEGAN',
    is_active: true,
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
};

describe('StoreMenuPage & VNPay Return Pages', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
        currentQuery = '';
        Object.defineProperty(window, 'scrollTo', {
            writable: true,
            configurable: true,
            value: scrollToMock,
        });
    });

    describe('VNPay Return Pages (/orders/vnpay-return & /payment/vnpay-return)', () => {
        it('báo lỗi rõ ràng khi thiếu tham số truy vấn trên URL', () => {
            currentQuery = '';
            render(<OrdersVnpayReturnPage />);
            expect(
                screen.getByText(/Thiếu tham số phản hồi từ cổng thanh toán VNPay/i)
            ).toBeInTheDocument();
        });

        it('hiển thị thông tin giao dịch thành công khi chữ ký hợp lệ và mã phản hồi 00', async () => {
            currentQuery =
                'vnp_ResponseCode=00&vnp_TxnRef=EB-TXN-88&vnp_Amount=4500000&vnp_BankCode=NCB';
            vi.mocked(paymentService.verifyVnpayReturn).mockResolvedValueOnce({
                is_valid: true,
                txn_ref: 'EB-TXN-88',
                message: 'Đã xác nhận thanh toán thành công!',
            });

            render(<PaymentVnpayReturnPage />);

            expect(
                await screen.findByText(/Thanh toán VNPay thành công!/i)
            ).toBeInTheDocument();
            expect(screen.getByText('EB-TXN-88')).toBeInTheDocument();
            expect(screen.getByText('NCB')).toBeInTheDocument();
            expect(screen.getByText(/45\.000/)).toBeInTheDocument();
        });

        it('hiển thị trạng thái thất bại khi chữ ký không hợp lệ hoặc mã lỗi khác 00, và xử lý lỗi API', async () => {
            currentQuery = 'vnp_ResponseCode=24&vnp_TxnRef=EB-FAIL-1';
            vi.mocked(paymentService.verifyVnpayReturn).mockResolvedValueOnce({
                is_valid: false,
                txn_ref: 'EB-FAIL-1',
                message: 'Người dùng hủy giao dịch',
            });

            const { unmount } = render(<OrdersVnpayReturnPage />);
            expect(
                await screen.findByText(/Giao dịch VNPay thất bại hoặc đã bị hủy/i)
            ).toBeInTheDocument();
            expect(screen.getByText('Chữ ký không hợp lệ')).toBeInTheDocument();
            unmount();

            currentQuery = 'vnp_ResponseCode=00&vnp_TxnRef=EB-ERR';
            vi.mocked(paymentService.verifyVnpayReturn).mockRejectedValueOnce(
                new Error('Signature verify failed')
            );
            render(<OrdersVnpayReturnPage />);
            expect(
                await screen.findByText(/Signature verify failed/i)
            ).toBeInTheDocument();
        });
    });

    describe('StoreMenuPage (/store/menu)', () => {
        beforeEach(() => {
            localStorage.setItem('access_token', 'partner-tok');
            localStorage.setItem(
                'user',
                JSON.stringify({
                    id: 'u1',
                    email: 'merchant@ecobite.vn',
                    role: 'STORE_PARTNER',
                })
            );
        });

        it('hiển thị đúng các cổng KYC: chưa có quán (404), PENDING và REJECTED', async () => {
            vi.mocked(storeService.getMyStore).mockRejectedValueOnce({
                response: { status: 404 },
            });
            const u1 = render(<StoreMenuPage />);
            expect(
                await screen.findByText(/Tài khoản chưa liên kết cửa hàng/i)
            ).toBeInTheDocument();
            u1.unmount();

            vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
                id: 's1',
                name: 'Quán Pending',
                address: '1 Lê Lợi',
                kyc_status: 'PENDING',
            });
            const u2 = render(<StoreMenuPage />);
            expect(
                await screen.findByText(/đang chờ Admin duyệt KYC/i)
            ).toBeInTheDocument();
            u2.unmount();

            vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
                id: 's1',
                name: 'Quán Rejected',
                address: '1 Lê Lợi',
                kyc_status: 'REJECTED',
                kyc_reject_reason: 'Thiếu dấu mộc ATVSTP',
            });
            render(<StoreMenuPage />);
            expect(
                await screen.findByText(/Thiếu dấu mộc ATVSTP/i)
            ).toBeInTheDocument();
        });

        it('cho phép quán APPROVED tạo mới, sửa, hủy sửa và xóa món ăn trong Thực đơn gốc', async () => {
            vi.mocked(storeService.getMyStore).mockResolvedValue({
                id: 's1',
                name: 'Phở Xanh',
                address: '1 Lê Lợi',
                kyc_status: 'APPROVED',
            });
            vi.mocked(menuService.getStoreMenuItems).mockResolvedValueOnce([]);
            vi.mocked(menuService.createMenuItem).mockResolvedValueOnce(
                SAMPLE_MENU_ITEM
            );
            vi.mocked(menuService.updateMenuItem).mockResolvedValueOnce({
                ...SAMPLE_MENU_ITEM,
                name: 'Phở bò tái gầu',
            });
            vi.mocked(menuService.deleteMenuItem).mockResolvedValueOnce(
                SAMPLE_MENU_ITEM
            );

            render(<StoreMenuPage />);
            expect(
                await screen.findByText(/Quán chưa có món ăn nào trong thực đơn gốc/i)
            ).toBeInTheDocument();

            // Create menu item
            fireEvent.change(
                screen.getByPlaceholderText(/Ví dụ: Cơm tấm sườn bì chả/i),
                { target: { value: 'Phở bò đặc biệt' } }
            );
            fireEvent.change(screen.getByPlaceholderText('45000'), {
                target: { value: '60000' },
            });
            fireEvent.change(
                screen.getByPlaceholderText(/Đậu phộng, Hải sản, Trứng/i),
                { target: { value: 'Fish (Cá/Nước mắm)' } }
            );
            fireEvent.click(
                screen.getByRole('button', { name: /Thêm vào Thực đơn gốc/i })
            );

            expect(await screen.findByText('Phở bò đặc biệt')).toBeInTheDocument();

            // Edit -> save update
            fireEvent.click(screen.getByTitle('Chỉnh sửa'));
            fireEvent.change(
                screen.getByPlaceholderText(/Ví dụ: Cơm tấm sườn bì chả/i),
                { target: { value: 'Phở bò tái gầu' } }
            );
            fireEvent.click(screen.getByRole('button', { name: /Lưu thay đổi/i }));

            expect(await screen.findByText('Phở bò tái gầu')).toBeInTheDocument();

            // Open edit then cancel edit
            fireEvent.click(screen.getByTitle('Chỉnh sửa'));
            fireEvent.click(screen.getByRole('button', { name: /Hủy sửa/i }));
            expect(
                screen.getByRole('button', { name: /Thêm vào Thực đơn gốc/i })
            ).toBeInTheDocument();

            // Delete with confirm
            vi.spyOn(window, 'confirm').mockReturnValueOnce(true);
            fireEvent.click(screen.getByTitle('Xóa món'));
            await waitFor(() => {
                expect(menuService.deleteMenuItem).toHaveBeenCalledWith('m1');
            });
            expect(screen.queryByText('Phở bò tái gầu')).not.toBeInTheDocument();
        });
    });
});
