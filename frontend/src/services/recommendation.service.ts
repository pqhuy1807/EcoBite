import { apiClient } from '@/lib/api-client';
import type {
    DishAllergenNote,
    PersonalizedRecommendationItem,
    PersonalizedRecommendationsResponse,
    SemanticSearchIntent,
    SemanticSearchRequest,
    SemanticSearchResponse,
} from '@/types/api';

export interface GetPersonalizedParams {
    lat: number;
    lng: number;
    radius_km?: number;
    limit?: number;
}

type RawRecommendationRecord = Record<string, unknown>;

function normalizeItem(raw: RawRecommendationRecord): PersonalizedRecommendationItem {
    const dishId = String(raw.dish_id ?? raw.id ?? '');
    const dishName = String(raw.dish_name ?? raw.name ?? '');
    const originalPrice = Number(raw.original_price ?? 0);
    const currentPrice = Number(
        raw.current_price ?? raw.discounted_price ?? raw.rescue_price ?? originalPrice
    );

    const computedDiscount =
        originalPrice > 0
            ? Math.max(0, Math.round(((originalPrice - currentPrice) / originalPrice) * 100))
            : 0;
    const discountPercent =
        typeof raw.discount_percent === 'number'
            ? raw.discount_percent
            : computedDiscount;

    const isRuleDiscountActive = Boolean(raw.is_rule_discount_active);
    const isUrgentDeal =
        typeof raw.is_urgent_deal === 'boolean'
            ? raw.is_urgent_deal
            : isRuleDiscountActive || discountPercent >= 70;

    return {
        id: dishId,
        dish_id: dishId,
        store_id: String(raw.store_id ?? ''),
        store_name: String(raw.store_name ?? ''),
        store_address:
            typeof raw.store_address === 'string' ? raw.store_address : undefined,
        latitude: typeof raw.latitude === 'number' ? raw.latitude : null,
        longitude: typeof raw.longitude === 'number' ? raw.longitude : null,
        name: dishName,
        dish_name: dishName,
        category: String(raw.category ?? 'OTHER'),
        image_url: typeof raw.image_url === 'string' ? raw.image_url : null,
        original_price: originalPrice,
        current_price: currentPrice,
        discounted_price: currentPrice,
        discount_percent: discountPercent,
        is_rule_discount_active: isRuleDiscountActive,
        is_urgent_deal: isUrgentDeal,
        remaining_quantity:
            typeof raw.remaining_quantity === 'number'
                ? raw.remaining_quantity
                : undefined,
        pickup_window:
            typeof raw.pickup_window === 'string' ? raw.pickup_window : null,
        distance_meters: Number(raw.distance_meters ?? 0),
        score: Number(raw.score ?? 0),
        breakdown:
            raw.breakdown && typeof raw.breakdown === 'object'
                ? (raw.breakdown as Record<string, number>)
                : undefined,
        ai_justification:
            typeof raw.ai_justification === 'string' ? raw.ai_justification : null,
        allergens: Array.isArray(raw.allergens)
            ? (raw.allergens as Array<string | DishAllergenNote>)
            : undefined,
        dietary_notes: Array.isArray(raw.dietary_notes)
            ? (raw.dietary_notes as string[])
            : undefined,
    };
}

export const recommendationService = {
    async getPersonalized(
        params: GetPersonalizedParams
    ): Promise<PersonalizedRecommendationsResponse> {
        const limit = params.limit ?? 3;
        const { data } = await apiClient.get<{
            recommendations?: RawRecommendationRecord[];
            items?: RawRecommendationRecord[];
            total?: number;
            is_fallback?: boolean;
        }>('/recommendations/personalized', {
            params: {
                lat: params.lat,
                lng: params.lng,
                radius_km: params.radius_km ?? 5,
                top_k: limit,
                limit,
            },
        });

        const rawList = data.recommendations ?? data.items ?? [];
        const recommendations = rawList.map(normalizeItem);

        return {
            recommendations,
            items: recommendations,
            total: data.total ?? recommendations.length,
            is_fallback: Boolean(data.is_fallback),
        };
    },

    async searchSemantic(
        payload: SemanticSearchRequest
    ): Promise<SemanticSearchResponse> {
        const { data } = await apiClient.post<{
            query?: string;
            parsed_intent?: SemanticSearchIntent;
            extracted_filters?: SemanticSearchIntent;
            total?: number;
            is_fallback?: boolean;
            results?: RawRecommendationRecord[];
            items?: RawRecommendationRecord[];
        }>('/dishes/search-semantic', {
            query: payload.query,
            lat: payload.lat,
            lng: payload.lng,
            radius_km: payload.radius_km ?? 5,
        });

        const rawResults = data.results ?? data.items ?? [];
        const results = rawResults.map(normalizeItem);
        const parsedIntent = data.parsed_intent ?? data.extracted_filters ?? {};

        return {
            query: data.query ?? payload.query,
            parsed_intent: parsedIntent,
            extracted_filters: parsedIntent,
            total: data.total ?? results.length,
            is_fallback: Boolean(data.is_fallback),
            results,
            items: results,
        };
    },
};
