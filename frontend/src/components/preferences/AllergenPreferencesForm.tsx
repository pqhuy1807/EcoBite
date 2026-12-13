'use client';

import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
    AlertTriangle,
    CheckCircle2,
    Save,
    ShieldCheck,
    Utensils,
} from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Toast } from '@/components/ui/Toast';
import {
    EU_ALLERGEN_CODES,
    EU_ALLERGENS,
    expandAllergenToCanonicalCodes,
} from '@/lib/allergens';
import { extractApiErrorMessage } from '@/lib/api-client';
import { preferenceService } from '@/services/preference.service';
import type {
    DietaryPreference,
    UserPreferenceUpdatePayload,
} from '@/types/api';

const CATEGORY_OPTIONS = [
    { id: 'RICE', label: 'Cơm & Cơm hộp' },
    { id: 'NOODLES', label: 'Mì, Bún & Phở' },
    { id: 'BAKERY', label: 'Bánh ngọt & Bánh mì' },
    { id: 'VEGETARIAN', label: 'Đồ chay' },
    { id: 'BEVERAGE', label: 'Đồ uống' },
    { id: 'OTHER', label: 'Khác' },
] as const;

const DIETARY_OPTIONS: ReadonlyArray<{
    value: DietaryPreference;
    label: string;
    description: string;
}> = [
    {
        value: 'NONE',
        label: 'Ăn bình thường (Không kiêng đặc biệt)',
        description: 'Hiển thị mọi món ăn phù hợp, chỉ loại trừ các chất gây dị ứng đã chọn.',
    },
    {
        value: 'VEGETARIAN',
        label: 'Ăn chay (Có trứng/sữa)',
        description: 'Ưu tiên món chay lacto-ovo và loại bỏ món mặn thịt cá.',
    },
    {
        value: 'VEGAN',
        label: 'Thuần chay (Vegan)',
        description: 'Chỉ đề xuất món 100% thực vật, không có thịt, trứng, sữa hay mật ong.',
    },
];

