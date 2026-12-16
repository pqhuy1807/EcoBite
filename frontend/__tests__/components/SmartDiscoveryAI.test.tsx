import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import ConsumerPreferencesPage from '@/app/profile/preferences/page';
import { CountdownTimer } from '@/components/CountdownTimer';
import { DishCard } from '@/components/DishCard';
import { SmartRecommendationsCarousel } from '@/components/recommendations/SmartRecommendationsCarousel';
import { SemanticSearchBar } from '@/components/search/SemanticSearchBar';
import { Input } from '@/components/ui/Input';
import { preferenceService } from '@/services/preference.service';
import { recommendationService } from '@/services/recommendation.service';
import type {
    PersonalizedRecommendationsResponse,
    SemanticSearchResponse,
} from '@/types/api';

vi.mock('next/navigation', () => ({
    useRouter: () => ({
        push: vi.fn(),
        replace: vi.fn(),
    }),
}));

vi.mock('@/services/preference.service', () => ({
    preferenceService: {
        getMyPreferences: vi.fn(),
        updateMyPreferences: vi.fn(),
    },
}));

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
            pickup_window: '00:00 - 23:59',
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

    afterEach(() => {
        vi.useRealTimers();
        localStorage.clear();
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

    it('SemanticSearchBar xử lý form submit trực tiếp, query rỗng, badge fallback/intent và lỗi 401 hoặc 500', async () => {
        const fullIntentResponse: SemanticSearchResponse = {
            query: 'bánh chay không đậu phộng',
            is_fallback: true,
            total: 1,
            parsed_intent: {
                max_price: 25000,
                categories: ['VEGETARIAN'],
                dietary_preference: 'VEGAN',
                excluded_allergens: ['PEANUTS'],
                keywords: ['bánh', 'chay'],
            },
            results: [MOCK_RECOMMENDATIONS.recommendations[1]],
        };
        vi.mocked(recommendationService.searchSemantic)
            .mockResolvedValueOnce(fullIntentResponse)
            .mockRejectedValueOnce({ response: { status: 401 } })
            .mockRejectedValueOnce(new Error('Network down'));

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

        const searchInput = screen.getByLabelText(
            /Tìm kiếm món ăn theo ngữ nghĩa tiếng Việt/i
        );
        fireEvent.change(searchInput, {
            target: { value: 'bánh chay không đậu phộng' },
        });
        fireEvent.click(screen.getByRole('button', { name: /Tìm bằng AI/i }));

        expect(
            await screen.findByText(/Đang dùng lọc từ khóa dự phòng/i)
        ).toBeInTheDocument();
        expect(screen.getByText(/VEGAN/i)).toBeInTheDocument();
        expect(screen.getByText(/Tránh: PEANUTS/i)).toBeInTheDocument();
        expect(screen.getByText('bánh')).toBeInTheDocument();

        // Blank submit clears active results
        fireEvent.change(searchInput, { target: { value: '   ' } });
        fireEvent.click(screen.getByRole('button', { name: /Tìm bằng AI/i }));
        expect(onResultsChange).toHaveBeenLastCalledWith(null);

        // 401 error displays login link CTA
        fireEvent.change(searchInput, { target: { value: 'cơm gà' } });
        fireEvent.click(screen.getByRole('button', { name: /Tìm bằng AI/i }));
        const alert401 = await screen.findByRole('alert');
        expect(alert401).toHaveTextContent(/đăng nhập/i);
        expect(screen.getByRole('link', { name: /Đăng nhập ngay/i })).toHaveAttribute(
            'href',
            '/login'
        );

        // Generic error alert
        fireEvent.change(searchInput, { target: { value: 'phở bò' } });
        fireEvent.click(screen.getByRole('button', { name: /Tìm bằng AI/i }));
        expect(await screen.findByRole('alert')).toHaveTextContent(/Network down/i);
    });

    it('SmartRecommendationsCarousel hiển thị fallback badge, khóa đặt trước giờ (Method A) và ẩn khi rỗng/lỗi', async () => {
        vi.mocked(recommendationService.getPersonalized).mockResolvedValueOnce({
            is_fallback: true,
            recommendations: [
                {
                    ...MOCK_RECOMMENDATIONS.recommendations[0],
                    is_urgent_deal: false,
                    discount_percent: 50,
                    pickup_window: '23:58 - 23:59',
                },
            ],
        });
        const onRescueClick = vi.fn();
        const queryClient = createTestClient();

        const { unmount } = render(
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
            await screen.findByText(/Xếp hạng dự phòng ổn định/i)
        ).toBeInTheDocument();
        expect(
            screen.getByRole('button', { name: /Mở đón từ 23:58/i })
        ).toBeDisabled();

        unmount();

        // Empty list renders null cleanly
        vi.mocked(recommendationService.getPersonalized).mockResolvedValueOnce({
            is_fallback: false,
            recommendations: [],
        });
        const emptyClient = createTestClient();
        const { container } = render(
            <QueryClientProvider client={emptyClient}>
                <SmartRecommendationsCarousel
                    lat={10.7769}
                    lng={106.7009}
                    radiusKm={5}
                    isConsumer={true}
                    onRescueClick={onRescueClick}
                />
            </QueryClientProvider>
        );
        await waitFor(() => {
            expect(recommendationService.getPersonalized).toHaveBeenCalledTimes(2);
        });
        await waitFor(() => {
            expect(container.firstChild).toBeNull();
        });
    });

    it('DishCard khóa nút trước giờ đón, CountdownTimer đếm ngược, Input hiển thị nhãn/lỗi và trang Preferences render AuthGuard', async () => {
        vi.useFakeTimers();
        const onSelectDish = vi.fn();
        const onRescue = vi.fn();

        render(
            <div>
                <DishCard
                    dish={{
                        id: 'dish-lock',
                        name: 'Bún riêu',
                        storeName: 'Bếp Cô Ba',
                        storeAddress: '15 Lý Tự Trọng',
                        distanceText: '200m',
                        originalPrice: 50000,
                        discountedPrice: 25000,
                        discountPercent: 50,
                        remainingQuantity: 2,
                        tagCaption: 'Nhận 18:00 - 20:00',
                        countdownSeconds: 600,
                        imageUrl: 'https://example.com/bun.jpg',
                        category: 'NOODLES',
                        lat: 10.77,
                        lng: 106.7,
                        pickupStartTime: '18:00',
                        isBeforePickupStart: true,
                        aiJustification: 'Phù hợp khẩu vị món nước',
                    }}
                    isSelected={true}
                    onSelectDish={onSelectDish}
                    onRescueClick={onRescue}
                />
                <CountdownTimer
                    targetTime={new Date(Date.now() + 3665_000).toISOString()}
                />
                <Input id="email-inp" label="Email" error="Email không hợp lệ" />
                <Input id="phone-inp" label="SĐT" helperText="10 chữ số" />
            </div>
        );

        fireEvent.click(screen.getByText('Bún riêu'));
        expect(onSelectDish).toHaveBeenCalled();

        const lockedBtn = screen.getByRole('button', { name: /Mở đón từ 18:00/i });
        expect(lockedBtn).toBeDisabled();
        expect(onRescue).not.toHaveBeenCalled();
        expect(screen.getByText(/Phù hợp khẩu vị món nước/i)).toBeInTheDocument();
        expect(screen.getByText('Email không hợp lệ')).toBeInTheDocument();
        expect(screen.getByText('10 chữ số')).toBeInTheDocument();

        expect(screen.getByText(/Còn 01:01:05 để đón món/i)).toBeInTheDocument();
        act(() => {
            vi.advanceTimersByTime(1000);
        });
        expect(screen.getByText(/Còn 01:01:04 để đón món/i)).toBeInTheDocument();
        vi.useRealTimers();

        // Test profile/preferences page wrapper with AuthGuard
        localStorage.setItem('access_token', 'tok-1');
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'c1', email: 'c@ecobite.vn', role: 'CONSUMER' })
        );
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce({
            id: 'p1',
            user_id: 'c1',
            preferred_categories: [],
            dietary_preference: 'NONE',
            excluded_allergens: [],
            max_budget: null,
            updated_at: '2026-12-01T00:00:00Z',
        });

        render(
            <QueryClientProvider client={createTestClient()}>
                <ConsumerPreferencesPage />
            </QueryClientProvider>
        );
        expect(
            await screen.findByText(/Hồ sơ Khẩu vị & Cảnh báo Dị ứng An toàn/i)
        ).toBeInTheDocument();
    });
});
