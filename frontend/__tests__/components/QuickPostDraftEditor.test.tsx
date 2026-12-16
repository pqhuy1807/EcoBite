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

    it('QuickPostDraftEditor xử lý lỗi validate giờ nhận, thêm/xóa dị ứng, sửa ghi chú, xóa thẻ và lỗi API khi đăng', async () => {
        const extractionWithEvidence: QuickPostExtractionResponse = {
            ...MOCK_EXTRACTION,
            items: [
                {
                    ...MOCK_EXTRACTION.items[0],
                    allergens: [
                        {
                            allergen: 'Fish (Cá/Nước mắm)',
                            risk_level: 'HIGH',
                            source: 'EXPLICIT',
                            reason: 'Có mắm ruốc',
                            evidence_span: 'mắm ruốc',
                            verification_status: 'VERIFIED_TEXT',
                        },
                    ],
                },
            ],
        };

        render(
            <QuickPostDraftEditor
                extraction={extractionWithEvidence}
                menuItems={MENU_ITEMS}
                onPublished={vi.fn()}
                onCancel={vi.fn()}
            />
        );

        // Expand Spec 008 evidence_span popover
        fireEvent.click(
            screen.getByRole('button', { name: /Xem giải thích Fish/i })
        );
        expect(screen.getByText(/Bằng chứng: “mắm ruốc”/i)).toBeInTheDocument();
        expect(screen.getByText(/VERIFIED_TEXT/i)).toBeInTheDocument();

        // Add an EU allergen from dropdown
        const addSelect = screen.getByLabelText(
            /Thêm chất gây dị ứng cho Bún bò Huế/i
        );
        fireEvent.change(addSelect, { target: { value: 'Sesame (Mè/Vừng)' } });
        fireEvent.click(screen.getByRole('button', { name: /^Thêm$/i }));
        expect(
            screen.getByRole('button', { name: /Xóa cảnh báo Sesame/i })
        ).toBeInTheDocument();

        // Remove allergen warning
        fireEvent.click(
            screen.getByRole('button', { name: /Xóa cảnh báo Sesame/i })
        );
        expect(
            screen.queryByRole('button', { name: /Xóa cảnh báo Sesame/i })
        ).not.toBeInTheDocument();

        // Edit dietary notes & invalid pickup time
        fireEvent.change(screen.getByLabelText(/Ghi chú khẩu vị/i), {
            target: { value: 'Không hành, Hộp bã mía' },
        });
        fireEvent.change(screen.getByLabelText(/Giờ kết thúc nhận/i), {
            target: { value: '16:00' },
        });
        fireEvent.click(
            screen.getByRole('button', { name: /Đăng toàn bộ lên Radar/i })
        );
        expect(screen.getByRole('alert')).toHaveTextContent(
            /Giờ kết thúc nhận món phải sau giờ bắt đầu/i
        );

        // Fix pickup end but set out-of-bounds rule discount time
        fireEvent.change(screen.getByLabelText(/Giờ kết thúc nhận/i), {
            target: { value: '21:00' },
        });
        fireEvent.change(screen.getByLabelText(/Giờ giảm sâu/i), {
            target: { value: '22:00' },
        });
        fireEvent.click(
            screen.getByRole('button', { name: /Đăng toàn bộ lên Radar/i })
        );
        expect(screen.getByRole('alert')).toHaveTextContent(/khung giờ nhận món/i);

        // Clear rule discount and simulate server error on batch publish
        fireEvent.change(screen.getByLabelText(/Giờ giảm sâu/i), {
            target: { value: '' },
        });
        vi.mocked(dishService.batchCreateSurplusDishes).mockRejectedValueOnce(
            new Error('Batch failed')
        );
        fireEvent.click(
            screen.getByRole('button', { name: /Đăng toàn bộ lên Radar/i })
        );
        expect(await screen.findByRole('alert')).toHaveTextContent(
            /Batch failed/i
        );

        // Remove only remaining card -> shows empty draft state
        fireEvent.click(
            screen.getByRole('button', { name: /Xóa thẻ Bún bò Huế/i })
        );
        expect(
            screen.getByText(/Bạn đã xóa hết thẻ nháp/i)
        ).toBeInTheDocument();
    });

    it('VoiceQuickPostPanel hỗ trợ điền câu mẫu, tải/xóa file âm thanh, báo lỗi vượt 10MB, lỗi API khác 503 và gọi onExtracted khi thành công', async () => {
        const onExtracted = vi.fn();
        const onFallback = vi.fn();

        const { container } = render(
            <VoiceQuickPostPanel
                onExtracted={onExtracted}
                onFallbackToManual={onFallback}
            />
        );

        // Click Điền câu mẫu & manual fallback link
        fireEvent.click(screen.getByRole('button', { name: /Điền câu mẫu/i }));
        expect(
            (
                screen.getByLabelText(
                    /Mô tả lô món dư bằng tiếng Việt/i
                ) as HTMLTextAreaElement
            ).value
        ).toContain('bún bò Huế');

        fireEvent.click(
            screen.getByRole('button', { name: /Nhập thủ công thay thế/i })
        );
        expect(onFallback).toHaveBeenCalled();

        // Reject oversized file (> 10 MB)
        const fileInput = container.querySelector(
            'input[type="file"]'
        ) as HTMLInputElement;
        const hugeFile = new File(
            [new Uint8Array(10 * 1024 * 1024 + 512)],
            'huge.mp3',
            { type: 'audio/mpeg' }
        );
        fireEvent.change(fileInput, { target: { files: [hugeFile] } });
        expect(screen.getByRole('alert')).toHaveTextContent(/10 MB/i);

        // Accept valid audio file & clear it
        const okFile = new File([new Uint8Array(1024)], 'voice.mp3', {
            type: 'audio/mpeg',
        });
        fireEvent.change(fileInput, { target: { files: [okFile] } });
        expect(screen.getByText(/Đã chọn tệp: voice\.mp3/i)).toBeInTheDocument();
        fireEvent.click(screen.getByRole('button', { name: /Xóa âm thanh/i }));
        expect(
            screen.queryByText(/Đã chọn tệp: voice\.mp3/i)
        ).not.toBeInTheDocument();

        // Non-503 API error shows alert without triggering manual fallback
        vi.mocked(mlService.parseDishNlp).mockRejectedValueOnce({
            isAxiosError: true,
            response: { status: 422, data: { detail: 'Empty audio input' } },
        });
        fireEvent.click(screen.getByRole('button', { name: /Phân tích bằng AI/i }));
        expect(await screen.findByRole('alert')).toHaveTextContent(
            /Empty audio input|Không thể phân tích/i
        );

        // Successful extraction triggers onExtracted
        vi.mocked(mlService.parseDishNlp).mockResolvedValueOnce(MOCK_EXTRACTION);
        fireEvent.click(screen.getByRole('button', { name: /Phân tích bằng AI/i }));
        await waitFor(() => {
            expect(onExtracted).toHaveBeenCalledWith(
                MOCK_EXTRACTION,
                expect.stringContaining('bún bò Huế')
            );
        });
    });
});
