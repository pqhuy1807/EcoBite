import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '@/lib/api-client';
import { authService } from '@/services/auth.service';
import { discoveryService } from '@/services/discovery.service';
import { dishService } from '@/services/dish.service';
import { menuService } from '@/services/menu.service';
import { mlService, resolveAudioFilename } from '@/services/ml.service';
import { orderService } from '@/services/order.service';
import { preferenceService } from '@/services/preference.service';
import { recommendationService } from '@/services/recommendation.service';
import { storeService } from '@/services/store.service';

vi.mock('@/lib/api-client', () => ({
    apiClient: {
        get: vi.fn(),
        post: vi.fn(),
        put: vi.fn(),
        patch: vi.fn(),
        delete: vi.fn(),
    },
}));

describe('Frontend API Services Unit Suite', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        localStorage.clear();
    });

    describe('authService', () => {
        it('gọi register, login (lưu localStorage + dispatch event), getCurrentUser và logout', async () => {
            const mockUser = {
                id: 'u1',
                email: 'a@ecobite.vn',
                full_name: 'Nguyễn Văn An',
                role: 'CONSUMER' as const,
            };
            vi.mocked(apiClient.post).mockResolvedValueOnce({ data: mockUser });
            const reg = await authService.register({
                email: 'a@ecobite.vn',
                password: 'Password123!',
                full_name: 'Nguyễn Văn An',
                phone: '0901234567',
            });
            expect(reg).toEqual(mockUser);
            expect(apiClient.post).toHaveBeenCalledWith(
                '/auth/register',
                expect.objectContaining({ email: 'a@ecobite.vn' })
            );

            const authEventSpy = vi.fn();
            window.addEventListener('ecobite-auth-change', authEventSpy);

            vi.mocked(apiClient.post).mockResolvedValueOnce({
                data: {
                    access_token: 'acc-1',
                    refresh_token: 'ref-1',
                    token_type: 'bearer',
                    expires_in: 3600,
                    user: mockUser,
                },
            });
            const logged = await authService.login({
                email: 'a@ecobite.vn',
                password: 'Password123!',
            });
            expect(logged.access_token).toBe('acc-1');
            expect(localStorage.getItem('access_token')).toBe('acc-1');
            expect(authService.getCurrentUser()).toEqual(mockUser);
            expect(authEventSpy).toHaveBeenCalledTimes(1);

            localStorage.setItem('user', '{corrupt-json');
            expect(authService.getCurrentUser()).toBeNull();

            authService.logout();
            expect(localStorage.getItem('access_token')).toBeNull();
            expect(authService.getCurrentUser()).toBeNull();
            window.removeEventListener('ecobite-auth-change', authEventSpy);
        });
    });

    describe('discoveryService & storeService', () => {
        it('truyền đúng params /stores/nearby kể cả khi lọc theo category hoặc ALL', async () => {
            vi.mocked(apiClient.get).mockResolvedValue({
                data: { total: 0, radius_km: 5, user_location: { lat: 10.7, lng: 106.7 }, results: [] },
            });

            await discoveryService.getNearbyStores({ lat: 10.7, lng: 106.7 });
            expect(apiClient.get).toHaveBeenCalledWith('/stores/nearby', {
                params: { lat: 10.7, lng: 106.7, radius_km: 5 },
            });

            await discoveryService.getNearbyStores({
                lat: 10.7,
                lng: 106.7,
                radius_km: 3,
                category: 'BEVERAGE',
            });
            expect(apiClient.get).toHaveBeenLastCalledWith('/stores/nearby', {
                params: { lat: 10.7, lng: 106.7, radius_km: 3, category: 'BEVERAGE' },
            });
        });

        it('thực thi đủ onboardStore, getStoreById, getMyStore, getPendingStores và reviewStoreKyc', async () => {
            vi.mocked(apiClient.post).mockResolvedValueOnce({
                data: { id: 's1', name: 'Quán A', kyc_status: 'PENDING', message: 'ok' },
            });
            await storeService.onboardStore({
                name: 'Quán A',
                description: 'Mô tả',
                address: '10 Lê Lợi',
                latitude: 10.7,
                longitude: 106.7,
                phone: '0909999999',
                kyc_license_url: 'https://cdn.example.com/kyc.png',
            });
            expect(apiClient.post).toHaveBeenCalledWith(
                '/stores/onboard',
                expect.objectContaining({ name: 'Quán A' })
            );

            vi.mocked(apiClient.get)
                .mockResolvedValueOnce({ data: { id: 's1' } })
                .mockResolvedValueOnce({ data: { id: 's1' } })
                .mockResolvedValueOnce({ data: { total: 1, items: [{ id: 's2' }] } });

            await storeService.getStoreById('s1');
            await storeService.getMyStore();
            const pending = await storeService.getPendingStores();
            expect(pending).toEqual([{ id: 's2' }]);

            vi.mocked(apiClient.patch).mockResolvedValueOnce({
                data: { store_id: 's2', kyc_status: 'REJECTED', reject_reason: 'Mờ', reviewed_at: 'now' },
            });
            await storeService.reviewStoreKyc('s2', 'REJECTED', 'Mờ');
            expect(apiClient.patch).toHaveBeenCalledWith('/admin/stores/s2/review', {
                decision: 'REJECTED',
                reject_reason: 'Mờ',
            });
        });
    });

    describe('menuService & dishService', () => {
        it('gọi đầy đủ CRUD menuService', async () => {
            vi.mocked(apiClient.get).mockResolvedValueOnce({
                data: { total: 1, items: [{ id: 'm1', name: 'Phở' }] },
            });
            expect(await menuService.getStoreMenuItems('s1')).toEqual([
                { id: 'm1', name: 'Phở' },
            ]);

            vi.mocked(apiClient.post).mockResolvedValueOnce({ data: { id: 'm2' } });
            await menuService.createMenuItem('s1', {
                name: 'Bún',
                category: 'NOODLES',
                original_price: 40000,
                image_url: 'https://cdn.example.com/bun.jpg',
            });
            expect(apiClient.post).toHaveBeenCalledWith(
                '/stores/s1/menu-items',
                expect.objectContaining({ name: 'Bún' })
            );

            vi.mocked(apiClient.put).mockResolvedValueOnce({ data: { id: 'm2' } });
            await menuService.updateMenuItem('m2', { name: 'Bún bò' });
            expect(apiClient.put).toHaveBeenCalledWith('/menu-items/m2', {
                name: 'Bún bò',
            });

            vi.mocked(apiClient.delete).mockResolvedValueOnce({ data: { id: 'm2' } });
            await menuService.deleteMenuItem('m2');
            expect(apiClient.delete).toHaveBeenCalledWith('/menu-items/m2');
        });

        it('gọi đầy đủ dishService (getActive, create, batch, updateQuantity)', async () => {
            vi.mocked(apiClient.get).mockResolvedValueOnce({
                data: { store_id: 's1', dishes: [{ id: 'd1' }] },
            });
            expect(await dishService.getActiveStoreDishes('s1')).toEqual([{ id: 'd1' }]);

            vi.mocked(apiClient.post).mockResolvedValueOnce({ data: { id: 'd2' } });
            await dishService.createSurplusDish({
                menu_item_id: 'm1',
                total_quantity: 5,
                pickup_start_time: '17:00',
                pickup_end_time: '20:00',
            });
            expect(apiClient.post).toHaveBeenCalledWith(
                '/dishes',
                expect.objectContaining({ menu_item_id: 'm1' })
            );

            vi.mocked(apiClient.post).mockResolvedValueOnce({
                data: { created_count: 1, dishes: [] },
            });
            await dishService.batchCreateSurplusDishes({
                pickup_start_time: '17:00',
                pickup_end_time: '20:00',
                dishes: [{ menu_item_id: 'm1', quantity: 5 }],
            });
            expect(apiClient.post).toHaveBeenLastCalledWith(
                '/dishes/batch',
                expect.objectContaining({ pickup_start_time: '17:00' })
            );

            vi.mocked(apiClient.patch).mockResolvedValueOnce({
                data: { dish_id: 'd1', remaining_quantity: 3, message: 'ok' },
            });
            await dishService.updateDishQuantity('d1', 3);
            expect(apiClient.patch).toHaveBeenCalledWith('/dishes/d1/quantity', {
                quantity: 3,
            });
        });
    });

    describe('mlService, preferenceService & orderService', () => {
        it('resolveAudioFilename chọn đúng đuôi tệp và parseDishNlp đóng gói FormData chính xác', async () => {
            expect(resolveAudioFilename('audio/mp4')).toBe('voice-quick-post.m4a');
            expect(resolveAudioFilename('audio/mpeg')).toBe('voice-quick-post.mp3');
            expect(resolveAudioFilename('audio/wav')).toBe('voice-quick-post.wav');
            expect(resolveAudioFilename('audio/webm;codecs=opus')).toBe(
                'voice-quick-post.webm'
            );

            vi.mocked(apiClient.post).mockResolvedValue({
                data: { pickup_start: '17:00:00', pickup_end: '20:00:00', items: [] },
            });

            const file = new File(['abc'], 'clip.mp3', { type: 'audio/mpeg' });
            await mlService.parseDishNlp({
                audioFile: file,
                rawText: '  Cơm sườn  ',
                currentServerTime: '16:45:00',
            });

            const [url, formArg, opts] = vi.mocked(apiClient.post).mock.calls[0];
            expect(url).toBe('/ml/parse-dish-nlp');
            expect(formArg).toBeInstanceOf(FormData);
            expect((formArg as FormData).get('raw_text')).toBe('Cơm sườn');
            expect((formArg as FormData).get('current_server_time')).toBe('16:45:00');
            expect(opts).toEqual({ timeout: 20000 });

            const blob = new Blob(['xyz'], { type: 'audio/wav' });
            await mlService.parseDishNlp({ audioBlob: blob });
            const [, blobForm] = vi.mocked(apiClient.post).mock.calls[1];
            expect((blobForm as FormData).get('audio_file')).toBeInstanceOf(File);
        });

        it('preferenceService gọi GET và PUT /users/me/preferences', async () => {
            vi.mocked(apiClient.get).mockResolvedValueOnce({ data: { id: 'p1' } });
            await preferenceService.getMyPreferences();
            expect(apiClient.get).toHaveBeenCalledWith('/users/me/preferences');

            vi.mocked(apiClient.put).mockResolvedValueOnce({ data: { id: 'p1' } });
            await preferenceService.updateMyPreferences({
                excluded_allergens: ['PEANUTS'],
                max_budget: null,
            });
            expect(apiClient.put).toHaveBeenCalledWith('/users/me/preferences', {
                excluded_allergens: ['PEANUTS'],
                max_budget: null,
            });
        });

        it('orderService gọi đầy đủ các endpoint tạo, hủy, danh sách, chi tiết, QR', async () => {
            vi.mocked(apiClient.post).mockResolvedValue({ data: { id: 'o1' } });
            await orderService.createRescueOrder({ dish_id: 'd1', quantity: 2 });
            expect(apiClient.post).toHaveBeenCalledWith('/orders', {
                dish_id: 'd1',
                quantity: 2,
                payment_method: 'COD',
            });

            vi.mocked(apiClient.patch).mockResolvedValueOnce({ data: { id: 'o1' } });
            await orderService.cancelOrder('o1');
            expect(apiClient.patch).toHaveBeenCalledWith('/orders/o1/cancel');

            vi.mocked(apiClient.get).mockResolvedValue({ data: [] });
            await orderService.getMyOrders('CONFIRMED');
            expect(apiClient.get).toHaveBeenCalledWith('/orders/me', {
                params: { status: 'CONFIRMED' },
            });
            await orderService.getStoreOrders('s1');
            expect(apiClient.get).toHaveBeenLastCalledWith('/orders/store/s1', {
                params: undefined,
            });
            await orderService.getOrderDetail('o1');
            expect(apiClient.get).toHaveBeenLastCalledWith('/orders/o1');

            await orderService.issueOrderQr('o1');
            expect(apiClient.post).toHaveBeenLastCalledWith('/orders/o1/qr');
            await orderService.verifyOrderQr('qr-secret');
            expect(apiClient.post).toHaveBeenLastCalledWith('/orders/verify-qr', {
                qr_token: 'qr-secret',
            });
        });
    });

    describe('recommendationService normalization', () => {
        it('chuẩn hóa cả schema baseline backend (items + extracted_filters) lẫn contract mở rộng (recommendations + results)', async () => {
            vi.mocked(apiClient.get).mockResolvedValueOnce({
                data: {
                    items: [
                        {
                            id: 'd1',
                            store_id: 's1',
                            store_name: 'Phở Hà Nội',
                            name: 'Phở bò',
                            category: 'NOODLES',
                            original_price: 50000,
                            current_price: 15000,
                            is_rule_discount_active: false,
                            distance_meters: 420,
                            score: 0.91,
                            breakdown: { proximity: 0.9 },
                            ai_justification: 'Giảm sâu -70%',
                        },
                    ],
                    total: 1,
                    is_fallback: true,
                },
            });

            const recRes = await recommendationService.getPersonalized({
                lat: 10.77,
                lng: 106.7,
            });
            expect(recRes.is_fallback).toBe(true);
            expect(recRes.recommendations[0]).toMatchObject({
                dish_id: 'd1',
                dish_name: 'Phở bò',
                discount_percent: 70,
                is_urgent_deal: true,
            });

            vi.mocked(apiClient.post).mockResolvedValueOnce({
                data: {
                    items: [
                        {
                            dish_id: 'd2',
                            store_id: 's2',
                            store_name: 'Bếp Chay',
                            dish_name: 'Bún chay',
                            category: 'VEGETARIAN',
                            original_price: 40000,
                            discounted_price: 20000,
                            discount_percent: 50,
                            is_urgent_deal: false,
                            distance_meters: 600,
                            score: 0.8,
                        },
                    ],
                    extracted_filters: {
                        max_price: 30000,
                        categories: ['VEGETARIAN'],
                        excluded_allergens: ['PEANUTS'],
                    },
                    is_fallback: false,
                },
            });

            const searchRes = await recommendationService.searchSemantic({
                query: 'Đồ chay',
                lat: 10.77,
                lng: 106.7,
                radius_km: 3,
            });
            expect(searchRes.total).toBe(1);
            expect(searchRes.parsed_intent.max_price).toBe(30000);
            expect(searchRes.results[0].dish_id).toBe('d2');
        });
    });
});
