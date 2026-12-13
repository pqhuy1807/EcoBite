import React from 'react';
import { render, screen } from '@testing-library/react';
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
});
