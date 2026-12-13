import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import StoreOnboardPage from '@/app/store/onboard/page';
import { storeService } from '@/services/store.service';

const pushMock = vi.fn();
const replaceMock = vi.fn();
const refreshLocationMock = vi.fn();

let mockGeoState = {
    coords: { lat: 10.7769, lng: 106.7009 },
    isLoading: false,
    error: null as string | null,
    isFallback: false,
    refreshLocation: refreshLocationMock,
};

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: pushMock,
        replace: replaceMock,
        back: vi.fn(),
    }),
}));

vi.mock('@/hooks/useGeolocation', () => ({
    useGeolocation: () => mockGeoState,
}));

vi.mock('@/services/store.service', () => ({
    storeService: {
        getMyStore: vi.fn(),
        onboardStore: vi.fn(),
    },
}));

function loginAsStorePartner() {
    localStorage.setItem('access_token', 'partner-jwt');
    localStorage.setItem(
        'user',
        JSON.stringify({
            id: 'partner-1',
            email: 'partner@ecobite.vn',
            full_name: 'Chủ Quán',
            role: 'STORE_PARTNER',
        })
    );
}

describe('StoreOnboardPage (C13)', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
        mockGeoState = {
            coords: { lat: 10.7769, lng: 106.7009 },
            isLoading: false,
            error: null,
            isFallback: false,
            refreshLocation: refreshLocationMock,
        };
    });

    it('chặn CONSUMER truy cập /store/onboard qua AuthGuard', async () => {
        localStorage.setItem('access_token', 'consumer-jwt');
        localStorage.setItem(
            'user',
            JSON.stringify({
                id: 'c1',
                email: 'c@ecobite.vn',
                full_name: 'Consumer',
                role: 'CONSUMER',
            })
        );

        render(<StoreOnboardPage />);

        await waitFor(() => {
            expect(replaceMock).toHaveBeenCalledWith('/');
        });
        expect(storeService.getMyStore).not.toHaveBeenCalled();
    });

    it('gọi thật POST /stores/onboard, chặn URL scheme không hợp lệ và đồng bộ GPS khi coords cập nhật', async () => {
        loginAsStorePartner();
        vi.mocked(storeService.getMyStore).mockRejectedValueOnce({
            response: { status: 404 },
        });
        vi.mocked(storeService.onboardStore).mockResolvedValueOnce({
            id: 'store-new-1',
            name: 'Tiệm Bánh Mì Xanh',
            kyc_status: 'PENDING',
            message: 'Submitted',
        });

        const { rerender } = render(<StoreOnboardPage />);

        const nameInput = await screen.findByLabelText(/Tên cửa hàng/i);
        const addressInput = screen.getByLabelText(/Địa chỉ kinh doanh/i);
        const phoneInput = screen.getByLabelText(/Số điện thoại liên hệ/i);
        const descInput = screen.getByLabelText(/Mô tả cửa hàng/i);
        const kycUrlInput = screen.getByLabelText(/Đường dẫn Giấy chứng nhận ATVSTP/i);
        const latInput = screen.getByLabelText(/Vĩ độ/i) as HTMLInputElement;
        const lngInput = screen.getByLabelText(/Kinh độ/i) as HTMLInputElement;

        // Trigger GPS sync and simulate updated coordinates
        fireEvent.click(screen.getByRole('button', { name: /Lấy tọa độ GPS hiện tại/i }));
        expect(refreshLocationMock).toHaveBeenCalledTimes(1);

        mockGeoState = {
            ...mockGeoState,
            coords: { lat: 10.8123, lng: 106.6543 },
        };
        rerender(<StoreOnboardPage />);

        await waitFor(() => {
            expect(latInput.value).toBe('10.8123');
            expect(lngInput.value).toBe('106.6543');
        });

        fireEvent.change(nameInput, { target: { value: 'Tiệm Bánh Mì Xanh' } });
        fireEvent.change(addressInput, { target: { value: '227 Nguyễn Văn Cừ, Q5' } });
        fireEvent.change(phoneInput, { target: { value: '0901234567' } });
        fireEvent.change(descInput, { target: { value: 'Bánh mì tươi cuối ngày' } });

        // Invalid URL scheme blocked
        fireEvent.change(kycUrlInput, { target: { value: 'javascript:alert(1)' } });
        fireEvent.click(screen.getByRole('button', { name: /Gửi hồ sơ xác minh/i }));

        expect(screen.getByRole('alert')).toHaveTextContent(/http:\/\/ hoặc https:\/\//i);
        expect(storeService.onboardStore).not.toHaveBeenCalled();

        // Valid HTTPS URL submits to POST /stores/onboard
        fireEvent.change(kycUrlInput, {
            target: { value: 'https://cdn.ecobite.vn/kyc/license.pdf' },
        });
        fireEvent.click(screen.getByRole('button', { name: /Gửi hồ sơ xác minh/i }));

        await waitFor(() => {
            expect(storeService.onboardStore).toHaveBeenCalledWith({
                name: 'Tiệm Bánh Mì Xanh',
                description: 'Bánh mì tươi cuối ngày',
                address: '227 Nguyễn Văn Cừ, Q5',
                phone: '0901234567',
                latitude: 10.8123,
                longitude: 106.6543,
                kyc_license_url: 'https://cdn.ecobite.vn/kyc/license.pdf',
            });
        });

        expect(
            await screen.findByText(/Hồ sơ KYC đang chờ xét duyệt/i)
        ).toBeInTheDocument();
    });

    it('hiển thị lỗi thật từ API khi gửi hồ sơ thất bại và KHÔNG BAO GIỜ giả lập PENDING', async () => {
        loginAsStorePartner();
        vi.mocked(storeService.getMyStore).mockRejectedValueOnce({
            response: { status: 404 },
        });
        vi.mocked(storeService.onboardStore).mockRejectedValueOnce({
            isAxiosError: true,
            response: {
                status: 400,
                data: { detail: 'Store already registered for this owner' },
            },
        });

        render(<StoreOnboardPage />);

        fireEvent.change(await screen.findByLabelText(/Tên cửa hàng/i), {
            target: { value: 'Quán Phở Xanh' },
        });
        fireEvent.change(screen.getByLabelText(/Địa chỉ kinh doanh/i), {
            target: { value: '10 Lê Lợi, Q1' },
        });
        fireEvent.click(screen.getByRole('button', { name: /Gửi hồ sơ xác minh/i }));

        expect(await screen.findByRole('alert')).toHaveTextContent(
            'Store already registered for this owner'
        );
        expect(
            screen.queryByText(/Hồ sơ KYC đang chờ xét duyệt/i)
        ).not.toBeInTheDocument();
    });

    it('hiển thị banner APPROVED kèm link /store/menu khi cửa hàng đã được duyệt', async () => {
        loginAsStorePartner();
        vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
            id: 'store-approved',
            name: 'Bếp Chay An Lạc',
            address: '45 Hai Bà Trưng',
            kyc_status: 'APPROVED',
        });

        render(<StoreOnboardPage />);

        expect(
            await screen.findByText(/Hồ sơ cửa hàng đã được phê duyệt/i)
        ).toBeInTheDocument();
        const menuLink = screen.getByRole('link', { name: /Quản lý Thực đơn gốc/i });
        expect(menuLink).toHaveAttribute('href', '/store/menu');
    });

    it('hiển thị lý do từ chối khi hồ sơ ở trạng thái REJECTED và cho phép gửi lại', async () => {
        loginAsStorePartner();
        vi.mocked(storeService.getMyStore).mockResolvedValueOnce({
            id: 'store-rejected',
            name: 'Quán Cơm Tấm Bị Từ Chối',
            address: '88 Trần Hưng Đạo',
            latitude: 10.76,
            longitude: 106.69,
            kyc_status: 'REJECTED',
            kyc_reject_reason: 'Ảnh giấy phép ATVSTP đã hết hạn',
        });

        render(<StoreOnboardPage />);

        expect(
            await screen.findByText(/Ảnh giấy phép ATVSTP đã hết hạn/i)
        ).toBeInTheDocument();
        expect(
            (screen.getByLabelText(/Tên cửa hàng/i) as HTMLInputElement).value
        ).toBe('Quán Cơm Tấm Bị Từ Chối');
    });
});
