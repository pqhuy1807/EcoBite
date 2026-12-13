'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { AuthGuard } from '@/components/auth/AuthGuard';
import { useGeolocation } from '@/hooks/useGeolocation';
import { extractApiErrorMessage } from '@/lib/api-client';
import { isSafeHttpUrl } from '@/lib/utils';
import { storeService } from '@/services/store.service';
import type { StoreDetailResponse, StoreOnboardResponse } from '@/types/api';

const ONBOARD_ALLOWED_ROLES = ['STORE_PARTNER', 'ADMIN'];

function StoreOnboardContent() {
    const router = useRouter();
    const { coords, refreshLocation, isLoading: isGeoLoading } = useGeolocation();

    const [checkingStore, setCheckingStore] = useState(true);
    const [existingStore, setExistingStore] = useState<StoreDetailResponse | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);
    const [submittedStore, setSubmittedStore] = useState<StoreOnboardResponse | null>(null);

    const [storeName, setStoreName] = useState('');
    const [description, setDescription] = useState('');
    const [phone, setPhone] = useState('');
    const [address, setAddress] = useState('');
    const [latitude, setLatitude] = useState<string>('10.762622');
    const [longitude, setLongitude] = useState<string>('106.682171');
    const [kycLicenseUrl, setKycLicenseUrl] = useState('');
    const [hasRequestedGps, setHasRequestedGps] = useState(false);

    const [isSubmitting, setIsSubmitting] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const checkExistingStore = useCallback(async () => {
        setCheckingStore(true);
        setLoadError(null);
        try {
            const store = await storeService.getMyStore();
            setExistingStore(store);
            if (store.kyc_status === 'REJECTED') {
                setStoreName(store.name || '');
                setDescription(store.description || '');
                setPhone(store.phone || '');
                setAddress(store.address || '');
                if (store.latitude !== null && store.latitude !== undefined) {
                    setLatitude(String(store.latitude));
                }
                if (store.longitude !== null && store.longitude !== undefined) {
                    setLongitude(String(store.longitude));
                }
                setKycLicenseUrl(store.kyc_license_url || '');
            }
        } catch (err: unknown) {
            const status = (err as { response?: { status?: number } })?.response?.status;
            if (status === 404) {
                setExistingStore(null);
            } else {
                setLoadError(
                    extractApiErrorMessage(
                        err,
                        'Không thể kiểm tra trạng thái cửa hàng hiện tại.'
                    )
                );
            }
        } finally {
            setCheckingStore(false);
        }
    }, []);

    useEffect(() => {
        void checkExistingStore();
    }, [checkExistingStore]);

    useEffect(() => {
        if (hasRequestedGps && !isGeoLoading && coords) {
            setLatitude(String(coords.lat));
            setLongitude(String(coords.lng));
        }
    }, [hasRequestedGps, isGeoLoading, coords]);

    const handleGetCurrentGps = () => {
        setHasRequestedGps(true);
        refreshLocation();
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);

        const trimmedName = storeName.trim();
        const trimmedAddress = address.trim();
        const trimmedDescription = description.trim();
        const trimmedPhone = phone.trim();
        const trimmedLicenseUrl = kycLicenseUrl.trim();

        if (!trimmedName || !trimmedAddress) {
            setError('Vui lòng điền đầy đủ tên cửa hàng và địa chỉ kinh doanh.');
            return;
        }

        const parsedLat = Number(latitude.trim());
        const parsedLng = Number(longitude.trim());
        if (
            !latitude.trim() ||
            !longitude.trim() ||
            !Number.isFinite(parsedLat) ||
            !Number.isFinite(parsedLng) ||
            parsedLat < -90 ||
            parsedLat > 90 ||
            parsedLng < -180 ||
            parsedLng > 180
        ) {
            setError(
                'Tọa độ không hợp lệ. Vĩ độ phải trong [-90, 90] và kinh độ trong [-180, 180].'
            );
            return;
        }

        if (trimmedLicenseUrl && !isSafeHttpUrl(trimmedLicenseUrl)) {
            setError(
                'Đường dẫn giấy chứng nhận ATVSTP phải là URL hợp lệ bắt đầu bằng http:// hoặc https://.'
            );
            return;
        }

        setIsSubmitting(true);
        try {
            const res = await storeService.onboardStore({
                name: trimmedName,
                description: trimmedDescription || undefined,
                address: trimmedAddress,
                phone: trimmedPhone || undefined,
                latitude: parsedLat,
                longitude: parsedLng,
                kyc_license_url: trimmedLicenseUrl || undefined,
            });
            setSubmittedStore(res);
        } catch (err: unknown) {
            setError(
                extractApiErrorMessage(
                    err,
                    'Không thể gửi hồ sơ đăng ký cửa hàng. Vui lòng thử lại.'
                )
            );
        } finally {
            setIsSubmitting(false);
        }
    };

    if (checkingStore) {
        return (
            <div className="mx-auto max-w-3xl space-y-4 px-4 py-12">
                <div className="h-24 animate-pulse rounded-2xl bg-gray-100" />
                <div className="h-80 animate-pulse rounded-2xl bg-gray-100" />
            </div>
        );
    }

    if (loadError) {
        return (
            <div className="flex min-h-screen items-center justify-center bg-[#F4F7F5] px-4 py-10">
                <div className="w-full max-w-md rounded-2xl border border-red-200 bg-white p-8 text-center shadow-sm">
                    <p role="alert" className="text-sm font-medium text-red-600">
                        {loadError}
                    </p>
                    <button
                        type="button"
                        onClick={() => void checkExistingStore()}
                        className="mt-5 w-full rounded-xl bg-[#10B981] py-2.5 text-sm font-semibold text-white transition hover:bg-[#0D9668]"
                    >
                        Thử lại
                    </button>
                </div>
            </div>
        );
    }

    if (submittedStore || existingStore?.kyc_status === 'PENDING') {
        const displayName = submittedStore?.name ?? existingStore?.name;
        return (
            <div className="flex min-h-screen items-center justify-center bg-[#F4F7F5] px-4 py-10">
                <div className="w-full max-w-md rounded-2xl bg-white p-8 text-center shadow-sm">
                    <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-[#FEF3C7] text-2xl text-[#B45309]">
                        ⏳
                    </div>
                    <h2 className="text-xl font-bold text-gray-900">
                        Hồ sơ KYC đang chờ xét duyệt
                    </h2>
                    {displayName && (
                        <p className="mt-1 text-sm font-semibold text-gray-800">
                            {displayName}
                        </p>
                    )}
                    <p className="mt-3 text-sm leading-relaxed text-gray-600">
                        Cảm ơn bạn đã đăng ký đối tác EcoBite. Đội ngũ quản trị sẽ kiểm tra
                        giấy phép ATVSTP và phản hồi trong vòng 24 giờ.
                    </p>

                    <div className="mt-5 inline-block rounded-full bg-[#FEF3C7] px-4 py-1.5 text-xs font-semibold text-[#92400E]">
                        Trạng thái: Đang chờ duyệt (PENDING)
                    </div>

                    <button
                        type="button"
                        onClick={() => router.push('/')}
                        className="mt-6 w-full rounded-xl border border-gray-300 bg-white py-3 text-sm font-semibold text-gray-800 transition hover:bg-gray-50"
                    >
                        Quay về trang chủ
                    </button>
                </div>
            </div>
        );
    }

    if (existingStore?.kyc_status === 'APPROVED') {
        return (
            <div className="flex min-h-screen items-center justify-center bg-[#F4F7F5] px-4 py-10">
                <div className="w-full max-w-md rounded-2xl border border-emerald-200 bg-white p-8 text-center shadow-sm">
                    <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-2xl text-emerald-700">
                        ✓
                    </div>
                    <h2 className="text-xl font-bold text-gray-900">
                        Hồ sơ cửa hàng đã được phê duyệt
                    </h2>
                    <p className="mt-2 text-sm font-semibold text-emerald-700">
                        {existingStore.name}
                    </p>
                    <p className="mt-2 text-sm text-gray-600">
                        Cửa hàng của bạn đã vượt qua xác minh KYC (APPROVED). Bạn có thể quản
                        lý thực đơn gốc và mở bán món dư ngay bây giờ.
                    </p>
                    <div className="mt-6 flex flex-col gap-2.5">
                        <Link
                            href="/store/menu"
                            className="w-full rounded-xl bg-[#10B981] py-3 text-sm font-semibold text-white transition hover:bg-[#0D9668]"
                        >
                            Đi tới Quản lý Thực đơn gốc →
                        </Link>
                        <Link
                            href="/store/dishes"
                            className="w-full rounded-xl border border-gray-300 bg-white py-3 text-sm font-semibold text-gray-800 transition hover:bg-gray-50"
                        >
                            Mở bán Món dư cuối ca
                        </Link>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-[#F4F7F5] px-4 py-8 sm:py-12">
            <div className="mx-auto w-full max-w-3xl rounded-2xl bg-white p-6 shadow-sm sm:p-10">
                {/* Thanh Stepper 3 bước */}
                <div className="mb-8 flex flex-wrap items-center justify-between gap-2 border-b border-gray-100 pb-5 text-xs sm:text-sm">
                    <div className="flex items-center gap-2 font-medium text-gray-700">
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#10B981] text-xs text-white">
                            ✓
                        </span>
                        <span>Tạo tài khoản</span>
                    </div>
                    <div className="hidden h-px flex-1 bg-gray-200 sm:mx-4 sm:block" />
                    <div className="flex items-center gap-2 font-semibold text-[#0F8A5F]">
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#E6F7F0] text-xs text-[#0F8A5F]">
                            2
                        </span>
                        <span>Xác minh KYC</span>
                    </div>
                    <div className="hidden h-px flex-1 bg-gray-200 sm:mx-4 sm:block" />
                    <div className="flex items-center gap-2 text-gray-400">
                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-gray-100 text-xs text-gray-500">
                            3
                        </span>
                        <span>Bắt đầu cứu trợ</span>
                    </div>
                </div>

                {/* Tiêu đề Form */}
                <div className="mb-6">
                    <h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
                        Đăng ký Đối tác Cửa hàng EcoBite
                    </h1>
                    <p className="mt-1 text-xs text-gray-500 sm:text-sm">
                        Hoàn tất thông tin cửa hàng và đường dẫn chứng nhận An toàn vệ sinh thực
                        phẩm để gửi xét duyệt đối tác.
                    </p>
                </div>

                {existingStore?.kyc_status === 'REJECTED' && (
                    <div
                        role="status"
                        className="mb-5 rounded-xl border border-red-300 bg-red-50 p-4 text-xs text-red-800"
                    >
                        <p className="font-bold">
                            Hồ sơ trước đó của &ldquo;{existingStore.name}&rdquo; đã bị từ chối
                            (REJECTED)
                        </p>
                        {existingStore.kyc_reject_reason && (
                            <p className="mt-1">Lý do: {existingStore.kyc_reject_reason}</p>
                        )}
                        <p className="mt-1 text-red-700">
                            Vui lòng chỉnh sửa thông tin bên dưới và gửi lại hồ sơ xác minh.
                        </p>
                    </div>
                )}

                {error && (
                    <div
                        role="alert"
                        className="mb-5 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-600"
                    >
                        {error}
                    </div>
                )}

                <form onSubmit={handleSubmit} className="space-y-6">
                    {/* Khối 1: Thông tin cửa hàng */}
                    <div className="space-y-4">
                        <h2 className="text-sm font-bold text-gray-800">
                            Thông tin cửa hàng
                        </h2>
                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            <div>
                                <label
                                    htmlFor="onboard-store-name"
                                    className="mb-1 block text-xs font-medium text-gray-700"
                                >
                                    Tên cửa hàng / Quán ăn *
                                </label>
                                <input
                                    id="onboard-store-name"
                                    type="text"
                                    value={storeName}
                                    onChange={(e) => setStoreName(e.target.value)}
                                    placeholder="VD: Tiệm Bánh Mì Xanh"
                                    className="w-full rounded-lg border border-gray-200 px-3.5 py-2.5 text-sm outline-none focus:border-[#10B981]"
                                />
                            </div>
                            <div>
                                <label
                                    htmlFor="onboard-phone"
                                    className="mb-1 block text-xs font-medium text-gray-700"
                                >
                                    Số điện thoại liên hệ
                                </label>
                                <input
                                    id="onboard-phone"
                                    type="tel"
                                    value={phone}
                                    onChange={(e) => setPhone(e.target.value)}
                                    placeholder="VD: 0901234567"
                                    className="w-full rounded-lg border border-gray-200 px-3.5 py-2.5 text-sm outline-none focus:border-[#10B981]"
                                />
                            </div>
                        </div>

                        <div>
                            <label
                                htmlFor="onboard-address"
                                className="mb-1 block text-xs font-medium text-gray-700"
                            >
                                Địa chỉ kinh doanh chi tiết *
                            </label>
                            <input
                                id="onboard-address"
                                type="text"
                                value={address}
                                onChange={(e) => setAddress(e.target.value)}
                                placeholder="VD: 227 Nguyễn Văn Cừ, Phường 4, Quận 5, TP.HCM"
                                className="w-full rounded-lg border border-gray-200 px-3.5 py-2.5 text-sm outline-none focus:border-[#10B981]"
                            />
                        </div>

                        <div>
                            <label
                                htmlFor="onboard-description"
                                className="mb-1 block text-xs font-medium text-gray-700"
                            >
                                Mô tả cửa hàng (tùy chọn)
                            </label>
                            <textarea
                                id="onboard-description"
                                rows={2}
                                value={description}
                                onChange={(e) => setDescription(e.target.value)}
                                placeholder="VD: Bánh mì tươi nướng mỗi ngày, mở bán giải cứu cuối ca từ 19h."
                                className="w-full rounded-lg border border-gray-200 px-3.5 py-2.5 text-sm outline-none focus:border-[#10B981]"
                            />
                        </div>
                    </div>

                    {/* Khối 2: Định vị tọa độ quán */}
                    <div className="space-y-3 border-t border-gray-100 pt-5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                            <h2 className="text-sm font-bold text-gray-800">
                                Định vị tọa độ quán
                            </h2>
                            <button
                                type="button"
                                onClick={handleGetCurrentGps}
                                disabled={isGeoLoading}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-[#10B981] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F8A5F] transition hover:bg-[#E6F7F0] disabled:opacity-50"
                            >
                                <span>📍</span>
                                <span>
                                    {isGeoLoading ? 'Đang lấy GPS...' : 'Lấy tọa độ GPS hiện tại'}
                                </span>
                            </button>
                        </div>

                        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                            <div>
                                <label
                                    htmlFor="onboard-latitude"
                                    className="mb-1 block text-xs font-medium text-gray-700"
                                >
                                    Vĩ độ (Latitude) *
                                </label>
                                <input
                                    id="onboard-latitude"
                                    type="text"
                                    value={latitude}
                                    onChange={(e) => {
                                        setHasRequestedGps(false);
                                        setLatitude(e.target.value);
                                    }}
                                    className="w-full rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-sm text-gray-800 outline-none focus:border-[#10B981] focus:bg-white"
                                />
                            </div>
                            <div>
                                <label
                                    htmlFor="onboard-longitude"
                                    className="mb-1 block text-xs font-medium text-gray-700"
                                >
                                    Kinh độ (Longitude) *
                                </label>
                                <input
                                    id="onboard-longitude"
                                    type="text"
                                    value={longitude}
                                    onChange={(e) => {
                                        setHasRequestedGps(false);
                                        setLongitude(e.target.value);
                                    }}
                                    className="w-full rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-sm text-gray-800 outline-none focus:border-[#10B981] focus:bg-white"
                                />
                            </div>
                        </div>

                        {/* Khung bản đồ mini hiển thị ghim cửa hàng */}
                        <div className="relative flex h-44 w-full items-center justify-center overflow-hidden rounded-xl border border-gray-200 bg-[#E8F0EB]">
                            <div className="flex flex-col items-center">
                                <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#10B981] text-white shadow-md">
                                    📍
                                </div>
                                <span className="mt-1.5 rounded-md bg-white px-2.5 py-1 text-xs font-semibold text-[#0F8A5F] shadow-sm">
                                    Vị trí cửa hàng ({latitude}, {longitude})
                                </span>
                            </div>
                        </div>
                    </div>

                    {/* Khối 3: Giấy phép ATVSTP */}
                    <div className="space-y-4 border-t border-gray-100 pt-5">
                        <h2 className="text-sm font-bold text-gray-800">
                            Giấy phép An toàn Vệ sinh Thực phẩm
                        </h2>
                        <div>
                            <label
                                htmlFor="onboard-kyc-url"
                                className="mb-1 block text-xs font-medium text-gray-700"
                            >
                                Đường dẫn Giấy chứng nhận ATVSTP (URL http/https)
                            </label>
                            <input
                                id="onboard-kyc-url"
                                type="text"
                                value={kycLicenseUrl}
                                onChange={(e) => setKycLicenseUrl(e.target.value)}
                                placeholder="https://example.com/certificates/atvstp.pdf"
                                className="w-full rounded-lg border border-gray-200 px-3.5 py-2.5 text-sm outline-none focus:border-[#10B981]"
                            />
                            <p className="mt-1 text-[11px] text-gray-500">
                                Dán liên kết ảnh hoặc PDF Giấy chứng nhận ATVSTP để Admin kiểm
                                duyệt nhanh chóng.
                            </p>
                        </div>
                    </div>

                    {/* Footer Action */}
                    <div className="flex items-center justify-between border-t border-gray-100 pt-5">
                        <button
                            type="button"
                            onClick={() => router.back()}
                            className="rounded-lg border border-gray-200 px-4 py-2.5 text-xs font-semibold text-gray-700 hover:bg-gray-50"
                        >
                            Quay lại
                        </button>
                        <span className="hidden text-xs text-gray-400 sm:inline">
                            Thông tin được bảo mật
                        </span>
                        <button
                            type="submit"
                            disabled={isSubmitting}
                            className="rounded-lg bg-[#10B981] px-6 py-2.5 text-xs font-semibold text-white transition hover:bg-[#0D9668] disabled:opacity-60"
                        >
                            {isSubmitting ? 'Đang gửi hồ sơ...' : 'Gửi hồ sơ xác minh →'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
}

export default function StoreOnboardPage() {
    return (
        <AuthGuard allowedRoles={ONBOARD_ALLOWED_ROLES}>
            <StoreOnboardContent />
        </AuthGuard>
    );
}
