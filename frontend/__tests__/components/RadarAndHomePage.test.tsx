import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import HomeRadarPage from '@/app/page';
import RadarMap from '@/components/radar/RadarMap';
import type { RescueDishItem } from '@/components/DishCard';
import { discoveryService } from '@/services/discovery.service';
import { orderService } from '@/services/order.service';
import { recommendationService } from '@/services/recommendation.service';

const leafletMarkerHandlers: Array<() => void> = [];
const mockMapInstance = {
    setView: vi.fn(),
    zoomIn: vi.fn(),
    zoomOut: vi.fn(),
    remove: vi.fn(),
};
const mockLayerGroup = {
    addTo: vi.fn(() => mockLayerGroup),
    clearLayers: vi.fn(),
};

vi.mock('leaflet', () => {
    const markerMock = () => {
        const instance = {
            addTo: vi.fn(() => instance),
            on: vi.fn((event: string, cb: () => void) => {
                if (event === 'click') leafletMarkerHandlers.push(cb);
                return instance;
            }),
        };
        return instance;
    };
    const circleMock = () => ({
        addTo: vi.fn(),
    });
    return {
        default: {
            map: vi.fn(() => mockMapInstance),
            tileLayer: vi.fn(() => ({ addTo: vi.fn() })),
            layerGroup: vi.fn(() => mockLayerGroup),
            circle: vi.fn(circleMock),
            divIcon: vi.fn((opts: unknown) => opts),
            marker: vi.fn(markerMock),
        },
    };
});

