'use client';

import React from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { Flame, MapPin, ShieldCheck, Sparkles, Utensils } from 'lucide-react';
import type { RescueDishItem } from '@/components/DishCard';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { formatDistance, formatVND, parsePickupWindowState } from '@/lib/utils';
import { recommendationService } from '@/services/recommendation.service';
import type { PersonalizedRecommendationItem } from '@/types/api';

const DEFAULT_FALLBACK_IMAGE =
    'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=600&q=80';

interface SmartRecommendationsCarouselProps {
    lat: number;
    lng: number;
    radiusKm?: number;
    isConsumer: boolean;
    availableDishes?: RescueDishItem[];
    onRescueClick: (dish: RescueDishItem) => void;
}

export function mapRecommendationToRescueDish(
    item: PersonalizedRecommendationItem,
    fallbackCoords: { lat: number; lng: number },
    existingDish?: RescueDishItem
): RescueDishItem {
    if (existingDish) {
        return {
            ...existingDish,
            aiJustification: item.ai_justification ?? existingDish.aiJustification,
            isUrgentDeal: item.is_urgent_deal,
        };
    }

    const discountPercent = item.discount_percent ?? 0;
    const isUrgent = item.is_urgent_deal || discountPercent >= 70;
    const pickupText = item.pickup_window || 'Trong khung giờ hôm nay';
    const windowState = parsePickupWindowState(item.pickup_window);

    return {
        id: item.dish_id || item.id || '',
        name: item.dish_name || item.name || '',
        storeName: item.store_name,
        storeAddress: item.store_address || 'Khu vực gần bạn',
        distanceText: formatDistance(item.distance_meters),
        originalPrice: item.original_price,
        discountedPrice: item.current_price,
        discountPercent,
        remainingQuantity: item.remaining_quantity ?? 1,
        tagCaption: isUrgent
            ? `Giảm giờ chót • Nhận ${pickupText}`
            : `Nhận món: ${pickupText}`,
        countdownSeconds: windowState.countdownSeconds,
        imageUrl: item.image_url || DEFAULT_FALLBACK_IMAGE,
        category: (item.category as RescueDishItem['category']) || 'RICE',
        lat: item.latitude ?? fallbackCoords.lat,
        lng: item.longitude ?? fallbackCoords.lng,
        allergens: item.allergens,
        dietaryNotes: item.dietary_notes,
        aiJustification: item.ai_justification,
        isUrgentDeal: isUrgent,
        pickupStartTime: windowState.pickupStartTime,
        pickupEndTime: windowState.pickupEndTime,
        isBeforePickupStart: windowState.isBeforePickupStart,
    };
}

