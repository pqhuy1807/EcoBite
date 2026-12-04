import type { Metadata } from 'next';
import React from 'react';
import { AuthGuard } from '@/components/auth/AuthGuard';
import { AllergenPreferencesForm } from '@/components/preferences/AllergenPreferencesForm';

export const metadata: Metadata = {
    title: 'Khẩu vị & Dị ứng An toàn | EcoBite',
    description:
        'Thiết lập danh mục 14 chất gây dị ứng chuẩn EU FIC, chế độ ăn chay/thuần chay và ngân sách tối đa cho gợi ý AI cá nhân hóa.',
};

const CONSUMER_ROLES = ['CONSUMER'];

export default function ConsumerPreferencesPage() {
    return (
        <AuthGuard allowedRoles={CONSUMER_ROLES}>
            <div className="mx-auto max-w-4xl py-2">
                <AllergenPreferencesForm />
            </div>
        </AuthGuard>
    );
}
