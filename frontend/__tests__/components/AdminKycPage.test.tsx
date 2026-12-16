import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AdminKycPage from '@/app/admin/page';
import { storeService } from '@/services/store.service';

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: vi.fn(),
        replace: vi.fn(),
    }),
}));

vi.mock('@/services/store.service', () => ({
    storeService: {
        getPendingStores: vi.fn(),
        reviewStoreKyc: vi.fn(),
    },
}));

describe('AdminKycPage (H14 - XSS URL Guard)', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
        localStorage.setItem('access_token', 'admin-jwt');
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'admin-1',
                email: 'admin@ecobite.vn',
                full_name: 'Admin EcoBite',
                role: 'ADMIN',
            })
        );
    });

    it('chặn javascript: URL không cho render thẻ <a> và hiển thị nhãn cảnh báo, đồng thời render an toàn URL https://', async () => {
        vi.mocked(storeService.getPendingStores).mockResolvedValueOnce([
            {
                id: 'store-xss',
                name: 'Quán XSS Độc Hại',
                address: '13 Evil St',
                kyc_status: 'PENDING',
                kyc_license_url: 'javascript:alert(1)',
            },
            {
                id: 'store-data-xss',
                name: 'Quán Data URI',
                address: '14 Evil St',
                kyc_status: 'PENDING',
                kyc_license_url: 'data:text/html,<script>alert(1)</script>',
            },
            {
                id: 'store-safe',
                name: 'Tiệm Bánh An Toàn',
                address: '227 Nguyễn Văn Cừ',
                kyc_status: 'PENDING',
                kyc_license_url: 'https://cdn.ecobite.vn/licenses/safe.pdf',
            },
        ]);

        render(<AdminKycPage />);

        expect(await screen.findByText('Quán XSS Độc Hại')).toBeInTheDocument();
        expect(screen.getByText('Tiệm Bánh An Toàn')).toBeInTheDocument();

        // Only the safe https:// store renders an anchor link
        const links = screen.getAllByRole('link', {
            name: /Xem giấy chứng nhận ATVSTP/i,
        });
        expect(links).toHaveLength(1);
        expect(links[0]).toHaveAttribute(
            'href',
            'https://cdn.ecobite.vn/licenses/safe.pdf'
        );
        expect(links[0]).toHaveAttribute('rel', 'noopener noreferrer');

        // Both malicious URLs render the safe warning badge instead
        const invalidBadges = screen.getAllByText('Liên kết giấy phép không hợp lệ');
        expect(invalidBadges).toHaveLength(2);
    });

    it('xử lý phê duyệt, từ chối kèm lý do bắt buộc, danh sách rỗng và nút Thử lại khi lỗi API', async () => {
        vi.mocked(storeService.getPendingStores)
            .mockRejectedValueOnce(new Error('Admin API down'))
            .mockResolvedValueOnce([
                {
                    id: 'store-a',
                    name: 'Cơm Tấm A',
                    address: '10 Lê Lợi',
                    phone: '0901234567',
                    description: 'Cơm tấm ngon',
                    kyc_status: 'PENDING',
                    kyc_license_url: null,
                },
                {
                    id: 'store-b',
                    name: 'Phở B',
                    address: '20 Hai Bà Trưng',
                    kyc_status: 'PENDING',
                    kyc_license_url: 'https://cdn.ecobite.vn/b.jpg',
                },
            ]);

        vi.mocked(storeService.reviewStoreKyc)
            .mockResolvedValueOnce({
                store_id: 'store-a',
                kyc_status: 'APPROVED',
                reject_reason: null,
                reviewed_at: '2026-12-16T00:00:00Z',
            })
            .mockResolvedValueOnce({
                store_id: 'store-b',
                kyc_status: 'REJECTED',
                reject_reason: 'Ảnh mờ',
                reviewed_at: '2026-12-16T00:00:00Z',
            });

        render(<AdminKycPage />);

        expect(await screen.findByText('Admin API down')).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: /Thử lại/i }));

        expect(await screen.findByText('Cơm Tấm A')).toBeInTheDocument();
        expect(
            screen.getByText(/Chưa đính kèm liên kết giấy chứng nhận ATVSTP/i)
        ).toBeInTheDocument();

        // Approve store-a
        const approveButtons = screen.getAllByRole('button', {
            name: /Phê duyệt \(APPROVED\)/i,
        });
        fireEvent.click(approveButtons[0]);

        await waitFor(() => {
            expect(storeService.reviewStoreKyc).toHaveBeenCalledWith(
                'store-a',
                'APPROVED'
            );
        });
        expect(
            await screen.findByText(/Đã phê duyệt cửa hàng "Cơm Tấm A"/i)
        ).toBeInTheDocument();

        // Reject store-b: test cancel & confirm with reason
        fireEvent.click(screen.getByRole('button', { name: /^Từ chối$/i }));
        const confirmRejectBtn = screen.getByRole('button', {
            name: /Xác nhận từ chối \(REJECTED\)/i,
        });
        expect(confirmRejectBtn).toBeDisabled();

        fireEvent.click(screen.getByRole('button', { name: /^Hủy$/i }));
        fireEvent.click(screen.getByRole('button', { name: /^Từ chối$/i }));
        fireEvent.change(screen.getByLabelText(/Lý do từ chối hồ sơ/i), {
            target: { value: 'Ảnh mờ' },
        });
        fireEvent.click(
            screen.getByRole('button', { name: /Xác nhận từ chối \(REJECTED\)/i })
        );

        await waitFor(() => {
            expect(storeService.reviewStoreKyc).toHaveBeenCalledWith(
                'store-b',
                'REJECTED',
                'Ảnh mờ'
            );
        });
        expect(
            await screen.findByText(
                /Không có hồ sơ cửa hàng nào đang chờ duyệt/i
            )
        ).toBeInTheDocument();
    });
});