vi.mock('next/navigation', () => ({
    useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

vi.mock('@/services/discovery.service', () => ({
    discoveryService: {
        getNearbyStores: vi.fn(),
    },
}));

vi.mock('@/services/recommendation.service', () => ({
    recommendationService: {
        getPersonalized: vi.fn(),
        searchSemantic: vi.fn(),
    },
}));

vi.mock('@/services/order.service', () => ({
    orderService: {
        createRescueOrder: vi.fn(),
    },
}));

function makeClient() {
    return new QueryClient({
        defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
}

const SAMPLE_DISHES: RescueDishItem[] = [
    {
        id: 'dish-r1',
        name: 'Cơm gà xối mỡ',
        storeName: 'Cơm Gà Quận 1',
        storeAddress: '15 Lê Lợi',
        distanceText: '300m',
        originalPrice: 60000,
        discountedPrice: 30000,
        discountPercent: 50,
        remainingQuantity: 5,
        tagCaption: 'Nhận món: 18:00 - 20:00',
        countdownSeconds: 3600,
        imageUrl: 'https://example.com/com-ga.jpg',
        category: 'RICE',
        lat: 10.777,
        lng: 106.701,
        pickupStartTime: '18:00',
        pickupEndTime: '20:00',
        isBeforePickupStart: false,
    },
];

describe('RadarMap & HomeRadarPage', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        leafletMarkerHandlers.length = 0;
        localStorage.clear();
        Object.defineProperty(navigator, 'geolocation', {
            configurable: true,
            value: {
                getCurrentPosition: vi.fn((success: PositionCallback) => {
                    success({
                        coords: { latitude: 10.7769, longitude: 106.7009 },
                    } as GeolocationPosition);
                }),
            },
        });
    });

    it('RadarMap dựng bản đồ Leaflet, nút zoom/GPS, chọn ghim và gọi onRescueClick trên thẻ nổi', () => {
        const onSelectDish = vi.fn();
        const onRescueClick = vi.fn();
        const onRecenter = vi.fn();

        const { unmount } = render(
            <RadarMap
                center={{ lat: 10.7769, lng: 106.7009 }}
                radiusKm={3}
                dishes={SAMPLE_DISHES}
                selectedDish={SAMPLE_DISHES[0]}
                onSelectDish={onSelectDish}
                onRescueClick={onRescueClick}
                onRecenter={onRecenter}
            />
        );

        expect(screen.getByText('Radar đang quét')).toBeInTheDocument();
        expect(screen.getByText(/1 điểm giải cứu gần bạn \(3 km\)/i)).toBeInTheDocument();
        expect(screen.getByText('Cơm Gà Quận 1')).toBeInTheDocument();

        // Marker click callback triggers onSelectDish
        expect(leafletMarkerHandlers.length).toBeGreaterThanOrEqual(1);
        leafletMarkerHandlers[0]();
        expect(onSelectDish).toHaveBeenCalledWith(SAMPLE_DISHES[0]);

        // Zoom in / zoom out / recenter / floating card rescue button
        fireEvent.click(screen.getByRole('button', { name: '+' }));
        expect(mockMapInstance.zoomIn).toHaveBeenCalledTimes(1);

        fireEvent.click(screen.getByRole('button', { name: '−' }));
        expect(mockMapInstance.zoomOut).toHaveBeenCalledTimes(1);

        fireEvent.click(screen.getByTitle('Định vị lại GPS'));
        expect(onRecenter).toHaveBeenCalledTimes(1);

        fireEvent.click(
            screen.getByRole('button', { name: /Cứu món Cơm gà xối mỡ/i })
        );
        expect(onRescueClick).toHaveBeenCalledWith(SAMPLE_DISHES[0]);

        unmount();
        expect(mockMapInstance.remove).toHaveBeenCalled();
    });

    it('HomeRadarPage tải danh sách từ getNearbyStores, lọc danh mục/bán kính, tìm kiếm AI và đặt đơn thành công', async () => {
        localStorage.setItem(
            'user',
            JSON.stringify({ id: 'c1', email: 'c@ecobite.vn', role: 'CONSUMER' })
        );

        vi.mocked(recommendationService.getPersonalized).mockResolvedValue({
            is_fallback: false,
            recommendations: [],
        });

        vi.mocked(discoveryService.getNearbyStores).mockResolvedValue({
            total: 1,
            radius_km: 5,
            user_location: { lat: 10.7769, lng: 106.7009 },
            results: [
                {
                    id: 'store-1',
                    name: 'Quán Cơm Xanh',
                    address: '12 Nguyễn Huệ',
                    latitude: 10.7769,
                    longitude: 106.7009,
                    distance_meters: 250,
                    rating_avg: 4.8,
                    total_co2_saved_kg: 12,
                    dishes: [
                        {
                            id: 'live-dish-1',
                            name: 'Cơm tấm bì chả',
                            category: 'RICE',
                            image_url: null,
                            original_price: 50000,
                            current_price: 25000,
                            rule_discount_price: 15000,
                            is_rule_discount_active: false,
                            pickup_window: '00:00 - 23:59',
                            remaining_quantity: 4,
                            allergens: ['EGGS'],
                            dietary_notes: ['Ít dầu mỡ'],
                        },
                    ],
                },
            ],
        });

        vi.mocked(recommendationService.searchSemantic).mockResolvedValue({
            query: 'Đồ chay không đậu phộng',
            total: 1,
            is_fallback: false,
            parsed_intent: { excluded_allergens: ['PEANUTS'] },
            results: [
                {
                    dish_id: 'live-dish-1',
                    store_id: 'store-1',
                    store_name: 'Quán Cơm Xanh',
                    dish_name: 'Cơm tấm bì chả',
                    category: 'RICE',
                    original_price: 50000,
                    current_price: 25000,
                    discount_percent: 50,
                    is_urgent_deal: false,
                    distance_meters: 250,
                    score: 0.9,
                    ai_justification: 'Phù hợp yêu cầu gần bạn',
                },
            ],
        });

        vi.mocked(orderService.createRescueOrder).mockResolvedValueOnce({
            id: 'ord-100',
            order_code: 'EB-100',
            consumer_id: 'c1',
            store_id: 'store-1',
            dish_id: 'live-dish-1',
            quantity: 1,
            unit_price: 25000,
            total_amount: 25000,
            payment_method: 'COD',
            payment_status: 'PENDING',
            status: 'CONFIRMED',
            co2_saved_kg: 2.5,
            green_points_earned: 25,
            pickup_deadline: '2026-12-16T23:59:00Z',
            created_at: '2026-12-16T10:00:00Z',
        });

        render(
            <QueryClientProvider client={makeClient()}>
                <HomeRadarPage />
            </QueryClientProvider>
        );

        expect(await screen.findByText('Cơm tấm bì chả')).toBeInTheDocument();
        expect(screen.getByText(/Còn 4 suất/i)).toBeInTheDocument();

        // Filter to Đồ uống (empty) -> click Mở rộng bán kính lên 10 km
        fireEvent.click(screen.getByRole('button', { name: 'Đồ uống' }));
        expect(
            screen.getByText(/Không tìm thấy món ăn phù hợp/i)
        ).toBeInTheDocument();
        fireEvent.click(
            screen.getByRole('button', { name: /Mở rộng bán kính lên 10 km/i })
        );
        expect(await screen.findByText('Cơm tấm bì chả')).toBeInTheDocument();

        // Trigger Semantic Search
        fireEvent.click(
            screen.getByRole('button', { name: /Đồ chay không đậu phộng/i })
        );
        expect(
            await screen.findByText('Kết quả tìm kiếm AI')
        ).toBeInTheDocument();

        // Open OrderModal and complete COD rescue -> remaining_quantity decrements 4 -> 3
        fireEvent.click(screen.getByRole('button', { name: /Cứu món ngay/i }));
        const confirmBtn = await screen.findByRole('button', {
            name: /Xác nhận cứu món/i,
        });
        fireEvent.click(confirmBtn);

        await waitFor(() => {
            expect(orderService.createRescueOrder).toHaveBeenCalledWith({
                dish_id: 'live-dish-1',
                quantity: 1,
                payment_method: 'COD',
            });
        });

        // Close order modal & verify stock decremented
        fireEvent.click(
            await screen.findByRole('button', { name: /^Đóng$/i })
        );
        fireEvent.click(screen.getByRole('button', { name: /Xóa tìm kiếm AI/i }));
        expect(await screen.findByText(/Còn 3 suất/i)).toBeInTheDocument();
    });

    it('HomeRadarPage fallback về dữ liệu mẫu minh họa khi API /stores/nearby lỗi', async () => {
        vi.mocked(discoveryService.getNearbyStores).mockRejectedValueOnce(
            new Error('Backend down')
        );

        render(
            <QueryClientProvider client={makeClient()}>
                <HomeRadarPage />
            </QueryClientProvider>
        );

        expect(
            await screen.findByText(/Không kết nối được API máy chủ cục bộ/i)
        ).toBeInTheDocument();
        expect(
            screen.getByText('Combo Bánh Mì & Cà Phê Sữa')
        ).toBeInTheDocument();
    });
});
