export interface EUAllergenInfo {
    key: string;
    viLabel: string;
    enLabel: string;
    examples: string;
}

/**
 * Danh mục 14 chất gây dị ứng chuẩn EU FIC (1169/2011),
 * khớp chính xác từng ký tự với `backend/app/schemas/nlp.py::EUAllergen`.
 */
export const EU_ALLERGENS: readonly EUAllergenInfo[] = [
    {
        key: 'Peanuts (Đậu phộng)',
        viLabel: 'Đậu phộng (Lạc)',
        enLabel: 'Peanuts',
        examples: 'Lạc rang, bơ đậu phộng, sốt sa tế đậu phộng',
    },
    {
        key: 'Soybeans (Đậu nành)',
        viLabel: 'Đậu nành',
        enLabel: 'Soybeans',
        examples: 'Đậu hũ, nước tương, chao, sữa đậu nành',
    },
    {
        key: 'Eggs (Trứng)',
        viLabel: 'Trứng',
        enLabel: 'Eggs',
        examples: 'Trứng gà/vịt, mayonnaise, bánh bông lan, chả trứng',
    },
    {
        key: 'Milk/Dairy (Sữa)',
        viLabel: 'Sữa & Chế phẩm sữa',
        enLabel: 'Milk/Dairy',
        examples: 'Sữa tươi, bơ, phô mai, kem tươi, sữa đặc',
    },
    {
        key: 'Fish (Cá/Nước mắm)',
        viLabel: 'Cá & Nước mắm',
        enLabel: 'Fish',
        examples: 'Cá các loại, chả cá, nước mắm, mắm cá',
    },
    {
        key: 'Crustaceans (Tôm/Cua)',
        viLabel: 'Tôm, Cua & Giáp xác',
        enLabel: 'Crustaceans',
        examples: 'Tôm, cua, ghẹ, tép, mắm tôm',
    },
    {
        key: 'Molluscs (Nhuyễn thể: Nghêu/Sò/Ốc)',
        viLabel: 'Nghêu, Sò, Ốc & Nhuyễn thể',
        enLabel: 'Molluscs',
        examples: 'Nghêu, sò, ốc, mực, bạch tuộc, hàu, dầu hào',
    },
    {
        key: 'Cereals containing gluten (Bột mì/Bánh mì)',
        viLabel: 'Ngũ cốc chứa Gluten',
        enLabel: 'Cereals containing gluten',
        examples: 'Bánh mì, mì sợi, bột mì, lúa mạch, bánh ngọt',
    },
    {
        key: 'Tree nuts (Hạt cây: Điều, Hạnh nhân...)',
        viLabel: 'Hạt cây (Điều, Hạnh nhân...)',
        enLabel: 'Tree nuts',
        examples: 'Hạt điều, hạnh nhân, óc chó, hạt dẻ cười, mắc ca',
    },
    {
        key: 'Sesame (Mè/Vừng)',
        viLabel: 'Mè / Vừng',
        enLabel: 'Sesame',
        examples: 'Mè rang, dầu mè, bánh mè, muối vừng',
    },
    {
        key: 'Celery (Cần tây)',
        viLabel: 'Cần tây',
        enLabel: 'Celery',
        examples: 'Cần tây xào, nước hầm có cần tây, muối cần tây',
    },
    {
        key: 'Mustard (Mù tạt)',
        viLabel: 'Mù tạt',
        enLabel: 'Mustard',
        examples: 'Sốt mù tạt vàng, mù tạt xanh, sốt trộn salad',
    },
    {
        key: 'Sulphites (Chất bảo quản Sulfit)',
        viLabel: 'Chất bảo quản Sulfit',
        enLabel: 'Sulphites',
        examples: 'Trái cây sấy, rượu vang, giấm lên men, đồ hộp',
    },
    {
        key: 'Lupin (Đậu Lupin)',
        viLabel: 'Đậu Lupin',
        enLabel: 'Lupin',
        examples: 'Bột đậu Lupin trong một số loại bánh nướng',
    },
] as const;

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

export function getAllergenInfo(allergenKey: string): EUAllergenInfo | undefined {
    const normalized = allergenKey.trim().toLowerCase();
    return EU_ALLERGENS.find(
        (item) =>
            item.key.toLowerCase() === normalized ||
            item.viLabel.toLowerCase() === normalized ||
            item.enLabel.toLowerCase() === normalized
    );
}
