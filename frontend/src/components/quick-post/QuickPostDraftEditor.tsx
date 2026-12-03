'use client';

import React, { useMemo, useState } from 'react';
import {
    AlertTriangle,
    CheckCircle2,
    Clock,
    PackagePlus,
    Plus,
    Trash2,
} from 'lucide-react';
import { AllergenBadge } from '@/components/quick-post/AllergenBadge';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import {
    AI_ALLERGEN_NON_MEDICAL_DISCLAIMER,
    EU_ALLERGENS,
} from '@/lib/allergens';
import { extractApiErrorMessage } from '@/lib/api-client';
import { formatVND } from '@/lib/utils';
import { dishService } from '@/services/dish.service';
import type {
    MenuItemResponse,
    NLPAllergenWarning,
    QuickPostExtractionResponse,
    SurplusDishDraftItem,
    SurplusDishResponse,
} from '@/types/api';

interface EditableDraftCard extends SurplusDishDraftItem {
    localId: string;
    dietaryNotesInput: string;
    overridePriceInput: string;
}

interface QuickPostDraftEditorProps {
    extraction: QuickPostExtractionResponse;
    menuItems: MenuItemResponse[];
    onPublished: (result: { created_count: number; dishes: SurplusDishResponse[] }) => void;
    onCancel: () => void;
}

function toTimeInput(value?: string | null, fallback = '17:00'): string {
    if (!value) return fallback;
    const match = value.match(/^(\d{2}:\d{2})/);
    return match ? match[1] : fallback;
}

