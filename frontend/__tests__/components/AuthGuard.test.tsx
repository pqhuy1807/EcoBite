import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import { AuthGuard } from '@/components/auth/AuthGuard';

const replaceMock = vi.fn();

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        replace: replaceMock,
        push: vi.fn(),
    }),
}));

describe('AuthGuard', () => {
    beforeEach(() => {
        localStorage.clear();
        replaceMock.mockReset();
    });

    it('chuyển hướng về /login khi chưa có access_token', async () => {
        render(
            <AuthGuard allowedRoles={['ADMIN']}>
                <div>Noi dung bao mat</div>
            </AuthGuard>
        );

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/login');
        });
        expect(screen.queryByText('Noi dung bao mat')).not.toBeInTheDocument();
    });

    it('chặn bypass khi có access_token nhưng thiếu user trong localStorage với route có allowedRoles', async () => {
        localStorage.setItem('access_token', 'orphan-jwt-token');

        render(
            <AuthGuard allowedRoles={['ADMIN']}>
                <div>Trang Admin KYC</div>
            </AuthGuard>
        );

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/login');
        });
        expect(localStorage.getItem('access_token')).toBeNull();
        expect(screen.queryByText('Trang Admin KYC')).not.toBeInTheDocument();
    });

    it('xóa auth hỏng và chuyển về /login khi user JSON lỗi hoặc thiếu role', async () => {
        localStorage.setItem('access_token', 'stale-token');
        localStorage.setItem('user', JSON.stringify({ id: 'u1' }));

        render(
            <AuthGuard allowedRoles={['STORE_PARTNER']}>
                <div>Trang Doi Tac</div>
            </AuthGuard>
        );

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/login');
        });
        expect(localStorage.getItem('access_token')).toBeNull();
        expect(localStorage.getItem('user')).toBeNull();
        expect(screen.queryByText('Trang Doi Tac')).not.toBeInTheDocument();
    });

    it('chuyển hướng về / khi người dùng không đủ quyền truy cập', async () => {
        localStorage.setItem('access_token', 'fake-jwt-token');
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'u1',
                email: 'consumer@ecobite.vn',
                full_name: 'Nguoi Mua',
                role: 'CONSUMER',
            })
        );

        render(
            <AuthGuard allowedRoles={['ADMIN']}>
                <div>Trang Admin KYC</div>
            </AuthGuard>
        );

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/');
        });
        expect(screen.queryByText('Trang Admin KYC')).not.toBeInTheDocument();
    });

    it('hiển thị nội dung khi người dùng có đúng vai trò cho phép và phản ứng ngay khi đăng xuất (ecobite-auth-change)', async () => {
        localStorage.setItem('access_token', 'fake-jwt-token');
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'u2',
                email: 'admin@ecobite.vn',
                full_name: 'Quan Tri Vien',
                role: 'admin',
            })
        );

        render(
            <AuthGuard allowedRoles={['ADMIN']}>
                <div>Trang Admin KYC</div>
            </AuthGuard>
        );

        expect(await screen.findByText('Trang Admin KYC')).toBeInTheDocument();
        expect(replaceMock).not.toHaveBeenCalled();

        act(() => {
            localStorage.removeItem('access_token');
            localStorage.removeItem('user');
            window.dispatchEvent(new Event('ecobite-auth-change'));
        });

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/login');
        });
        expect(screen.queryByText('Trang Admin KYC')).not.toBeInTheDocument();
    });
});
