import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AllergenPreferencesForm } from '@/components/preferences/AllergenPreferencesForm';
import { EU_ALLERGENS } from '@/lib/allergens';
import { preferenceService } from '@/services/preference.service';
import type { UserPreferenceResponse } from '@/types/api';

vi.mock('@/services/preference.service', () => ({
    preferenceService: {
        getMyPreferences: vi.fn(),
        updateMyPreferences: vi.fn(),
    },
}));

const INITIAL_PREFS: UserPreferenceResponse = {
    id: 'pref-1',
    user_id: 'consumer-1',
    preferred_categories: ['NOODLES'],
    dietary_preference: 'NONE',
    excluded_allergens: ['Peanuts (Đậu phộng)'],
    max_budget: 50000,
    updated_at: '2026-12-01T10:00:00Z',
};

function createTestClient() {
    return new QueryClient({
        defaultOptions: {
            queries: { retry: false },
            mutations: { retry: false },
        },
    });
}

describe('EC5-05: AllergenPreferencesForm', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('hiển thị đầy đủ 14 checkbox chất gây dị ứng chuẩn EU FIC và tải cấu hình ban đầu', async () => {
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce(
            INITIAL_PREFS
        );

        const queryClient = createTestClient();
        render(
            <QueryClientProvider client={queryClient}>
                <AllergenPreferencesForm />
            </QueryClientProvider>
        );

        await screen.findByText(/1\. Tác nhân gây dị ứng/i);
        expect(preferenceService.getMyPreferences).toHaveBeenCalledTimes(1);

        for (const allergen of EU_ALLERGENS) {
            expect(
                screen.getByLabelText((content) => content.includes(allergen.viLabel))
            ).toBeInTheDocument();
        }

        const peanutCheckbox = screen.getByLabelText(/Đậu phộng/i) as HTMLInputElement;
        expect(peanutCheckbox.checked).toBe(true);
    });

    it('chặn ngân sách âm và gửi updateMyPreferences + làm mới cache recommendations & semantic-search khi hợp lệ', async () => {
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce(
            INITIAL_PREFS
        );
        vi.mocked(preferenceService.updateMyPreferences).mockResolvedValueOnce({
            ...INITIAL_PREFS,
            dietary_preference: 'VEGETARIAN',
            excluded_allergens: ['Peanuts (Đậu phộng)', 'Crustaceans (Tôm/Cua)'],
            preferred_categories: ['NOODLES', 'VEGETARIAN'],
            max_budget: 40000,
        });

        const queryClient = createTestClient();
        const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries');

        render(
            <QueryClientProvider client={queryClient}>
                <AllergenPreferencesForm />
            </QueryClientProvider>
        );

        await waitFor(() => {
            expect(screen.getByLabelText(/Tôm, Cua/i)).toBeInTheDocument();
        });

        // Negative budget blocked
        const budgetInput = screen.getByLabelText(/Ngân sách tối đa/i);
        fireEvent.change(budgetInput, { target: { value: '-5000' } });
        const saveBtn = screen.getByRole('button', { name: /Lưu hồ sơ khẩu vị/i });
        fireEvent.click(saveBtn);

        expect(screen.getByRole('alert')).toHaveTextContent(/không được nhỏ hơn 0/i);
        expect(preferenceService.updateMyPreferences).not.toHaveBeenCalled();

        // Valid edits
        fireEvent.change(budgetInput, { target: { value: '40000' } });
        fireEvent.click(screen.getByLabelText(/Tôm, Cua/i));
        fireEvent.click(screen.getByLabelText(/Ăn chay \(Có trứng\/sữa\)/i));
        fireEvent.click(screen.getByRole('button', { name: /Đồ chay/i }));
        fireEvent.click(saveBtn);

        await waitFor(() => {
            expect(preferenceService.updateMyPreferences).toHaveBeenCalledWith({
                dietary_preference: 'VEGETARIAN',
                excluded_allergens: ['Peanuts (Đậu phộng)', 'Crustaceans (Tôm/Cua)'],
                preferred_categories: ['NOODLES', 'VEGETARIAN'],
                max_budget: 40000,
            });
        });

        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['recommendations'] });
        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['semantic-search'] });
    });
});