export function QuickPostDraftEditor({
    extraction,
    menuItems,
    onPublished,
    onCancel,
}: QuickPostDraftEditorProps) {
    const [pickupStart, setPickupStart] = useState(
        toTimeInput(extraction.pickup_start, '17:00')
    );
    const [pickupEnd, setPickupEnd] = useState(
        toTimeInput(extraction.pickup_end, '21:00')
    );
    const [ruleDiscountStartTime, setRuleDiscountStartTime] = useState('');
    const [drafts, setDrafts] = useState<EditableDraftCard[]>(() =>
        extraction.items.map((item, idx) => ({
            ...item,
            localId: `draft-${idx}-${item.dish_name}`,
            dietaryNotesInput: item.dietary_notes.join(', '),
            overridePriceInput:
                item.override_discounted_price !== null &&
                item.override_discounted_price !== undefined
                    ? String(item.override_discounted_price)
                    : '',
        }))
    );
    const [selectedNewAllergenByCard, setSelectedNewAllergenByCard] = useState<
        Record<string, string>
    >({});
    const [submitting, setSubmitting] = useState(false);
    const [validationError, setValidationError] = useState<string | null>(null);

    const hasInferredAllergens = useMemo(
        () =>
            drafts.some((card) =>
                card.allergens.some((warning) => warning.source !== 'EXPLICIT')
            ),
        [drafts]
    );

    const updateDraft = (
        localId: string,
        updater: (prev: EditableDraftCard) => EditableDraftCard
    ) => {
        setValidationError(null);
        setDrafts((prev) =>
            prev.map((item) => (item.localId === localId ? updater(item) : item))
        );
    };

    const handleRemoveDraft = (localId: string) => {
        setValidationError(null);
        setDrafts((prev) => prev.filter((item) => item.localId !== localId));
    };

    const handleRemoveAllergen = (localId: string, allergenKey: string) => {
        updateDraft(localId, (prev) => ({
            ...prev,
            allergens: prev.allergens.filter((w) => w.allergen !== allergenKey),
        }));
    };

    const handleAddExplicitAllergen = (localId: string) => {
        const chosen = selectedNewAllergenByCard[localId];
        if (!chosen) return;

        updateDraft(localId, (prev) => {
            if (prev.allergens.some((a) => a.allergen === chosen)) return prev;
            const newWarning: NLPAllergenWarning = {
                allergen: chosen,
                risk_level: 'HIGH',
                source: 'EXPLICIT',
                reason: 'Chủ quán bổ sung trực tiếp khi rà soát thẻ nháp',
            };
            return {
                ...prev,
                allergens: [...prev.allergens, newWarning],
            };
        });
        setSelectedNewAllergenByCard((prev) => ({ ...prev, [localId]: '' }));
    };

    const handleBatchPublish = async () => {
        setValidationError(null);

        if (drafts.length === 0) {
            setValidationError('Không còn thẻ nháp nào để mở bán.');
            return;
        }

        if (!pickupStart || !pickupEnd || pickupEnd <= pickupStart) {
            setValidationError('Giờ kết thúc nhận món phải sau giờ bắt đầu nhận món.');
            return;
        }

        if (
            ruleDiscountStartTime &&
            (ruleDiscountStartTime < pickupStart || ruleDiscountStartTime > pickupEnd)
        ) {
            setValidationError(
                'Giờ kích hoạt giảm sâu giờ chót phải nằm trong khung giờ nhận món.'
            );
            return;
        }

        const hasUnmatchedCatalog = drafts.some((item) => !item.matched_menu_id);
        if (hasUnmatchedCatalog) {
            setValidationError(
                'Vui lòng chọn món từ Thực đơn gốc cho tất cả thẻ nháp trước khi đăng.'
            );
            return;
        }

        const hasInvalidQty = drafts.some(
            (item) => !Number.isFinite(item.quantity) || item.quantity <= 0
        );
        if (hasInvalidQty) {
            setValidationError('Số lượng suất mở bán trên mỗi thẻ phải lớn hơn 0.');
            return;
        }

        setSubmitting(true);
        try {
            const response = await dishService.batchCreateSurplusDishes({
                pickup_start_time: pickupStart,
                pickup_end_time: pickupEnd,
                rule_discount_start_time: ruleDiscountStartTime || null,
                dishes: drafts.map((item) => {
                    const parsedOverride = item.overridePriceInput.trim()
                        ? Number(item.overridePriceInput.trim())
                        : null;
                    return {
                        menu_item_id: item.matched_menu_id!,
                        quantity: item.quantity,
                        remaining_quantity: item.quantity,
                        override_discounted_price:
                            parsedOverride !== null && Number.isFinite(parsedOverride)
                                ? parsedOverride
                                : null,
                        allergens: item.allergens.map((a) => ({
                            allergen: a.allergen,
                            risk_level: a.risk_level,
                            source: a.source,
                            reason: a.reason ?? null,
                        })),
                        dietary_notes: item.dietaryNotesInput
                            .split(',')
                            .map((note) => note.trim())
                            .filter(Boolean),
                    };
                }),
            });
            onPublished(response);
        } catch (err: unknown) {
            setValidationError(
                extractApiErrorMessage(err, 'Không thể đăng hàng loạt các thẻ nháp lên Radar.')
            );
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Card className="border-emerald-300 bg-white p-5 shadow-md">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-gray-100 pb-4">
                <div>
                    <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                        <CheckCircle2 className="h-4 w-4" />
                        Kết quả bóc tách AI ({drafts.length} món nháp)
                    </div>
                    <h3 className="mt-1 text-lg font-bold text-gray-900">
                        Rà soát thẻ nháp &amp; 1-Tap Đăng hàng loạt
                    </h3>
                </div>

                <Button type="button" variant="outline" size="sm" onClick={onCancel}>
                    Hủy &amp; thu lại
                </Button>
            </div>

            {/* Khung giờ nhận chung cho cả lô */}
            <div className="mb-5 rounded-xl border border-gray-200 bg-gray-50 p-4">
                <p className="mb-2.5 flex items-center gap-1.5 text-xs font-bold text-gray-800">
                    <Clock className="h-4 w-4 text-emerald-600" />
                    Khung giờ nhận món chung cho cả lô
                </p>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                    <div>
                        <label
                            htmlFor="batch-pickup-start"
                            className="mb-1 block text-xs font-medium text-gray-700"
                        >
                            Giờ bắt đầu nhận *
                        </label>
                        <input
                            id="batch-pickup-start"
                            type="time"
                            value={pickupStart}
                            onChange={(e) => setPickupStart(e.target.value)}
                            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                        />
                    </div>
                    <div>
                        <label
                            htmlFor="batch-pickup-end"
                            className="mb-1 block text-xs font-medium text-gray-700"
                        >
                            Giờ kết thúc nhận *
                        </label>
                        <input
                            id="batch-pickup-end"
                            type="time"
                            value={pickupEnd}
                            onChange={(e) => setPickupEnd(e.target.value)}
                            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                        />
                    </div>
                    <div>
                        <label
                            htmlFor="batch-rule-discount"
                            className="mb-1 block text-xs font-medium text-gray-700"
                        >
                            Giờ giảm sâu (-70%, tùy chọn)
                        </label>
                        <input
                            id="batch-rule-discount"
                            type="time"
                            value={ruleDiscountStartTime}
                            onChange={(e) => setRuleDiscountStartTime(e.target.value)}
                            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                        />
                    </div>
                </div>
            </div>

            {/* Non-medical AI disclaimer nếu có badge INFERRED */}
            {hasInferredAllergens && (
                <div className="mb-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    <p>{AI_ALLERGEN_NON_MEDICAL_DISCLAIMER}</p>
                </div>
            )}

            {/* Danh sách thẻ nháp */}
            {drafts.length === 0 ? (
                <div className="rounded-xl border border-dashed border-gray-300 p-6 text-center text-sm text-gray-600">
                    Bạn đã xóa hết thẻ nháp. Bấm Hủy để phân tích lại hoặc chuyển sang nhập thủ công.
                </div>
            ) : (
                <div className="space-y-4">
                    {drafts.map((card, index) => {
                        const isUnmatched = !card.matched_menu_id;
                        const matchedCatalog = menuItems.find(
                            (m) => m.id === card.matched_menu_id
                        );

                        return (
                            <div
                                key={card.localId}
                                className={`rounded-xl border p-4 transition ${
                                    isUnmatched
                                        ? 'border-amber-300 bg-amber-50/40'
                                        : 'border-gray-200 bg-white'
                                }`}
                            >
                                <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                                    <div>
                                        <div className="flex flex-wrap items-center gap-2">
                                            <span className="rounded-md bg-gray-100 px-2 py-0.5 text-xs font-bold text-gray-600">
                                                #{index + 1}
                                            </span>
                                            <h4 className="text-base font-bold text-gray-900">
                                                {card.dish_name}
                                            </h4>
                                            {isUnmatched ? (
                                                <Badge variant="warning">
                                                    Chưa khớp Thực đơn gốc
                                                </Badge>
                                            ) : (
                                                <Badge variant="success">
                                                    Đã khớp: {matchedCatalog?.name ?? 'Thực đơn gốc'}
                                                </Badge>
                                            )}
                                        </div>

                                        {card.side_components.length > 0 && (
                                            <p className="mt-1 text-xs text-gray-500">
                                                Món ăn kèm AI nhận diện:{' '}
                                                {card.side_components.join(', ')}
                                            </p>
                                        )}
                                    </div>

                                    <button
                                        type="button"
                                        onClick={() => handleRemoveDraft(card.localId)}
                                        aria-label={`Xóa thẻ ${card.dish_name}`}
                                        className="rounded-lg p-1.5 text-gray-400 hover:bg-red-50 hover:text-red-600"
                                    >
                                        <Trash2 className="h-4 w-4" />
                                    </button>
                                </div>

                                {card.missing_fields_warning.length > 0 && (
                                    <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                                        {card.missing_fields_warning.map((msg, i) => (
                                            <p key={i}>• {msg}</p>
                                        ))}
                                    </div>
                                )}

                                <div className="grid gap-3 md:grid-cols-12">
                                    <div className="md:col-span-5">
                                        <label
                                            htmlFor={`catalog-select-${card.localId}`}
                                            className="mb-1 block text-xs font-semibold text-gray-700"
                                        >
                                            Khớp Thực đơn gốc *
                                        </label>
                                        <select
                                            id={`catalog-select-${card.localId}`}
                                            value={card.matched_menu_id ?? ''}
                                            onChange={(e) =>
                                                updateDraft(card.localId, (prev) => ({
                                                    ...prev,
                                                    matched_menu_id: e.target.value || null,
                                                }))
                                            }
                                            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                                        >
                                            <option value="">
                                                -- Chọn món trong Thực đơn gốc --
                                            </option>
                                            {menuItems.map((m) => (
                                                <option key={m.id} value={m.id}>
                                                    {m.name} ({formatVND(m.original_price)})
                                                </option>
                                            ))}
                                        </select>
                                    </div>

                                    <div className="md:col-span-2">
                                        <label
                                            htmlFor={`qty-${card.localId}`}
                                            className="mb-1 block text-xs font-semibold text-gray-700"
                                        >
                                            Số lượng suất *
                                        </label>
                                        <input
                                            id={`qty-${card.localId}`}
                                            type="number"
                                            min={1}
                                            max={200}
                                            value={card.quantity}
                                            onChange={(e) =>
                                                updateDraft(card.localId, (prev) => ({
                                                    ...prev,
                                                    quantity: Number(e.target.value) || 0,
                                                }))
                                            }
                                            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                                        />
                                    </div>

                                    <div className="md:col-span-2">
                                        <label
                                            htmlFor={`price-${card.localId}`}
                                            className="mb-1 block text-xs font-semibold text-gray-700"
                                        >
                                            Giá xả tùy chỉnh
                                        </label>
                                        <input
                                            id={`price-${card.localId}`}
                                            type="number"
                                            min={1000}
                                            step={500}
                                            placeholder="Mặc định -50%"
                                            value={card.overridePriceInput}
                                            onChange={(e) =>
                                                updateDraft(card.localId, (prev) => ({
                                                    ...prev,
                                                    overridePriceInput: e.target.value,
                                                }))
                                            }
                                            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                                        />
                                    </div>

                                    <div className="md:col-span-3">
                                        <label
                                            htmlFor={`notes-${card.localId}`}
                                            className="mb-1 block text-xs font-semibold text-gray-700"
                                        >
                                            Ghi chú khẩu vị
                                        </label>
                                        <input
                                            id={`notes-${card.localId}`}
                                            type="text"
                                            value={card.dietaryNotesInput}
                                            onChange={(e) =>
                                                updateDraft(card.localId, (prev) => ({
                                                    ...prev,
                                                    dietaryNotesInput: e.target.value,
                                                }))
                                            }
                                            placeholder="Ví dụ: Ít cay, hộp giấy"
                                            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-emerald-500 focus:outline-none"
                                        />
                                    </div>
                                </div>

                                {/* Cảnh báo dị ứng 2 tầng + nút bổ sung EU allergen */}
                                <div className="mt-4 border-t border-gray-100 pt-3">
                                    <p className="mb-2 text-xs font-semibold text-gray-700">
                                        Cảnh báo dị ứng 2 tầng (bấm ? để xem giải thích):
                                    </p>

                                    <div className="flex flex-wrap items-start gap-2">
                                        {card.allergens.length === 0 ? (
                                            <span className="text-xs text-gray-400">
                                                Chưa ghi nhận chất gây dị ứng nào.
                                            </span>
                                        ) : (
                                            card.allergens.map((warning) => (
                                                <AllergenBadge
                                                    key={`${card.localId}-${warning.allergen}-${warning.source}`}
                                                    warning={warning}
                                                    onRemove={() =>
                                                        handleRemoveAllergen(
                                                            card.localId,
                                                            warning.allergen
                                                        )
                                                    }
                                                />
                                            ))
                                        )}
                                    </div>

                                    <div className="mt-2.5 flex flex-wrap items-center gap-2">
                                        <select
                                            aria-label={`Thêm chất gây dị ứng cho ${card.dish_name}`}
                                            value={selectedNewAllergenByCard[card.localId] ?? ''}
                                            onChange={(e) =>
                                                setSelectedNewAllergenByCard((prev) => ({
                                                    ...prev,
                                                    [card.localId]: e.target.value,
                                                }))
                                            }
                                            className="rounded-lg border border-gray-300 bg-white px-2.5 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
                                        >
                                            <option value="">
                                                + Bổ sung cảnh báo dị ứng chuẩn EU...
                                            </option>
                                            {EU_ALLERGENS.map((item) => (
                                                <option key={item.key} value={item.key}>
                                                    {item.key}
                                                </option>
                                            ))}
                                        </select>
                                        <Button
                                            type="button"
                                            size="sm"
                                            variant="outline"
                                            onClick={() =>
                                                handleAddExplicitAllergen(card.localId)
                                            }
                                        >
                                            <Plus className="mr-1 h-3.5 w-3.5" />
                                            Thêm
                                        </Button>
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            {validationError && (
                <div
                    role="alert"
                    className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-800"
                >
                    <AlertTriangle className="h-4 w-4 shrink-0 text-red-600" />
                    <span>{validationError}</span>
                </div>
            )}

            <div className="mt-5 flex flex-wrap items-center justify-end gap-3 border-t border-gray-100 pt-4">
                <Button type="button" variant="outline" onClick={onCancel}>
                    Hủy
                </Button>
                <Button
                    type="button"
                    isLoading={submitting}
                    disabled={drafts.length === 0}
                    onClick={() => void handleBatchPublish()}
                >
                    <PackagePlus className="mr-2 h-4 w-4" />
                    Đăng toàn bộ lên Radar ({drafts.length} món)
                </Button>
            </div>
        </Card>
    );
}
