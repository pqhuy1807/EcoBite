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
    excluded_allergens: ['PEANUTS'],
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

    it('hiển thị đầy đủ 14 checkbox chất gây dị ứng chuẩn EU FIC và khớp mã chuẩn backend (PEANUTS)', async () => {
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
        await waitFor(() => {
            expect(peanutCheckbox.checked).toBe(true);
        });
    });

    it('chặn ngân sách âm, gửi mã chuẩn EU (PEANUTS, CRUSTACEANS), danh mục BEVERAGE và làm mới cache', async () => {
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce(
            INITIAL_PREFS
        );
        vi.mocked(preferenceService.updateMyPreferences).mockResolvedValueOnce({
            ...INITIAL_PREFS,
            dietary_preference: 'VEGETARIAN',
            excluded_allergens: ['PEANUTS', 'CRUSTACEANS'],
            preferred_categories: ['NOODLES', 'VEGETARIAN', 'BEVERAGE'],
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

        // Valid edits including BEVERAGE category & canonical allergen codes
        fireEvent.change(budgetInput, { target: { value: '40000' } });
        fireEvent.click(screen.getByLabelText(/Tôm, Cua/i));
        fireEvent.click(screen.getByLabelText(/Ăn chay \(Có trứng\/sữa\)/i));
        fireEvent.click(screen.getByRole('button', { name: /Đồ chay/i }));
        fireEvent.click(screen.getByRole('button', { name: /Đồ uống/i }));
        fireEvent.click(saveBtn);

        await waitFor(() => {
            expect(preferenceService.updateMyPreferences).toHaveBeenCalledWith({
                dietary_preference: 'VEGETARIAN',
                excluded_allergens: ['PEANUTS', 'CRUSTACEANS'],
                preferred_categories: ['NOODLES', 'VEGETARIAN', 'BEVERAGE'],
                max_budget: 40000,
            });
        });

        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['recommendations'] });
        expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['semantic-search'] });
    });

    it('cho phép bỏ chọn riêng lẻ dị ứng đã lưu (round-trip) và xóa max_budget về null', async () => {
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce({
            ...INITIAL_PREFS,
            excluded_allergens: ['Peanuts (Đậu phộng)', 'CRUSTACEANS'],
            max_budget: 50000,
        });
        vi.mocked(preferenceService.updateMyPreferences).mockResolvedValueOnce({
            ...INITIAL_PREFS,
            excluded_allergens: ['CRUSTACEANS'],
            max_budget: null,
        });

        const queryClient = createTestClient();
        render(
            <QueryClientProvider client={queryClient}>
                <AllergenPreferencesForm />
            </QueryClientProvider>
        );

        const peanutCheckbox = (await screen.findByLabelText(
            /Đậu phộng/i
        )) as HTMLInputElement;
        const crustaceanCheckbox = screen.getByLabelText(
            /Tôm, Cua/i
        ) as HTMLInputElement;

        expect(peanutCheckbox.checked).toBe(true);
        expect(crustaceanCheckbox.checked).toBe(true);

        // Uncheck ONLY peanuts & clear budget
        fireEvent.click(peanutCheckbox);
        expect(peanutCheckbox.checked).toBe(false);
        expect(crustaceanCheckbox.checked).toBe(true);

        const budgetInput = screen.getByLabelText(/Ngân sách tối đa/i);
        fireEvent.change(budgetInput, { target: { value: '' } });

        fireEvent.click(screen.getByRole('button', { name: /Lưu hồ sơ khẩu vị/i }));

        await waitFor(() => {
            expect(preferenceService.updateMyPreferences).toHaveBeenCalledWith({
                dietary_preference: 'NONE',
                excluded_allergens: ['CRUSTACEANS'],
                preferred_categories: ['NOODLES'],
                max_budget: null,
            });
        });

        await waitFor(() => {
            expect(peanutCheckbox.checked).toBe(false);
            expect(crustaceanCheckbox.checked).toBe(true);
        });
    });

    it('chuyển đổi chính xác nhãn cũ tiếng Việt/song ngữ ("Hải sản", "Milk (Sữa)") thành đúng checkbox và bộ đếm', async () => {
        vi.mocked(preferenceService.getMyPreferences).mockResolvedValueOnce({
            ...INITIAL_PREFS,
            excluded_allergens: ['Hải sản', 'Milk (Sữa)'],
        });

        const queryClient = createTestClient();
        render(
            <QueryClientProvider client={queryClient}>
                <AllergenPreferencesForm />
            </QueryClientProvider>
        );

        const milkCheckbox = (await screen.findByLabelText(
            /Sữa & Chế phẩm sữa/i
        )) as HTMLInputElement;
        const fishCheckbox = screen.getByLabelText(/Cá & Nước mắm/i) as HTMLInputElement;
        const crustaceanCheckbox = screen.getByLabelText(
            /Tôm, Cua/i
        ) as HTMLInputElement;
        const molluscCheckbox = screen.getByLabelText(
            /Nghêu, Sò, Ốc/i
        ) as HTMLInputElement;

        expect(milkCheckbox.checked).toBe(true);
        expect(fishCheckbox.checked).toBe(true);
        expect(crustaceanCheckbox.checked).toBe(true);
        expect(molluscCheckbox.checked).toBe(true);
        expect(screen.getByText(/Đã chọn: 4\/14/i)).toBeInTheDocument();
    });
});
