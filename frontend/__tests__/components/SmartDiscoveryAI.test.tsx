import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DishCard } from '@/components/DishCard';
import { SmartRecommendationsCarousel } from '@/components/recommendations/SmartRecommendationsCarousel';
import { SemanticSearchBar } from '@/components/search/SemanticSearchBar';
import { recommendationService } from '@/services/recommendation.service';
import type {
    PersonalizedRecommendationsResponse,
    SemanticSearchResponse,
} from '@/types/api';

vi.mock('@/services/recommendation.service', () => ({
    recommendationService: {
        getPersonalized: vi.fn(),
        searchSemantic: vi.fn(),
    },
}));

const MOCK_RECOMMENDATIONS: PersonalizedRecommendationsResponse = {
    is_fallback: false,
    recommendations: [
        {
            dish_id: 'rec-1',
            store_id: 'store-1',
            store_name: 'Phở Xanh Quận 1',
            store_address: '12 Lê Lợi',
            latitude: 10.7769,
            longitude: 106.7009,
            dish_name: 'Phở bò tái cuối ngày',
            category: 'NOODLES',
            original_price: 60000,
            current_price: 18000,
            discount_percent: 70,
            is_urgent_deal: true,
            remaining_quantity: 4,
            pickup_window: '19:30 - 21:00',
            distance_meters: 350,
            score: 0.94,
            ai_justification:
                'Phù hợp sở thích món nước, cách bạn chỉ 350m và đang giảm sâu -70% giờ chót.',
        },
        {
            dish_id: 'rec-2',
            store_id: 'store-2',
            store_name: 'Bếp Chay An Lạc',
            store_address: '45 Hai Bà Trưng',
            dish_name: 'Cơm chay thập cẩm',
            category: 'VEGETARIAN',
            original_price: 45000,
            current_price: 22500,
            discount_percent: 50,
            is_urgent_deal: false,
            distance_meters: 700,
            score: 0.85,
            ai_justification:
                'Không chứa đậu phộng theo hồ sơ an toàn của bạn và hợp ngân sách dưới 30k.',
        },
    ],
};

const MOCK_SEMANTIC_RESPONSE: SemanticSearchResponse = {
    query: 'Món nước nóng dưới 30k gần đây',
    is_fallback: false,
    total: 1,
    parsed_intent: {
        max_price: 30000,
        categories: ['NOODLES'],
        keywords: ['nước', 'nóng'],
    },
    results: [MOCK_RECOMMENDATIONS.recommendations[0]],
};

function createTestClient() {
    return new QueryClient({
        defaultOptions: {
            queries: { retry: false },
            mutations: { retry: false },
        },
    });
}

