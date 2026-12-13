export interface EUAllergenInfo {
    code: string;
    key: string;
    viLabel: string;
    enLabel: string;
    examples: string;
}

/**
 * Danh mục 14 chất gây dị ứng chuẩn EU FIC (1169/2011),
 * khớp chính xác với mã chuẩn (`code`) và nhãn hiển thị (`key`) trong backend.
 */
export const EU_ALLERGENS: readonly EUAllergenInfo[] = [
    {
        code: 'PEANUTS',
        key: 'Peanuts (Đậu phộng)',
        viLabel: 'Đậu phộng (Lạc)',
        enLabel: 'Peanuts',
        examples: 'Lạc rang, bơ đậu phộng, sốt sa tế đậu phộng',
    },
    {
        code: 'SOYBEANS',
        key: 'Soybeans (Đậu nành)',
        viLabel: 'Đậu nành',
        enLabel: 'Soybeans',
        examples: 'Đậu hũ, nước tương, chao, sữa đậu nành',
    },
    {
        code: 'EGGS',
        key: 'Eggs (Trứng)',
        viLabel: 'Trứng',
        enLabel: 'Eggs',
        examples: 'Trứng gà/vịt, mayonnaise, bánh bông lan, chả trứng',
    },
    {
        code: 'MILK',
        key: 'Milk/Dairy (Sữa)',
        viLabel: 'Sữa & Chế phẩm sữa',
        enLabel: 'Milk/Dairy',
        examples: 'Sữa tươi, bơ, phô mai, kem tươi, sữa đặc',
    },
    {
        code: 'FISH',
        key: 'Fish (Cá/Nước mắm)',
        viLabel: 'Cá & Nước mắm',
        enLabel: 'Fish',
        examples: 'Cá các loại, chả cá, nước mắm, mắm cá',
    },
    {
        code: 'CRUSTACEANS',
        key: 'Crustaceans (Tôm/Cua)',
        viLabel: 'Tôm, Cua & Giáp xác',
        enLabel: 'Crustaceans',
        examples: 'Tôm, cua, ghẹ, tép, mắm tôm',
    },
    {
        code: 'MOLLUSCS',
        key: 'Molluscs (Nhuyễn thể: Nghêu/Sò/Ốc)',
        viLabel: 'Nghêu, Sò, Ốc & Nhuyễn thể',
        enLabel: 'Molluscs',
        examples: 'Nghêu, sò, ốc, mực, bạch tuộc, hàu, dầu hào',
    },
    {
        code: 'GLUTEN',
        key: 'Cereals containing gluten (Bột mì/Bánh mì)',
        viLabel: 'Ngũ cốc chứa Gluten',
        enLabel: 'Cereals containing gluten',
        examples: 'Bánh mì, mì sợi, bột mì, lúa mạch, bánh ngọt',
    },
    {
        code: 'TREE_NUTS',
        key: 'Tree nuts (Hạt cây: Điều, Hạnh nhân...)',
        viLabel: 'Hạt cây (Điều, Hạnh nhân...)',
        enLabel: 'Tree nuts',
        examples: 'Hạt điều, hạnh nhân, óc chó, hạt dẻ cười, mắc ca',
    },
    {
        code: 'SESAME',
        key: 'Sesame (Mè/Vừng)',
        viLabel: 'Mè / Vừng',
        enLabel: 'Sesame',
        examples: 'Mè rang, dầu mè, bánh mè, muối vừng',
    },
    {
        code: 'CELERY',
        key: 'Celery (Cần tây)',
        viLabel: 'Cần tây',
        enLabel: 'Celery',
        examples: 'Cần tây xào, nước hầm có cần tây, muối cần tây',
    },
    {
        code: 'MUSTARD',
        key: 'Mustard (Mù tạt)',
        viLabel: 'Mù tạt',
        enLabel: 'Mustard',
        examples: 'Sốt mù tạt vàng, mù tạt xanh, sốt trộn salad',
    },
    {
        code: 'SULPHITES',
        key: 'Sulphites (Chất bảo quản Sulfit)',
        viLabel: 'Chất bảo quản Sulfit',
        enLabel: 'Sulphites',
        examples: 'Trái cây sấy, rượu vang, giấm lên men, đồ hộp',
    },
    {
        code: 'LUPIN',
        key: 'Lupin (Đậu Lupin)',
        viLabel: 'Đậu Lupin',
        enLabel: 'Lupin',
        examples: 'Bột đậu Lupin trong một số loại bánh nướng',
    },
] as const;

export const EU_ALLERGEN_CODES: string[] = EU_ALLERGENS.map((item) => item.code);
export const EU_ALLERGEN_KEYS: string[] = EU_ALLERGENS.map((item) => item.key);

export const AI_ALLERGEN_NON_MEDICAL_DISCLAIMER =
    'Lưu ý: Cảnh báo dị ứng do AI suy luận chỉ mang tính hỗ trợ tham khảo, không thay thế tư vấn y tế hoặc xác nhận thành phần trực tiếp từ cửa hàng.';

export interface AllergenSourceMeta {
    source: 'EXPLICIT' | 'INFERRED';
    label: string;
    badgeVariant: 'danger' | 'warning';
    description: string;
}

export const ALLERGEN_SOURCE_META: Record<'EXPLICIT' | 'INFERRED', AllergenSourceMeta> = {
    EXPLICIT: {
        source: 'EXPLICIT',
        label: 'Chủ quán báo',
        badgeVariant: 'danger',
        description:
            'Thành phần gây dị ứng được chủ quán nêu trực tiếp hoặc khai báo trong thực đơn gốc.',
    },
    INFERRED: {
        source: 'INFERRED',
        label: 'AI suy luận',
        badgeVariant: 'warning',
        description:
            'AI suy luận từ tên món hoặc món ăn kèm. Vui lòng kiểm tra lại và xác nhận trước khi mở bán.',
    },
};

