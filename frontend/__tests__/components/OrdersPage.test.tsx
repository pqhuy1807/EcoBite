import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import MyOrdersPage from '@/app/orders/page';
import { orderService } from '@/services/order.service';
import { paymentService } from '@/services/payment.service';
import { reviewService } from '@/services/review.service';
import type { OrderResponse } from '@/types/api';

vi.mock('@/components/auth/AuthGuard', () => ({
    AuthGuard: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

vi.mock('next/link', () => ({
    default: ({
        href,
        children,
        className,
    }: {
        href: string;
        children: React.ReactNode;
        className?: string;
    }) => (
        <a href={href} className={className}>
            {children}
        </a>
    ),
}));

vi.mock('@/services/order.service', () => ({
    orderService: {
        getMyOrders: vi.fn(),
        issueOrderQr: vi.fn(),
        cancelOrder: vi.fn(),
    },
}));

vi.mock('@/services/payment.service', () => ({
    paymentService: {
        createVnpayUrl: vi.fn(),
    },
}));

vi.mock('@/services/review.service', () => ({
    reviewService: {
        createReview: vi.fn(),
        createOrderReview: vi.fn(),
    },
}));

function makeOrder(overrides: Partial<OrderResponse>): OrderResponse {
    return {
        id: 'order-1',
        order_code: 'EB-20261128-0001',
        consumer_id: 'user-1',
        store_id: 'store-1',
        dish_id: 'dish-1',
        dish_name: 'Cơm Tấm Sườn Bì Chả',
        store_name: 'Cơm Tấm Chú Ba',
        store_address: '123 Nguyễn Trãi',
        quantity: 1,
        unit_price: 25000,
        total_amount: 25000,
        status: 'CONFIRMED',
        payment_method: 'VNPAY',
        payment_status: 'PENDING',
        co2_saved_kg: 2.5,
        green_points_earned: 25,
        pickup_deadline: '2026-11-28T20:00:00Z',
        created_at: '2026-11-28T15:00:00Z',
        ...overrides,
    } as OrderResponse;
}

function renderWithQueryClient(ui: React.ReactElement, customClient?: QueryClient) {
    const queryClient =
        customClient ??
        new QueryClient({
            defaultOptions: {
                queries: { retry: false },
                mutations: { retry: false },
            },
        });
    return {
        queryClient,
        ...render(
            <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>
        ),
    };
}

describe('MyOrdersPage — VNPay Retry & QR Guard', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('khóa nút Xem mã QR và hiển thị nút Thanh toán VNPay ngay với đơn VNPAY đang PENDING', async () => {
        vi.mocked(orderService.getMyOrders).mockResolvedValue([
            makeOrder({
                id: 'ord-pending-vnpay',
                order_code: 'EB-20261128-VNP1',
                payment_method: 'VNPAY',
                payment_status: 'PENDING',
                status: 'CONFIRMED',
            }),
        ]);
        vi.mocked(paymentService.createVnpayUrl).mockResolvedValue({
            payment_url: 'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?vnp_TxnRef=1',
            txn_ref: 'EB-20261128-VNP1',
        });

        renderWithQueryClient(<MyOrdersPage />);

        expect(await screen.findByText('Chờ thanh toán VNPay')).toBeInTheDocument();
        expect(screen.queryByRole('button', { name: /Xem mã QR/i })).not.toBeInTheDocument();

        const payButton = screen.getByRole('button', { name: /Thanh toán VNPay ngay/i });
        fireEvent.click(payButton);

        await waitFor(() => {
            expect(paymentService.createVnpayUrl).toHaveBeenCalledWith('ord-pending-vnpay');
        });
    });

    it('mở nút Xem mã QR và ẩn nút thanh toán VNPay khi đơn VNPAY đã PAID', async () => {
        vi.mocked(orderService.getMyOrders).mockResolvedValue([
            makeOrder({
                id: 'ord-paid-vnpay',
                order_code: 'EB-20261128-VNP2',
                payment_method: 'VNPAY',
                payment_status: 'PAID',
                status: 'CONFIRMED',
            }),
        ]);

        renderWithQueryClient(<MyOrdersPage />);

        expect(await screen.findByRole('button', { name: /Xem mã QR/i })).toBeInTheDocument();
        expect(screen.queryByText('Chờ thanh toán VNPay')).not.toBeInTheDocument();
        expect(
            screen.queryByRole('button', { name: /Thanh toán VNPay ngay/i })
        ).not.toBeInTheDocument();
    });

    it('cho phép mở nút Xem mã QR bình thường với đơn COD đang PENDING', async () => {
        vi.mocked(orderService.getMyOrders).mockResolvedValue([
            makeOrder({
                id: 'ord-cod',
                order_code: 'EB-20261128-COD1',
                payment_method: 'COD',
                payment_status: 'PENDING',
                status: 'CONFIRMED',
            }),
        ]);

        renderWithQueryClient(<MyOrdersPage />);

        expect(await screen.findByRole('button', { name: /Xem mã QR/i })).toBeInTheDocument();
        expect(
            screen.queryByRole('button', { name: /Thanh toán VNPay ngay/i })
        ).not.toBeInTheDocument();
    });

    it('mở ReviewModal dùng chung và invalidate cache my-orders khi gửi đánh giá thành công (R-09)', async () => {
        vi.mocked(orderService.getMyOrders).mockResolvedValue([
            makeOrder({
                id: 'ord-done-1',
                order_code: 'EB-20261128-DONE',
                payment_method: 'COD',
                payment_status: 'PAID',
                status: 'COMPLETED',
                has_reviewed: false,
            }),
        ]);
        vi.mocked(reviewService.createReview).mockResolvedValue({
            id: 'rev-1',
            order_id: 'ord-done-1',
            consumer_id: 'user-1',
            dish_id: 'dish-1',
            store_id: 'store-1',
            rating: 5,
            comment: 'Rất ngon',
            tags: [],
            photo_urls: [],
            created_at: '2026-11-28T16:00:00Z',
        });

        const qc = new QueryClient({
            defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
        });
        const invalidateSpy = vi.spyOn(qc, 'invalidateQueries');

        renderWithQueryClient(<MyOrdersPage />, qc);

        const reviewBtn = await screen.findByRole('button', { name: /Đánh giá quán/i });
        fireEvent.click(reviewBtn);

        const submitBtn = await screen.findByRole('button', { name: /Gửi đánh giá/i });
        fireEvent.click(submitBtn);

        await waitFor(() => {
            expect(reviewService.createReview).toHaveBeenCalledWith(
                'ord-done-1',
                expect.objectContaining({ rating: 5 })
            );
        });
        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['my-orders'] });
    });

    it('hỗ trợ lọc tab trạng thái, hủy đơn chưa thanh toán, mở QR modal và bảo vệ nút Hủy với đơn đã PAID', async () => {
        Object.assign(navigator, {
            clipboard: {
                writeText: vi.fn().mockResolvedValue(undefined),
            },
        });

        vi.mocked(orderService.getMyOrders).mockResolvedValue([
            makeOrder({
                id: 'ord-cod-cancel',
                order_code: 'EB-COD-CANCEL',
                payment_method: 'COD',
                payment_status: 'PENDING',
                status: 'CONFIRMED',
            }),
            makeOrder({
                id: 'ord-paid-lock',
                order_code: 'EB-PAID-LOCK',
                payment_method: 'VNPAY',
                payment_status: 'PAID',
                status: 'READY_FOR_PICKUP',
            }),
        ]);
        vi.mocked(orderService.cancelOrder).mockResolvedValueOnce(
            makeOrder({ id: 'ord-cod-cancel', status: 'CANCELLED' })
        );
        vi.mocked(orderService.issueOrderQr).mockResolvedValueOnce({
            order_id: 'ord-paid-lock',
            order_code: 'EB-PAID-LOCK',
            qr_payload: 'ecobite://pickup?order_id=ord-paid-lock&sig=hmac',
            nonce: 'n1',
            expires_at: '2026-12-16T22:00:00Z',
            is_used: false,
        });

        renderWithQueryClient(<MyOrdersPage />);

        expect(await screen.findByText(/EB-COD-CANCEL/)).toBeInTheDocument();
        expect(screen.getByText('Đã thanh toán • Không thể hủy')).toBeInTheDocument();

        // Issue QR and copy payload
        const qrButtons = screen.getAllByRole('button', { name: /Xem mã QR/i });
        fireEvent.click(qrButtons[1]);
        expect(
            await screen.findByText('ecobite://pickup?order_id=ord-paid-lock&sig=hmac')
        ).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: /Sao chép/i }));
        expect(await screen.findByText('Đã copy')).toBeInTheDocument();
        fireEvent.click(screen.getAllByRole('button', { name: /^Đóng$/i })[0]);

        // Cancel unpaid order
        fireEvent.click(screen.getByRole('button', { name: /Hủy đơn/i }));
        await waitFor(() => {
            expect(orderService.cancelOrder).toHaveBeenCalledWith('ord-cod-cancel');
        });

        // Filter tab
        fireEvent.click(screen.getByRole('button', { name: /Hoàn thành/i }));
        await waitFor(() => {
            expect(orderService.getMyOrders).toHaveBeenCalledWith('COMPLETED');
        });
    });
});