describe('EC5-05: SmartRecommendationsCarousel & SemanticSearchBar', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('hiển thị CTA đăng nhập cho khách vãng lai mà không gọi API gây lỗi 401', () => {
        const queryClient = createTestClient();
        render(
            <QueryClientProvider client={queryClient}>
                <SmartRecommendationsCarousel
                    lat={10.7769}
                    lng={106.7009}
                    radiusKm={5}
                    isConsumer={false}
                    onRescueClick={vi.fn()}
                />
            </QueryClientProvider>
        );

        expect(recommendationService.getPersonalized).not.toHaveBeenCalled();
        expect(screen.getByText(/Đăng nhập để nhận Top 3 gợi ý AI/i)).toBeInTheDocument();
    });

    it('tải Top 3 gợi ý cho CONSUMER, hiển thị huy hiệu -70%, lý do AI và gọi callback OrderModal khi bấm Cứu món', async () => {
        vi.mocked(recommendationService.getPersonalized).mockResolvedValueOnce(
            MOCK_RECOMMENDATIONS
        );
        const onRescueClick = vi.fn();
        const queryClient = createTestClient();

        render(
            <QueryClientProvider client={queryClient}>
                <SmartRecommendationsCarousel
                    lat={10.7769}
                    lng={106.7009}
                    radiusKm={5}
                    isConsumer={true}
                    onRescueClick={onRescueClick}
                />
            </QueryClientProvider>
        );

        expect(
            await screen.findByText('Phở bò tái cuối ngày')
        ).toBeInTheDocument();
        expect(recommendationService.getPersonalized).toHaveBeenCalledWith({
            lat: 10.7769,
            lng: 106.7009,
            radius_km: 5,
            limit: 3,
        });
        expect(screen.getByText(/Giảm sốc -70%/i)).toBeInTheDocument();
        expect(screen.getByText('350 m')).toBeInTheDocument();
        expect(
            screen.getByText(/Phù hợp sở thích món nước, cách bạn chỉ 350m/i)
        ).toBeInTheDocument();

        const rescueBtns = screen.getAllByRole('button', { name: /Cứu món ngay/i });
        fireEvent.click(rescueBtns[0]);
        expect(onRescueClick).toHaveBeenCalledWith(
            expect.objectContaining({
                id: 'rec-1',
                name: 'Phở bò tái cuối ngày',
                discountedPrice: 18000,
            })
        );
    });

    it('thực hiện tìm kiếm ngữ nghĩa khi bấm chip gợi ý, hiển thị parsed intent chips và cho phép xóa kết quả AI', async () => {
        vi.mocked(recommendationService.searchSemantic).mockResolvedValueOnce(
            MOCK_SEMANTIC_RESPONSE
        );
        const onResultsChange = vi.fn();
        const queryClient = createTestClient();

        render(
            <QueryClientProvider client={queryClient}>
                <SemanticSearchBar
                    lat={10.7769}
                    lng={106.7009}
                    radiusKm={5}
                    onResultsChange={onResultsChange}
                />
            </QueryClientProvider>
        );

        const promptChip = screen.getByRole('button', {
            name: /Món nước nóng dưới 30k gần đây/i,
        });
        fireEvent.click(promptChip);

        await waitFor(() => {
            expect(recommendationService.searchSemantic).toHaveBeenCalledWith({
                query: 'Món nước nóng dưới 30k gần đây',
                lat: 10.7769,
                lng: 106.7009,
                radius_km: 5,
            });
        });

        await waitFor(() => {
            expect(onResultsChange).toHaveBeenCalledWith({
                query: 'Món nước nóng dưới 30k gần đây',
                response: MOCK_SEMANTIC_RESPONSE,
            });
        });

        expect(screen.getByText(/Tối đa 30\.000/i)).toBeInTheDocument();
        expect(screen.getByText(/NOODLES/i)).toBeInTheDocument();

        const clearBtn = screen.getByRole('button', { name: /Xóa tìm kiếm AI/i });
        fireEvent.click(clearBtn);
        expect(onResultsChange).toHaveBeenLastCalledWith(null);
    });

    it('DishCard hiển thị nhãn khẩu vị và cảnh báo dị ứng minh bạch (EXPLICIT vs INFERRED)', () => {
        render(
            <DishCard
                dish={{
                    id: 'dish-10',
                    name: 'Bánh mì chả cá',
                    storeName: 'Tiệm Bánh Xanh',
                    storeAddress: '10 Pasteur',
                    distanceText: '500m',
                    originalPrice: 40000,
                    discountedPrice: 20000,
                    discountPercent: 50,
                    remainingQuantity: 4,
                    tagCaption: 'Nhận món: 18:00 - 20:00',
                    countdownSeconds: 1800,
                    imageUrl: 'https://example.com/banh-mi.jpg',
                    category: 'BAKERY',
                    lat: 10.77,
                    lng: 106.7,
                    dietaryNotes: ['Ít cay'],
                    allergens: [
                        {
                            allergen: 'Fish (Cá/Nước mắm)',
                            source: 'EXPLICIT',
                        },
                        {
                            allergen: 'Sesame (Mè/Vừng)',
                            source: 'INFERRED',
                        },
                    ],
                }}
                onRescueClick={vi.fn()}
            />
        );

        expect(screen.getByText('Ít cay')).toBeInTheDocument();
        expect(screen.getByText(/Dị ứng: Fish \(Cá\/Nước mắm\)/i)).toBeInTheDocument();
        expect(screen.getByText(/AI suy luận: Sesame \(Mè\/Vừng\)/i)).toBeInTheDocument();
    });
});
