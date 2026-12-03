import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { QuickPostDraftEditor } from '@/components/quick-post/QuickPostDraftEditor';
import { VoiceQuickPostPanel } from '@/components/quick-post/VoiceQuickPostPanel';
import { AI_ALLERGEN_NON_MEDICAL_DISCLAIMER } from '@/lib/allergens';
import { dishService } from '@/services/dish.service';
import { mlService } from '@/services/ml.service';
import type { MenuItemResponse, QuickPostExtractionResponse } from '@/types/api';

vi.mock('@/services/dish.service', () => ({
    dishService: {
        batchCreateSurplusDishes: vi.fn(),
    },
}));

vi.mock('@/services/ml.service', () => ({
    mlService: {
        parseDishNlp: vi.fn(),
    },
}));

const MENU_ITEMS: MenuItemResponse[] = [
    {
        id: 'menu-1',
        store_id: 'store-1',
        name: 'Bún bò Huế đặc biệt',
        category: 'NOODLES',
        original_price: 55000,
        image_url: 'https://example.com/bun-bo.jpg',
        standard_ingredients: ['Thịt bò', 'Bún'],
        base_allergens: ['Fish (Cá/Nước mắm)'],
        dietary_type: 'NON_VEGAN',
        is_active: true,
        created_at: '2026-12-01T10:00:00Z',
        updated_at: '2026-12-01T10:00:00Z',
    },
    {
        id: 'menu-2',
        store_id: 'store-1',
        name: 'Bánh mì chả lụa',
        category: 'BAKERY',
        original_price: 30000,
        image_url: 'https://example.com/banh-mi.jpg',
        standard_ingredients: ['Bột mì', 'Chả lụa'],
        base_allergens: ['Cereals containing gluten (Bột mì/Bánh mì)'],
        dietary_type: 'NON_VEGAN',
        is_active: true,
        created_at: '2026-12-01T10:00:00Z',
        updated_at: '2026-12-01T10:00:00Z',
    },
];

const MOCK_EXTRACTION: QuickPostExtractionResponse = {
    pickup_start: '17:30:00',
    pickup_end: '21:00:00',
    items: [
        {
            matched_menu_id: 'menu-1',
            dish_name: 'Bún bò Huế',
            quantity: 5,
            original_price: 55000,
            override_discounted_price: 25000,
            side_components: ['Rau sống', 'Mắm ruốc'],
            allergens: [
                {
                    allergen: 'Fish (Cá/Nước mắm)',
                    risk_level: 'HIGH',
                    source: 'EXPLICIT',
                    reason: 'Nước dùng có mắm ruốc/nước mắm theo khai báo của quán',
                },
                {
                    allergen: 'Peanuts (Đậu phộng)',
                    risk_level: 'MEDIUM',
                    source: 'INFERRED',
                    reason: 'AI suy luận có thể ăn kèm sa tế đậu phộng',
                },
            ],
            dietary_notes: ['Ít cay'],
            missing_fields_warning: [],
        },
        {
            matched_menu_id: null,
            dish_name: 'Bánh mì ổ cuối ca',
            quantity: 3,
            original_price: 30000,
            override_discounted_price: null,
            side_components: [],
            allergens: [],
            dietary_notes: [],
            missing_fields_warning: ['Chưa khớp tự động với món trong Thực đơn gốc'],
        },
    ],
};