export function SmartRecommendationsCarousel({
    lat,
    lng,
    radiusKm = 5,
    isConsumer,
    availableDishes = [],
    onRescueClick,
}: SmartRecommendationsCarouselProps) {
    const { data, isLoading, isError } = useQuery({
        queryKey: ['recommendations', { lat, lng, radiusKm, limit: 3 }],
        queryFn: () =>
            recommendationService.getPersonalized({
                lat,
                lng,
                radius_km: radiusKm,
                limit: 3,
            }),
        enabled: isConsumer,
    });

    if (!isConsumer) {
        return (
            <Card className="border-emerald-200 bg-gradient-to-r from-emerald-50 via-white to-teal-50 p-5">
                <div className="flex flex-wrap items-center justify-between gap-4">
                    <div className="space-y-1">
                        <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                            <Sparkles className="h-3.5 w-3.5" />
                            AI Gợi ý Cá nhân hóa &amp; Lọc Dị ứng 0% Rò rỉ
                        </div>
                        <h2 className="text-base font-bold text-gray-900">
                            Đăng nhập để nhận Top 3 gợi ý AI chuẩn khẩu vị gần bạn
                        </h2>
                        <p className="text-xs text-gray-600">
                            Thiết lập 14 chất gây dị ứng chuẩn EU FIC để tự động lọc sạch món không an toàn trước khi AI gợi ý.
                        </p>
                    </div>
                    <div className="flex items-center gap-2.5">
                        <Link href="/login">
                            <Button size="sm">Đăng nhập ngay</Button>
                        </Link>
                        <Link href="/profile/preferences">
                            <Button size="sm" variant="outline">
                                Hồ sơ dị ứng
                            </Button>
                        </Link>
                    </div>
                </div>
            </Card>
        );
    }

    if (isLoading) {
        return (
            <section aria-label="Đang tải gợi ý AI" className="space-y-3">
                <div className="h-6 w-64 animate-pulse rounded bg-gray-200" />
                <div className="grid gap-4 md:grid-cols-3">
                    {[1, 2, 3].map((item) => (
                        <div
                            key={item}
                            className="h-52 animate-pulse rounded-2xl border border-gray-200 bg-gray-100"
                        />
                    ))}
                </div>
            </section>
        );
    }

    if (isError || !data || data.recommendations.length === 0) {
        return null;
    }

    return (
        <section aria-label="Top 3 Gợi ý thông minh cho bạn" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                    <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-600 text-white">
                        <Sparkles className="h-4 w-4" />
                    </span>
                    <div>
                        <h2 className="text-base font-extrabold text-gray-900">
                            Top 3 Gợi ý thông minh cho bạn
                        </h2>
                        <p className="text-[11px] text-gray-500">
                            Đã kiểm duyệt theo hồ sơ dị ứng &amp; vị trí hiện tại của bạn
                        </p>
                    </div>
                </div>

                <div className="flex items-center gap-2">
                    {data.is_fallback && (
                        <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-800">
                            Xếp hạng dự phòng ổn định
                        </span>
                    )}
                    <Link
                        href="/profile/preferences"
                        className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                    >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Chỉnh khẩu vị &amp; dị ứng
                    </Link>
                </div>
            </div>

            <div className="grid gap-4 md:grid-cols-3">
                {data.recommendations.slice(0, 3).map((rec) => {
                    const matchedExisting = availableDishes.find(
                        (d) => d.id === rec.dish_id || d.id === rec.id
                    );
                    const rescueDish = mapRecommendationToRescueDish(
                        rec,
                        { lat, lng },
                        matchedExisting
                    );
                    const isUrgent = rec.is_urgent_deal || rec.discount_percent >= 70;

                    return (
                        <Card
                            key={rec.dish_id}
                            className="flex flex-col justify-between rounded-2xl border-emerald-200/80 bg-white p-4 shadow-sm transition hover:border-emerald-400 hover:shadow-md"
                        >
                            <div>
                                <div className="mb-2.5 flex items-center justify-between gap-2">
                                    {isUrgent ? (
                                        <span className="inline-flex items-center gap-1 rounded-full bg-orange-500 px-2.5 py-0.5 text-[11px] font-bold text-white">
                                            <Flame className="h-3 w-3" />
                                            Giảm sốc -{rec.discount_percent}%
                                        </span>
                                    ) : (
                                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                                            <Utensils className="h-3 w-3" />
                                            -{rec.discount_percent}%
                                        </span>
                                    )}

                                    <span className="inline-flex items-center gap-1 text-xs font-medium text-gray-500">
                                        <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                                        {formatDistance(rec.distance_meters)}
                                    </span>
                                </div>

                                <h3 className="line-clamp-1 text-base font-bold text-gray-900">
                                    {rec.dish_name}
                                </h3>
                                <p className="mt-0.5 truncate text-xs text-gray-500">
                                    {rec.store_name}
                                    {rec.remaining_quantity !== undefined &&
                                        ` • Còn ${rec.remaining_quantity} suất`}
                                </p>

                                <div className="mt-2.5 rounded-xl border border-emerald-100 bg-emerald-50/70 p-2.5 text-xs leading-relaxed text-emerald-900">
                                    “
                                    {rec.ai_justification ||
                                        'Gợi ý tối ưu khoảng cách, mức giảm và khẩu vị an toàn.'}
                                    ”
                                </div>
                            </div>

                            <div className="mt-4 flex items-center justify-between gap-2 border-t border-gray-100 pt-3">
                                <div className="flex items-baseline gap-1.5">
                                    <span className="text-base font-extrabold text-emerald-700">
                                        {formatVND(rec.current_price)}
                                    </span>
                                    <span className="text-[11px] text-gray-400 line-through">
                                        {formatVND(rec.original_price)}
                                    </span>
                                </div>

                                <Button
                                    type="button"
                                    size="sm"
                                    disabled={Boolean(rescueDish.isBeforePickupStart)}
                                    onClick={() => onRescueClick(rescueDish)}
                                >
                                    {rescueDish.isBeforePickupStart && rescueDish.pickupStartTime
                                        ? `Mở đón từ ${rescueDish.pickupStartTime}`
                                        : 'Cứu món ngay'}
                                </Button>
                            </div>
                        </Card>
                    );
                })}
            </div>
        </section>
    );
}
