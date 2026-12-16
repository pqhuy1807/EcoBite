import { describe, expect, it } from 'vitest';
import {
    ALLERGEN_SOURCE_META,
    EU_ALLERGEN_CODES,
    EU_ALLERGEN_KEYS,
    EU_ALLERGENS,
    expandAllergenToCanonicalCodes,
    getAllergenInfo,
    getAllergenSourceMeta,
    toCanonicalAllergenCode,
} from '@/lib/allergens';

describe('allergens catalog & normalization helpers', () => {
    it('chứa đủ 14 chất gây dị ứng chuẩn EU FIC khớp code và key', () => {
        expect(EU_ALLERGENS).toHaveLength(14);
        expect(EU_ALLERGEN_CODES).toContain('PEANUTS');
        expect(EU_ALLERGEN_CODES).toContain('LUPIN');
        expect(EU_ALLERGEN_KEYS).toContain('Peanuts (Đậu phộng)');
    });

    it('getAllergenSourceMeta trả về đúng metadata EXPLICIT vs INFERRED và fallback mặc định', () => {
        expect(getAllergenSourceMeta('EXPLICIT')).toEqual(
            ALLERGEN_SOURCE_META.EXPLICIT
        );
        expect(getAllergenSourceMeta('INFERRED')).toEqual(
            ALLERGEN_SOURCE_META.INFERRED
        );
        expect(getAllergenSourceMeta(undefined)).toEqual(
            ALLERGEN_SOURCE_META.INFERRED
        );
    });

    it('getAllergenInfo tra cứu chính xác theo code, key, nhãn VI/EN và alias đơn trị', () => {
        expect(getAllergenInfo('')).toBeUndefined();
        expect(getAllergenInfo('   ')).toBeUndefined();
        expect(getAllergenInfo('PEANUTS')?.code).toBe('PEANUTS');
        expect(getAllergenInfo('Peanuts (Đậu phộng)')?.code).toBe('PEANUTS');
        expect(getAllergenInfo('Đậu nành')?.code).toBe('SOYBEANS');
        expect(getAllergenInfo('Eggs')?.code).toBe('EGGS');
        expect(getAllergenInfo('lạc')?.code).toBe('PEANUTS');
        expect(getAllergenInfo('Hải sản')).toBeUndefined();
        expect(getAllergenInfo('Món không xác định')).toBeUndefined();
    });

    it('expandAllergenToCanonicalCodes chuẩn hóa tiếng Việt có/không dấu, ngoặc đơn kép và nhóm Hải sản', () => {
        expect(expandAllergenToCanonicalCodes('  ')).toEqual([]);
        expect(expandAllergenToCanonicalCodes('MILK')).toEqual(['MILK']);
        expect(expandAllergenToCanonicalCodes('đậu phộng')).toEqual(['PEANUTS']);
        expect(expandAllergenToCanonicalCodes('dau phong')).toEqual(['PEANUTS']);
        expect(expandAllergenToCanonicalCodes('Hải sản')).toEqual([
            'CRUSTACEANS',
            'MOLLUSCS',
            'FISH',
        ]);
        expect(expandAllergenToCanonicalCodes('Bánh có (Trứng/Mè)')).toEqual([
            'EGGS',
            'SESAME',
        ]);
        expect(
            expandAllergenToCanonicalCodes('Sốt chấm (nước mắm)')
        ).toEqual(['FISH']);
        expect(expandAllergenToCanonicalCodes('Kiwi')).toEqual(['KIWI']);
    });

    it('toCanonicalAllergenCode trả mã đại diện đầu tiên hoặc chuỗi rỗng', () => {
        expect(toCanonicalAllergenCode('tôm')).toBe('CRUSTACEANS');
        expect(toCanonicalAllergenCode('bột mì')).toBe('GLUTEN');
        expect(toCanonicalAllergenCode('  ')).toBe('');
    });
});
