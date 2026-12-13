'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { extractApiErrorMessage } from '@/lib/api-client';
import { authService } from '@/services/auth.service';
import type { RegisterRequest } from '@/types/api';

export default function RegisterPage() {
    const router = useRouter();

    const [fullName, setFullName] = useState('');
    const [email, setEmail] = useState('');
    const [phone, setPhone] = useState('');
    const [password, setPassword] = useState('');

    const [error, setError] = useState<string | null>(null);
    const [isLoading, setIsLoading] = useState(false);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError(null);

        const trimmedName = fullName.trim();
        const trimmedEmail = email.trim();
        const trimmedPhone = phone.trim();

        if (!trimmedName || !trimmedEmail) {
            setError('Vui lòng nhập đầy đủ họ tên và email.');
            return;
        }

        if (password.length < 8) {
            setError('Mật khẩu cần dài ít nhất 8 ký tự.');
            return;
        }

        const payload: RegisterRequest = {
            full_name: trimmedName,
            email: trimmedEmail,
            password,
            ...(trimmedPhone ? { phone: trimmedPhone } : {}),
        };

        setIsLoading(true);
        try {
            await authService.register(payload);
            router.push('/login');
        } catch (err: unknown) {
            setError(
                extractApiErrorMessage(
                    err,
                    'Đăng ký không thành công. Email có thể đã tồn tại.'
                )
            );
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="flex min-h-screen items-center justify-center bg-[#EEF5F0] px-4 py-8">
            <div className="grid w-full max-w-4xl grid-cols-1 overflow-hidden rounded-3xl bg-white p-6 shadow-lg sm:p-10 md:grid-cols-12 md:p-14">
                {/* Cột trái: Thương hiệu EcoBite */}
                <div className="flex flex-col justify-center pb-8 text-center md:col-span-5 md:pb-0 md:pr-8 md:text-left">
                    <h1 className="text-3xl font-bold tracking-tight text-[#1E703D]">
                        Ecobite platform
                    </h1>
                    <p className="mt-2 text-sm text-gray-600">Your Food Rescue Friend</p>
                    <p className="mt-4 rounded-xl border border-emerald-100 bg-emerald-50/70 p-3 text-xs leading-relaxed text-emerald-900">
                        Dành cho Người giải cứu thực phẩm (Consumer). Đối tác cửa hàng vui
                        lòng liên hệ quản trị viên EcoBite để được cấp tài khoản.
                    </p>
                </div>

                {/* Cột phải: Biểu mẫu Đăng ký Consumer */}
                <div className="md:col-span-7">
                    <div className="mb-5">
                        <h2 className="text-2xl font-bold text-gray-900">
                            Tạo tài khoản Người giải cứu
                        </h2>
                        <p className="mt-1 text-sm text-gray-600">
                            Đăng ký miễn phí để đặt món giải cứu và tích Điểm Xanh.
                        </p>
                    </div>

                    {error && (
                        <div
                            role="alert"
                            className="mb-4 rounded-xl border border-red-300 bg-[#FEF2F2] p-3 text-xs text-red-600"
                        >
                            {error}
                        </div>
                    )}

                    <form onSubmit={handleSubmit} className="space-y-4">
                        <div>
                            <label
                                htmlFor="register-full-name"
                                className="mb-1.5 block text-sm font-medium text-gray-800"
                            >
                                Họ và tên
                            </label>
                            <input
                                id="register-full-name"
                                type="text"
                                value={fullName}
                                onChange={(e) => setFullName(e.target.value)}
                                placeholder="Nguyễn Văn An"
                                className="w-full rounded-xl border border-transparent bg-[#F1F6F2] px-4 py-3 text-sm text-gray-900 placeholder-gray-400 outline-none transition focus:border-[#1E703D] focus:bg-white"
                            />
                        </div>

                        <div>
                            <label
                                htmlFor="register-email"
                                className="mb-1.5 block text-sm font-medium text-gray-800"
                            >
                                Email Address
                            </label>
                            <input
                                id="register-email"
                                type="email"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                                placeholder="peter@example.com"
                                className="w-full rounded-xl border border-transparent bg-[#F1F6F2] px-4 py-3 text-sm text-gray-900 placeholder-gray-400 outline-none transition focus:border-[#1E703D] focus:bg-white"
                            />
                        </div>

                        <div>
                            <label
                                htmlFor="register-phone"
                                className="mb-1.5 block text-sm font-medium text-gray-800"
                            >
                                Số điện thoại <span className="text-xs text-gray-400">(tùy chọn)</span>
                            </label>
                            <input
                                id="register-phone"
                                type="tel"
                                value={phone}
                                onChange={(e) => setPhone(e.target.value)}
                                placeholder="0901234567"
                                className="w-full rounded-xl border border-transparent bg-[#F1F6F2] px-4 py-3 text-sm text-gray-900 placeholder-gray-400 outline-none transition focus:border-[#1E703D] focus:bg-white"
                            />
                        </div>

                        <div>
                            <label
                                htmlFor="register-password"
                                className="mb-1.5 block text-sm font-medium text-gray-800"
                            >
                                Password
                            </label>
                            <input
                                id="register-password"
                                type="password"
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                placeholder="Ít nhất 8 ký tự"
                                className="w-full rounded-xl border border-transparent bg-[#F1F6F2] px-4 py-3 text-sm text-gray-900 placeholder-gray-400 outline-none transition focus:border-[#1E703D] focus:bg-white"
                            />
                        </div>

                        <button
                            type="submit"
                            disabled={isLoading}
                            className="mt-2 w-full rounded-xl bg-[#1E703D] py-3.5 text-sm font-semibold text-white transition hover:bg-[#16562E] disabled:opacity-60"
                        >
                            {isLoading ? 'Creating account...' : 'Sign Up'}
                        </button>
                    </form>

                    <p className="mt-5 text-center text-xs text-gray-600">
                        Already have an account?{' '}
                        <Link
                            href="/login"
                            className="font-semibold text-[#1E703D] hover:underline"
                        >
                            Sign in
                        </Link>
                    </p>
                </div>
            </div>
        </div>
    );
}
