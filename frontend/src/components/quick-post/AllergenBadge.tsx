'use client';

import React, { useState } from 'react';
import { HelpCircle, ShieldAlert, Sparkles, X } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import {
    AI_ALLERGEN_NON_MEDICAL_DISCLAIMER,
    getAllergenSourceMeta,
} from '@/lib/allergens';
import type { NLPAllergenWarning } from '@/types/api';

interface AllergenBadgeProps {
    warning: NLPAllergenWarning;
    onRemove?: () => void;
}

export function AllergenBadge({ warning, onRemove }: AllergenBadgeProps) {
    const [showRationale, setShowRationale] = useState(false);
    const meta = getAllergenSourceMeta(warning.source);
    const isExplicit = meta.source === 'EXPLICIT';
    const rationaleText = warning.reason?.trim() || meta.description;

    return (
        <div className="inline-flex flex-col gap-1">
            <Badge
                variant={meta.badgeVariant}
                className="gap-1.5 py-1 pl-2.5 pr-2 text-xs font-semibold"
                title={rationaleText}
            >
                {isExplicit ? (
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                ) : (
                    <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                )}
                <span>{meta.label}:</span>
                <span className="font-bold">{warning.allergen}</span>

                <button
                    type="button"
                    onClick={() => setShowRationale((prev) => !prev)}
                    aria-label={`Xem giải thích ${warning.allergen}`}
                    aria-expanded={showRationale}
                    className="ml-0.5 rounded-full p-0.5 opacity-80 transition hover:bg-black/10 hover:opacity-100"
                >
                    <HelpCircle className="h-3.5 w-3.5" />
                </button>

                {onRemove && (
                    <button
                        type="button"
                        onClick={onRemove}
                        aria-label={`Xóa cảnh báo ${warning.allergen}`}
                        className="ml-0.5 rounded-full p-0.5 opacity-80 transition hover:bg-black/10 hover:opacity-100"
                    >
                        <X className="h-3.5 w-3.5" />
                    </button>
                )}
            </Badge>

            {showRationale && (
                <div
                    role="note"
                    className="max-w-xs rounded-lg border border-gray-200 bg-white p-2.5 text-[11px] leading-relaxed text-gray-700 shadow-sm"
                >
                    <p className="font-semibold text-gray-900">
                        Mức độ rủi ro: {warning.risk_level} • Nguồn: {meta.label}
                    </p>
                    <p className="mt-0.5">{rationaleText}</p>
                    {warning.evidence_span && (
                        <p className="mt-1 rounded bg-gray-50 px-1.5 py-0.5 text-[10px] text-gray-600">
                            Bằng chứng: “{warning.evidence_span}”
                            {warning.verification_status
                                ? ` (${warning.verification_status})`
                                : ''}
                        </p>
                    )}
                    {!isExplicit && (
                        <p className="mt-1 text-[10px] text-amber-700">
                            {AI_ALLERGEN_NON_MEDICAL_DISCLAIMER}
                        </p>
                    )}
                </div>
            )}
        </div>
    );
}