describe('EC5-04: QuickPostDraftEditor & VoiceQuickPostPanel', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('hiển thị phân tầng 2 loại huy hiệu dị ứng (Đỏ EXPLICIT vs Hổ phách INFERRED), disclaimer và banner thiếu trường', () => {
        render(
            <QuickPostDraftEditor
                extraction={MOCK_EXTRACTION}
                menuItems={MENU_ITEMS}
                onPublished={vi.fn()}
                onCancel={vi.fn()}
            />
        );

        expect(screen.getByText(/Chủ quán báo/i)).toBeInTheDocument();
        expect(screen.getAllByText(/AI suy luận/i).length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText(/AI suy luận:/i)).toBeInTheDocument();
        expect(screen.getByText(AI_ALLERGEN_NON_MEDICAL_DISCLAIMER)).toBeInTheDocument();
        expect(
            screen.getByText(/Chưa khớp tự động với món trong Thực đơn gốc/i)
        ).toBeInTheDocument();

        // Inspect tooltip/popover rationale
        const rationaleBtn = screen.getByRole('button', {
            name: /Xem giải thích Peanuts \(Đậu phộng\)/i,
        });
        fireEvent.click(rationaleBtn);
        expect(
            screen.getByText(/AI suy luận có thể ăn kèm sa tế đậu phộng/i)
        ).toBeInTheDocument();
    });

    it('chặn Đăng hàng loạt nếu vẫn còn thẻ có matched_menu_id === null, cho phép chọn từ thực đơn gốc, sửa số lượng/giá và gọi batchCreateSurplusDishes', async () => {
        vi.mocked(dishService.batchCreateSurplusDishes).mockResolvedValueOnce({
            created_count: 2,
            dishes: [],
        });
        const onPublished = vi.fn();

        render(
            <QuickPostDraftEditor
                extraction={MOCK_EXTRACTION}
                menuItems={MENU_ITEMS}
                onPublished={onPublished}
                onCancel={vi.fn()}
            />
        );

        const publishBtn = screen.getByRole('button', {
            name: /Đăng toàn bộ lên Radar/i,
        });
        fireEvent.click(publishBtn);

        expect(
            screen.getByText(/Vui lòng chọn món từ Thực đơn gốc cho tất cả thẻ nháp/i)
        ).toBeInTheDocument();
        expect(dishService.batchCreateSurplusDishes).not.toHaveBeenCalled();

        // Select catalog item for card #2
        const selects = screen.getAllByLabelText(/Khớp Thực đơn gốc/i);
        fireEvent.change(selects[1], { target: { value: 'menu-2' } });

        // Edit quantity on card #1 and override price on card #2
        const qtyInputs = screen.getAllByLabelText(/Số lượng suất/i);
        fireEvent.change(qtyInputs[0], { target: { value: '8' } });

        const priceInputs = screen.getAllByLabelText(/Giá xả tùy chỉnh/i);
        fireEvent.change(priceInputs[1], { target: { value: '15000' } });

        fireEvent.click(publishBtn);

        await waitFor(() => {
            expect(dishService.batchCreateSurplusDishes).toHaveBeenCalledTimes(1);
        });

        expect(dishService.batchCreateSurplusDishes).toHaveBeenCalledWith({
            pickup_start_time: '17:30',
            pickup_end_time: '21:00',
            rule_discount_start_time: null,
            dishes: [
                {
                    menu_item_id: 'menu-1',
                    quantity: 8,
                    remaining_quantity: 8,
                    override_discounted_price: 25000,
                    allergens: [
                        {
                            allergen: 'Fish (Cá/Nước mắm)',
                            risk_level: 'HIGH',
                            source: 'EXPLICIT',
                            reason: 'Nước dùng có mắm ruốc/nước mắm theo khai báo của quán',
                        },
                        {
                            allergen: 'Peanuts (Đậu phộng)',
                            risk_level: 'MEDIUM',
                            source: 'INFERRED',
                            reason: 'AI suy luận có thể ăn kèm sa tế đậu phộng',
                        },
                    ],
                    dietary_notes: ['Ít cay'],
                },
                {
                    menu_item_id: 'menu-2',
                    quantity: 3,
                    remaining_quantity: 3,
                    override_discounted_price: 15000,
                    allergens: [],
                    dietary_notes: [],
                },
            ],
        });
        expect(onPublished).toHaveBeenCalled();
    });

    it('chuyển mượt sang chế độ thủ công và giữ nguyên ghi chú text khi AI trả lỗi 503', async () => {
        vi.mocked(mlService.parseDishNlp).mockRejectedValueOnce({
            isAxiosError: true,
            response: {
                status: 503,
                data: { detail: 'Gemini service unavailable' },
            },
        });

        const onFallbackToManual = vi.fn();
        render(
            <VoiceQuickPostPanel
                onExtracted={vi.fn()}
                onFallbackToManual={onFallbackToManual}
            />
        );

        const textarea = screen.getByLabelText(/Mô tả lô món dư bằng tiếng Việt/i);
        fireEvent.change(textarea, {
            target: { value: 'Dư 4 phần cơm tấm sườn 30k nhận trước 20h' },
        });

        const analyzeBtn = screen.getByRole('button', { name: /Phân tích bằng AI/i });
        fireEvent.click(analyzeBtn);

        await waitFor(() => {
            expect(onFallbackToManual).toHaveBeenCalledWith(
                'Dư 4 phần cơm tấm sườn 30k nhận trước 20h'
            );
        });

        expect(screen.getByRole('alert')).toHaveTextContent(/503|thủ công/i);
    });
});