export function AllergenPreferencesForm() {
    const queryClient = useQueryClient();

    const { data, isLoading, isError, error } = useQuery({
        queryKey: ['user-preferences'],
        queryFn: () => preferenceService.getMyPreferences(),
    });

    const [dietaryPreference, setDietaryPreference] =
        useState<DietaryPreference>('NONE');
    const [preferredCategories, setPreferredCategories] = useState<string[]>([]);
    const [excludedAllergens, setExcludedAllergens] = useState<string[]>([]);
    const [maxBudgetInput, setMaxBudgetInput] = useState<string>('');
    const [validationError, setValidationError] = useState<string | null>(null);
    const [toast, setToast] = useState<{
        message: string;
        type: 'success' | 'error';
    } | null>(null);

    useEffect(() => {
        if (!data) return;
        setDietaryPreference(data.dietary_preference ?? 'NONE');
        setPreferredCategories(data.preferred_categories ?? []);
        setExcludedAllergens(
            Array.from(
                new Set(
                    (data.excluded_allergens ?? [])
                        .flatMap(expandAllergenToCanonicalCodes)
                        .filter((code) => EU_ALLERGEN_CODES.includes(code))
                )
            )
        );
        setMaxBudgetInput(
            data.max_budget !== null && data.max_budget !== undefined
                ? String(data.max_budget)
                : ''
        );
    }, [data]);

    const saveMutation = useMutation({
        mutationFn: (payload: UserPreferenceUpdatePayload) =>
            preferenceService.updateMyPreferences(payload),
        onSuccess: async (updated) => {
            queryClient.setQueryData(['user-preferences'], updated);
            await Promise.all([
                queryClient.invalidateQueries({ queryKey: ['recommendations'] }),
                queryClient.invalidateQueries({ queryKey: ['semantic-search'] }),
            ]);
            setToast({
                message: 'Đã lưu hồ sơ khẩu vị & dị ứng an toàn. Gợi ý AI đã được làm mới!',
                type: 'success',
            });
        },
        onError: (err: unknown) => {
            setToast({
                message: extractApiErrorMessage(
                    err,
                    'Không thể cập nhật hồ sơ khẩu vị. Vui lòng thử lại.'
                ),
                type: 'error',
            });
        },
    });

    const toggleAllergen = (key: string) => {
        setValidationError(null);
        setExcludedAllergens((prev) =>
            prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key]
        );
    };

    const toggleCategory = (categoryId: string) => {
        setValidationError(null);
        setPreferredCategories((prev) =>
            prev.includes(categoryId)
                ? prev.filter((item) => item !== categoryId)
                : [...prev, categoryId]
        );
    };

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        setValidationError(null);

        let parsedBudget: number | null = null;
        if (maxBudgetInput.trim() !== '') {
            parsedBudget = Number(maxBudgetInput.trim());
            if (Number.isNaN(parsedBudget) || parsedBudget < 0) {
                setValidationError('Ngân sách tối đa không được nhỏ hơn 0 VNĐ.');
                return;
            }
        }

        saveMutation.mutate({
            dietary_preference: dietaryPreference,
            excluded_allergens: excludedAllergens,
            preferred_categories: preferredCategories,
            max_budget: parsedBudget,
        });
    };

    if (isLoading) {
        return (
            <div className="space-y-4">
                <div className="h-28 animate-pulse rounded-xl bg-gray-100" />
                <div className="h-72 animate-pulse rounded-xl bg-gray-100" />
            </div>
        );
    }

    if (isError) {
        return (
            <Card className="border-red-200 bg-red-50 p-6 text-sm text-red-800">
                {extractApiErrorMessage(
                    error,
                    'Không thể tải hồ sơ khẩu vị & dị ứng của bạn.'
                )}
            </Card>
        );
    }

    return (
        <form onSubmit={handleSubmit} className="space-y-6">
            {/* Banner giải thích cơ chế Lọc Cứng SQL */}
            <Card className="border-emerald-200 bg-emerald-50/70 p-5">
                <div className="flex items-start gap-3">
                    <ShieldCheck className="mt-0.5 h-6 w-6 shrink-0 text-emerald-700" />
                    <div>
                        <h1 className="text-xl font-bold text-gray-900">
                            Hồ sơ Khẩu vị &amp; Cảnh báo Dị ứng An toàn
                        </h1>
                        <p className="mt-1 text-xs leading-relaxed text-emerald-900">
                            Cơ chế bảo vệ tuyệt đối (Hard SQL Filter): mọi tác nhân dị ứng bạn chọn bên dưới đều được loại bỏ cứng ở tầng cơ sở dữ liệu trước khi AI xếp hạng hoặc tìm kiếm — đảm bảo{' '}
                            <strong>0.0% món ăn chứa tác nhân dị ứng</strong> xuất hiện trong đề xuất của bạn.
                        </p>
                    </div>
                </div>
            </Card>

            {/* Mục 1: 14 tác nhân dị ứng chuẩn EU FIC */}
            <Card className="p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <div>
                        <h2 className="text-base font-bold text-gray-900">
                            1. Tác nhân gây dị ứng cần loại trừ (14 nhóm chuẩn EU FIC)
                        </h2>
                        <p className="text-xs text-gray-500">
                            Đã chọn: {excludedAllergens.length}/14 nhóm tác nhân dị ứng
                        </p>
                    </div>
                    {excludedAllergens.length > 0 && (
                        <button
                            type="button"
                            onClick={() => setExcludedAllergens([])}
                            className="text-xs font-medium text-gray-500 hover:text-red-600"
                        >
                            Bỏ chọn tất cả
                        </button>
                    )}
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                    {EU_ALLERGENS.map((item) => {
                        const checked = excludedAllergens.includes(item.code);
                        const inputId = `allergen-${item.enLabel
                            .toLowerCase()
                            .replace(/[^a-z0-9]+/g, '-')}`;

                        return (
                            <label
                                key={item.code}
                                htmlFor={inputId}
                                className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3.5 transition ${
                                    checked
                                        ? 'border-red-300 bg-red-50/70'
                                        : 'border-gray-200 bg-white hover:border-gray-300'
                                }`}
                            >
                                <input
                                    id={inputId}
                                    type="checkbox"
                                    checked={checked}
                                    onChange={() => toggleAllergen(item.code)}
                                    className="mt-0.5 h-4 w-4 rounded border-gray-300 text-red-600 focus:ring-red-500"
                                />
                                <div className="min-w-0 flex-1">
                                    <p className="text-sm font-semibold text-gray-900">
                                        {item.viLabel}{' '}
                                        <span className="text-xs font-normal text-gray-500">
                                            ({item.enLabel})
                                        </span>
                                    </p>
                                    <p className="mt-0.5 text-[11px] text-gray-500">
                                        {item.examples}
                                    </p>
                                </div>
                            </label>
                        );
                    })}
                </div>
            </Card>

            {/* Mục 2: Chế độ ăn uống & Danh mục yêu thích */}
            <div className="grid gap-6 md:grid-cols-2">
                <Card className="p-5">
                    <h2 className="mb-3 flex items-center gap-2 text-base font-bold text-gray-900">
                        <Utensils className="h-4 w-4 text-emerald-600" />
                        2. Chế độ ăn uống
                    </h2>
                    <div className="space-y-2.5">
                        {DIETARY_OPTIONS.map((option) => {
                            const selected = dietaryPreference === option.value;
                            const radioId = `diet-${option.value}`;
                            return (
                                <label
                                    key={option.value}
                                    htmlFor={radioId}
                                    className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 transition ${
                                        selected
                                            ? 'border-emerald-500 bg-emerald-50/60'
                                            : 'border-gray-200 hover:border-gray-300'
                                    }`}
                                >
                                    <input
                                        id={radioId}
                                        type="radio"
                                        name="dietary_preference"
                                        value={option.value}
                                        checked={selected}
                                        onChange={() => setDietaryPreference(option.value)}
                                        className="mt-0.5 h-4 w-4 border-gray-300 text-emerald-600 focus:ring-emerald-500"
                                    />
                                    <div>
                                        <p className="text-sm font-semibold text-gray-900">
                                            {option.label}
                                        </p>
                                        <p className="text-xs text-gray-500">
                                            {option.description}
                                        </p>
                                    </div>
                                </label>
                            );
                        })}
                    </div>
                </Card>

                <Card className="flex flex-col justify-between p-5">
                    <div>
                        <h2 className="mb-3 text-base font-bold text-gray-900">
                            3. Nhóm món yêu thích &amp; Ngân sách tối đa
                        </h2>
                        <p className="mb-2.5 text-xs text-gray-500">
                            Chọn một hoặc nhiều danh mục để AI ưu tiên xếp hạng cao hơn:
                        </p>
                        <div className="flex flex-wrap gap-2">
                            {CATEGORY_OPTIONS.map((cat) => {
                                const active = preferredCategories.includes(cat.id);
                                return (
                                    <button
                                        key={cat.id}
                                        type="button"
                                        onClick={() => toggleCategory(cat.id)}
                                        aria-pressed={active}
                                        className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
                                            active
                                                ? 'border-emerald-600 bg-emerald-600 text-white shadow-sm'
                                                : 'border-gray-200 bg-white text-gray-700 hover:bg-gray-50'
                                        }`}
                                    >
                                        {cat.label}
                                    </button>
                                );
                            })}
                        </div>
                    </div>

                    <div className="mt-6">
                        <label
                            htmlFor="max-budget-input"
                            className="mb-1.5 block text-xs font-semibold text-gray-700"
                        >
                            Ngân sách tối đa mỗi suất giải cứu (VNĐ)
                        </label>
                        <input
                            id="max-budget-input"
                            type="number"
                            step={5000}
                            value={maxBudgetInput}
                            onChange={(e) => {
                                setValidationError(null);
                                setMaxBudgetInput(e.target.value);
                            }}
                            placeholder="Để trống nếu không giới hạn giá"
                            className="w-full rounded-xl border border-gray-300 px-3.5 py-2.5 text-sm focus:border-emerald-500 focus:outline-none"
                        />
                    </div>
                </Card>
            </div>

            {validationError && (
                <div
                    role="alert"
                    className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-semibold text-red-800"
                >
                    <AlertTriangle className="h-4 w-4 shrink-0 text-red-600" />
                    <span>{validationError}</span>
                </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="flex items-center gap-1.5 text-xs text-gray-500">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    Mọi thay đổi được áp dụng ngay lập tức cho Top 3 Gợi ý AI và Tìm kiếm ngữ nghĩa.
                </p>
                <Button type="submit" isLoading={saveMutation.isPending}>
                    <Save className="mr-2 h-4 w-4" />
                    Lưu hồ sơ khẩu vị
                </Button>
            </div>

            {toast && (
                <Toast
                    message={toast.message}
                    type={toast.type}
                    onClose={() => setToast(null)}
                />
            )}
        </form>
    );
}