export function getAllergenSourceMeta(source?: string): AllergenSourceMeta {
    if (source === 'EXPLICIT') {
        return ALLERGEN_SOURCE_META.EXPLICIT;
    }
    return ALLERGEN_SOURCE_META.INFERRED;
}

function foldVietnamese(value: string): string {
    return value
        .trim()
        .toLowerCase()
        .replace(/đ/g, 'd')
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .replace(/\s+/g, ' ');
}

const ALLERGEN_ALIASES: Readonly<Record<string, readonly string[]>> = {
    'dau phong': ['PEANUTS'],
    peanut: ['PEANUTS'],
    peanuts: ['PEANUTS'],
    lac: ['PEANUTS'],
    'dau nanh': ['SOYBEANS'],
    soy: ['SOYBEANS'],
    soybean: ['SOYBEANS'],
    soybeans: ['SOYBEANS'],
    trung: ['EGGS'],
    egg: ['EGGS'],
    eggs: ['EGGS'],
    sua: ['MILK'],
    milk: ['MILK'],
    dairy: ['MILK'],
    'milk/dairy': ['MILK'],
    'milk (sua)': ['MILK'],
    ca: ['FISH'],
    fish: ['FISH'],
    'nuoc mam': ['FISH'],
    'ca/nuoc mam': ['FISH'],
    tom: ['CRUSTACEANS'],
    cua: ['CRUSTACEANS'],
    'tom/cua': ['CRUSTACEANS'],
    crustacean: ['CRUSTACEANS'],
    crustaceans: ['CRUSTACEANS'],
    'nhuyen the': ['MOLLUSCS'],
    mollusc: ['MOLLUSCS'],
    molluscs: ['MOLLUSCS'],
    'hai san': ['CRUSTACEANS', 'MOLLUSCS', 'FISH'],
    seafood: ['CRUSTACEANS', 'MOLLUSCS', 'FISH'],
    'thuy san': ['CRUSTACEANS', 'MOLLUSCS', 'FISH'],
    gluten: ['GLUTEN'],
    'bot mi': ['GLUTEN'],
    'banh mi': ['GLUTEN'],
    'hat cay': ['TREE_NUTS'],
    'tree nut': ['TREE_NUTS'],
    'tree nuts': ['TREE_NUTS'],
    me: ['SESAME'],
    vung: ['SESAME'],
    sesame: ['SESAME'],
    'me/vung': ['SESAME'],
    'can tay': ['CELERY'],
    celery: ['CELERY'],
    'mu tat': ['MUSTARD'],
    mustard: ['MUSTARD'],
    sulfit: ['SULPHITES'],
    sulfite: ['SULPHITES'],
    sulphite: ['SULPHITES'],
    sulphites: ['SULPHITES'],
    lupin: ['LUPIN'],
    'dau lupin': ['LUPIN'],
};

export function getAllergenInfo(allergenKey: string): EUAllergenInfo | undefined {
    const normalized = allergenKey.trim().toLowerCase();
    if (!normalized) return undefined;
    const direct = EU_ALLERGENS.find(
        (item) =>
            item.code.toLowerCase() === normalized ||
            item.key.toLowerCase() === normalized ||
            item.viLabel.toLowerCase() === normalized ||
            item.enLabel.toLowerCase() === normalized
    );
    if (direct) return direct;

    const expanded = expandAllergenToCanonicalCodes(allergenKey);
    if (expanded.length === 1) {
        return EU_ALLERGENS.find((item) => item.code === expanded[0]);
    }
    return undefined;
}

export function expandAllergenToCanonicalCodes(raw: string): string[] {
    const trimmed = raw.trim();
    if (!trimmed) return [];
    const lower = trimmed.toLowerCase();
    const direct = EU_ALLERGENS.find(
        (item) =>
            item.code.toLowerCase() === lower ||
            item.key.toLowerCase() === lower ||
            item.viLabel.toLowerCase() === lower ||
            item.enLabel.toLowerCase() === lower
    );
    if (direct) return [direct.code];

    const folded = foldVietnamese(trimmed);
    if (ALLERGEN_ALIASES[folded]) {
        return [...ALLERGEN_ALIASES[folded]];
    }

    if (folded.includes('(') && folded.includes(')')) {
        const openIdx = folded.indexOf('(');
        const closeIdx = folded.lastIndexOf(')');
        const parts = [
            folded.slice(0, openIdx).trim(),
            folded.slice(openIdx + 1, closeIdx).trim(),
            folded.slice(closeIdx + 1).trim(),
        ].filter(Boolean);

        const matched = new Set<string>();
        for (const part of parts) {
            if (ALLERGEN_ALIASES[part]) {
                ALLERGEN_ALIASES[part].forEach((code) => matched.add(code));
            }
            for (const sub of part.replace(/,/g, '/').split('/')) {
                const cleaned = sub.trim();
                if (cleaned && ALLERGEN_ALIASES[cleaned]) {
                    ALLERGEN_ALIASES[cleaned].forEach((code) => matched.add(code));
                }
            }
        }
        if (matched.size > 0) {
            return Array.from(matched);
        }
    }

    return [trimmed.toUpperCase()];
}

export function toCanonicalAllergenCode(raw: string): string {
    const expanded = expandAllergenToCanonicalCodes(raw);
    return expanded[0] ?? raw.trim().toUpperCase();
}
