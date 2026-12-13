import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import LoginPage from '@/app/login/page';
import RegisterPage from '@/app/register/page';
import { authService } from '@/services/auth.service';
import { storeService } from '@/services/store.service';

const pushMock = vi.fn();

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: pushMock,
        replace: vi.fn(),
        back: vi.fn(),
    }),
}));

vi.mock('@/services/auth.service', () => ({
    authService: {
        register: vi.fn(),
        login: vi.fn(),
        logout: vi.fn(),
    },
}));

vi.mock('@/services/store.service', () => ({
    storeService: {
        getMyStore: vi.fn(),
    },
}));

function renderWithQuery(ui: React.ReactElement) {
    const queryClient = new QueryClient({
        defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    return {
        queryClient,
        ...render(
            <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>
        ),
    };
}

describe('Auth Pages (/register & /login)', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
    });

    describe('RegisterPage (C11 - Consumer-only)', () => {
        it('chỉ hiển thị đăng ký Consumer (không còn store-partner/Manager/Member/Workspace ID) và chặn mật khẩu dưới 8 ký tự', () => {
            render(<RegisterPage />);

            expect(screen.queryByText(/store-partner/i)).not.toBeInTheDocument();
            expect(screen.queryByText(/Workspace ID/i)).not.toBeInTheDocument();
            expect(screen.queryByText(/Manager/i)).not.toBeInTheDocument();

            fireEvent.change(screen.getByLabelText(/Họ và tên/i), {
                target: { value: 'Nguyễn Văn A' },
            });
            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'a@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: '1234567' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign Up/i }));

            expect(screen.getByRole('alert')).toHaveTextContent(/ít nhất 8 ký tự/i);
            expect(authService.register).not.toHaveBeenCalled();
        });

        it('gửi payload Consumer-only hợp lệ (không có role/workspace_id) và chuyển hướng về /login', async () => {
            vi.mocked(authService.register).mockResolvedValueOnce({
                id: 'user-1',
                email: 'consumer@ecobite.vn',
                full_name: 'Nguyễn Văn A',
                role: 'CONSUMER',
            });

            render(<RegisterPage />);

            fireEvent.change(screen.getByLabelText(/Họ và tên/i), {
                target: { value: '  Nguyễn Văn A  ' },
            });
            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'consumer@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Số điện thoại/i), {
                target: { value: '0901234567' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'SecurePass123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign Up/i }));

            await waitFor(() => {
                expect(authService.register).toHaveBeenCalledTimes(1);
            });

            const sentPayload = vi.mocked(authService.register).mock.calls[0][0];
            expect(sentPayload).toEqual({
                full_name: 'Nguyễn Văn A',
                email: 'consumer@ecobite.vn',
                phone: '0901234567',
                password: 'SecurePass123',
            });
            expect(sentPayload).not.toHaveProperty('role');
            expect(sentPayload).not.toHaveProperty('workspace_id');
            expect(pushMock).toHaveBeenCalledWith('/login');
        });

        it('hiển thị đúng thông báo lỗi thật từ backend khi đăng ký thất bại', async () => {
            vi.mocked(authService.register).mockRejectedValueOnce({
                isAxiosError: true,
                response: {
                    status: 400,
                    data: { detail: 'Email already registered' },
                },
            });

            render(<RegisterPage />);

            fireEvent.change(screen.getByLabelText(/Họ và tên/i), {
                target: { value: 'Trần B' },
            });
            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'dup@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'Password123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign Up/i }));

            expect(await screen.findByRole('alert')).toHaveTextContent(
                'Email already registered'
            );
            expect(pushMock).not.toHaveBeenCalled();
        });
    });

    describe('LoginPage (C12 - authService.login, cache clear & role routing)', () => {
        it('gọi authService.login, xóa React Query cache và điều hướng CONSUMER về /', async () => {
            vi.mocked(authService.login).mockResolvedValueOnce({
                access_token: 'acc-1',
                refresh_token: 'ref-1',
                token_type: 'bearer',
                expires_in: 3600,
                user: {
                    id: 'c1',
                    email: 'consumer@ecobite.vn',
                    full_name: 'Consumer',
                    role: 'CONSUMER',
                },
            });

            const { queryClient } = renderWithQuery(<LoginPage />);
            queryClient.setQueryData(['my-orders'], [{ id: 'stale-order' }]);
            const clearSpy = vi.spyOn(queryClient, 'clear');

            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'consumer@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'Password123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

            await waitFor(() => {
                expect(authService.login).toHaveBeenCalledWith({
                    email: 'consumer@ecobite.vn',
                    password: 'Password123',
                });
            });

            expect(clearSpy).toHaveBeenCalledTimes(1);
            expect(pushMock).toHaveBeenCalledWith('/');
        });

        it('điều hướng ADMIN về /admin', async () => {
            vi.mocked(authService.login).mockResolvedValueOnce({
                access_token: 'acc-admin',
                refresh_token: 'ref-admin',
                token_type: 'bearer',
                expires_in: 3600,
                user: {
                    id: 'a1',
                    email: 'admin@ecobite.vn',
                    full_name: 'Admin',
                    role: 'ADMIN',
                },
            });

            renderWithQuery(<LoginPage />);

            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'admin@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'AdminPass123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

            await waitFor(() => {
                expect(pushMock).toHaveBeenCalledWith('/admin');
            });
        });

        it('điều hướng STORE_PARTNER đã có cửa hàng về /store/menu', async () => {
            vi.mocked(authService.login).mockResolvedValueOnce({
                access_token: 'acc-partner',
                refresh_token: 'ref-partner',
                token_type: 'bearer',
                expires_in: 3600,
                user: {
                    id: 'p1',
                    email: 'partner@ecobite.vn',
                    full_name: 'Partner',
                    role: 'STORE_PARTNER',
                },
            });
            vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
                id: 'store-1',
                name: 'Tiệm Bánh Xanh',
                address: '123 Lê Lợi',
                kyc_status: 'APPROVED',
            });

            renderWithQuery(<LoginPage />);

            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'partner@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'PartnerPass123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

            await waitFor(() => {
                expect(storeService.getMyStore).toHaveBeenCalledTimes(1);
                expect(pushMock).toHaveBeenCalledWith('/store/menu');
            });
        });

        it('điều hướng STORE_PARTNER chưa có cửa hàng (404) về /store/onboard', async () => {
            vi.mocked(authService.login).mockResolvedValueOnce({
                access_token: 'acc-partner-new',
                refresh_token: 'ref-partner-new',
                token_type: 'bearer',
                expires_in: 3600,
                user: {
                    id: 'p2',
                    email: 'newpartner@ecobite.vn',
                    full_name: 'New Partner',
                    role: 'STORE_PARTNER',
                },
            });
            vi.mocked(storeService.getMyStore).mockRejectedValueOnce({
                response: { status: 404 },
            });

            renderWithQuery(<LoginPage />);

            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'newpartner@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'PartnerPass123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

            await waitFor(() => {
                expect(pushMock).toHaveBeenCalledWith('/store/onboard');
            });
        });

        it('hiển thị lỗi thật từ backend (vd 403 Inactive user) và không hiển thị câu hardcode sai mật khẩu', async () => {
            vi.mocked(authService.login).mockRejectedValueOnce({
                isAxiosError: true,
                response: {
                    status: 403,
                    data: { detail: 'Inactive user' },
                },
            });

            renderWithQuery(<LoginPage />);

            fireEvent.change(screen.getByLabelText(/Email Address/i), {
                target: { value: 'blocked@ecobite.vn' },
            });
            fireEvent.change(screen.getByLabelText(/Password/i), {
                target: { value: 'Password123' },
            });
            fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

            expect(await screen.findByRole('alert')).toHaveTextContent('Inactive user');
            expect(
                screen.queryByText(/Mật khẩu không khớp với tài khoản này/i)
            ).not.toBeInTheDocument();
        });
    });
});
