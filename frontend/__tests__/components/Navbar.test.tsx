import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { BottomNavigation } from '@/components/ui/BottomNavigation';
import { Navbar } from '@/components/ui/Navbar';
import { authService } from '@/services/auth.service';

const pushMock = vi.fn();

vi.mock('next/navigation', () => ({
    usePathname: () => '/',
    useRouter: () => ({
        push: pushMock,
        replace: vi.fn(),
    }),
}));

vi.mock('@/services/auth.service', () => ({
    authService: {
        logout: vi.fn(),
    },
}));

function renderWithQuery(ui: React.ReactElement, queryClient?: QueryClient) {
    const client =
        queryClient ??
        new QueryClient({
            defaultOptions: { queries: { retry: false } },
        });
    return {
        client,
        ...render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>),
    };
}

describe('Navbar phân quyền theo vai trò', () => {
    beforeEach(() => {
        localStorage.clear();
        vi.clearAllMocks();
    });

    it('hiển thị nút Đăng nhập và Đăng ký khi là khách vãng lai', () => {
        renderWithQuery(<Navbar />);

        expect(screen.getByText('Đăng nhập')).toBeInTheDocument();
        expect(screen.getByText('Đăng ký')).toBeInTheDocument();
        expect(screen.queryByText('Duyệt KYC')).not.toBeInTheDocument();
    });

    it('hiển thị Đơn của tôi và Điểm Xanh cho vai trò CONSUMER', () => {
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'c1',
                email: 'c@ecobite.vn',
                full_name: 'Khach Hang',
                role: 'CONSUMER',
            })
        );

        renderWithQuery(<Navbar />);

        expect(screen.getAllByText('Đơn của tôi').length).toBeGreaterThan(0);
        expect(screen.getAllByText('Điểm Xanh').length).toBeGreaterThan(0);
        expect(screen.queryByText('Thực đơn gốc')).not.toBeInTheDocument();
    });

    it('hiển thị bộ menu đối tác cho vai trò STORE_PARTNER', () => {
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 's1',
                email: 's@ecobite.vn',
                full_name: 'Chu Quan',
                role: 'STORE_PARTNER',
            })
        );

        renderWithQuery(<Navbar />);

        expect(screen.getAllByText('Thực đơn gốc').length).toBeGreaterThan(0);
        expect(screen.getAllByText('Món dư cuối ca').length).toBeGreaterThan(0);
        expect(screen.getAllByText('Quét QR Quán').length).toBeGreaterThan(0);
    });

    it('hiển thị Duyệt KYC cho vai trò ADMIN', () => {
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'a1',
                email: 'a@ecobite.vn',
                full_name: 'Admin EcoBite',
                role: 'ADMIN',
            })
        );

        renderWithQuery(<Navbar />);

        expect(screen.getAllByText('Duyệt KYC').length).toBeGreaterThan(0);
    });

    it('xóa toàn bộ React Query cache khi bấm Đăng xuất để tránh rò rỉ dữ liệu giữa tài khoản', () => {
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'c1',
                email: 'c@ecobite.vn',
                full_name: 'Khach Hang',
                role: 'CONSUMER',
            })
        );

        const queryClient = new QueryClient();
        queryClient.setQueryData(['my-orders'], [{ id: 'order-user-1' }]);
        const clearSpy = vi.spyOn(queryClient, 'clear');

        renderWithQuery(<Navbar />, queryClient);

        fireEvent.click(screen.getByRole('button', { name: /Đăng xuất/i }));

        expect(authService.logout).toHaveBeenCalledTimes(1);
        expect(clearSpy).toHaveBeenCalledTimes(1);
        expect(queryClient.getQueryData(['my-orders'])).toBeUndefined();
        expect(pushMock).toHaveBeenCalledWith('/login');
    });

    it('ẩn thanh sub-nav di động trùng lặp cho CONSUMER, gắn aria-label Đăng xuất và rút gọn nhãn BottomNavigation', () => {
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'c2',
                email: 'c2@ecobite.vn',
                full_name: 'An',
                role: 'CONSUMER',
            })
        );

        renderWithQuery(
            <>
                <Navbar />
                <BottomNavigation />
            </>
        );

        expect(screen.getByRole('button', { name: 'Đăng xuất' })).toHaveAttribute(
            'aria-label',
            'Đăng xuất'
        );
        expect(
            screen.queryByRole('navigation', { name: 'Điều hướng di động' })
        ).not.toBeInTheDocument();
        expect(screen.getByText('Khẩu vị')).toBeInTheDocument();
        const prefLinks = screen.getAllByRole('link', { name: 'Khẩu vị & Dị ứng' });
        expect(prefLinks.length).toBe(2);
        prefLinks.forEach((link) => {
            expect(link).toHaveAttribute('href', '/profile/preferences');
        });
    });
});
