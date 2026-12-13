'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { Loader2, Search, Sparkles, X } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { extractApiErrorMessage } from '@/lib/api-client';
import { recommendationService } from '@/services/recommendation.service';
import type { SemanticSearchResponse } from '@/types/api';

export const SEMANTIC_QUICK_PROMPTS = [
    'Món nước nóng dưới 30k gần đây',
    'Đồ chay không đậu phộng',
    'Bánh ngọt giảm sâu dưới 25k',
] as const;

interface SemanticSearchBarProps {
    lat: number;
    lng: number;
    radiusKm: number;
    onResultsChange: (
        payload: { query: string; response: SemanticSearchResponse } | null
    ) => void;
}

export function SemanticSearchBar({
    lat,
    lng,
    radiusKm,
    onResultsChange,
}: SemanticSearchBarProps) {
    const [inputValue, setInputValue] = useState('');
    const [activeQuery, setActiveQuery] = useState('');

    const { data, isFetching, isError, error } = useQuery({
        queryKey: ['semantic-search', activeQuery, lat, lng, radiusKm],
        queryFn: () =>
            recommendationService.searchSemantic({
                query: activeQuery,
                lat,
                lng,
                radius_km: radiusKm,
            }),
        enabled: activeQuery.length > 0,
    });

    useEffect(() => {
        if (activeQuery && data) {
            onResultsChange({ query: activeQuery, response: data });
        }
    }, [activeQuery, data, onResultsChange]);

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault();
        const trimmed = inputValue.trim();
        if (!trimmed) {
            handleClear();
            return;
        }
        setActiveQuery(trimmed);
    };

    const handleChipClick = (promptText: string) => {
        setInputValue(promptText);
        setActiveQuery(promptText);
    };

    const handleClear = () => {
        setInputValue('');
        setActiveQuery('');
        onResultsChange(null);
    };

    const httpStatus = (error as { response?: { status?: number } } | null)?.response
        ?.status;
    const intent = data?.parsed_intent;

    return (
        <div className="space-y-3">
            <form onSubmit={handleSubmit} className="flex flex-col gap-2 sm:flex-row">
                <div className="relative flex-1">
                    <Sparkles className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-emerald-600" />
                    <input
                        id="semantic-search-input"
                        name="semantic_query"
                        type="text"
                        value={inputValue}
                        onChange={(e) => setInputValue(e.target.value)}
                        aria-label="Tìm kiếm món ăn theo ngữ nghĩa tiếng Việt"
                        placeholder="Hỏi AI: Ví dụ “Món nước nóng dưới 30k gần đây” hoặc “Đồ chay không đậu phộng”..."
                        className="w-full rounded-full border border-emerald-200 bg-emerald-50/30 py-2.5 pl-10 pr-4 text-xs text-gray-900 placeholder:text-gray-500 focus:border-emerald-500 focus:bg-white focus:outline-none sm:text-sm"
                    />
                </div>

                <div className="flex items-center gap-2">
                    <Button type="submit" size="sm" disabled={isFetching}>
                        {isFetching ? (
                            <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                        ) : (
                            <Search className="mr-1.5 h-3.5 w-3.5" />
                        )}
                        Tìm bằng AI
                    </Button>

                    {activeQuery && (
                        <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={handleClear}
                            aria-label="Xóa tìm kiếm AI"
                        >
                            <X className="mr-1 h-3.5 w-3.5" />
                            Xóa tìm kiếm AI
                        </Button>
                    )}
                </div>
            </form>

            {/* Quick Prompt Chips */}
            <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold text-gray-500">
                    Gợi ý nhanh:
                </span>
                {SEMANTIC_QUICK_PROMPTS.map((prompt) => (
                    <button
                        key={prompt}
                        type="button"
                        onClick={() => handleChipClick(prompt)}
                        className={`rounded-full border px-3 py-1 text-[11px] font-medium transition ${
                            activeQuery === prompt
                                ? 'border-emerald-600 bg-emerald-600 text-white'
                                : 'border-emerald-200 bg-white text-emerald-800 hover:bg-emerald-50'
                        }`}
                    >
                        {prompt}
                    </button>
                ))}
            </div>

            {isFetching && activeQuery && (
                <div className="flex items-center gap-2 text-xs font-medium text-emerald-700">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>AI đang phân tích nhu cầu “{activeQuery}”...</span>
                </div>
            )}

            {isError && (
                <div
                    role="alert"
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900"
                >
                    <span>
                        {httpStatus === 401
                            ? 'Vui lòng đăng nhập tài khoản Người tiêu dùng để dùng Tìm kiếm ngữ nghĩa AI.'
                            : extractApiErrorMessage(
                                  error,
                                  'Không thể thực hiện tìm kiếm ngữ nghĩa lúc này.'
                              )}
                    </span>
                    {httpStatus === 401 && (
                        <Link
                            href="/login"
                            className="font-semibold text-emerald-700 underline"
                        >
                            Đăng nhập ngay
                        </Link>
                    )}
                </div>
            )}

            {activeQuery && data && !isFetching && (
                <div className="flex flex-wrap items-center gap-2 rounded-xl border border-emerald-100 bg-emerald-50/60 px-3.5 py-2 text-xs">
                    <span className="font-semibold text-emerald-900">
                        AI hiểu yêu cầu ({data.total} kết quả):
                    </span>

                    {intent?.max_price !== null && intent?.max_price !== undefined && (
                        <Badge variant="info">
                            Tối đa {Number(intent.max_price).toLocaleString('vi-VN')}đ
                        </Badge>
                    )}

                    {intent?.categories?.map((cat) => (
                        <Badge key={cat} variant="success">
                            {cat}
                        </Badge>
                    ))}

                    {(intent?.dietary || intent?.dietary_preference) && (
                        <Badge variant="success">
                            {intent.dietary || intent.dietary_preference}
                        </Badge>
                    )}

                    {intent?.excluded_allergens?.map((alg) => (
                        <Badge key={alg} variant="danger">
                            Tránh: {alg}
                        </Badge>
                    ))}

                    {intent?.keywords?.map((kw) => (
                        <Badge key={kw} variant="neutral">
                            {kw}
                        </Badge>
                    ))}

                    {data.is_fallback && (
                        <span className="ml-auto text-[11px] font-medium text-amber-700">
                            Đang dùng lọc từ khóa dự phòng
                        </span>
                    )}
                </div>
            )}
        </div>
    );
}
