import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
    return twMerge(clsx(inputs));
}

export function formatVND(amount: number | string): string {
    const numeric = typeof amount === 'string' ? Number(amount) : amount;
    if (Number.isNaN(numeric)) return '0 ₫';
    return new Intl.NumberFormat('vi-VN', {
        style: 'currency',
        currency: 'VND',
        maximumFractionDigits: 0,
    }).format(numeric);
}

export function formatDistance(meters: number): string {
    if (meters < 1000) {
        return `${Math.round(meters)} m`;
    }
    return `${(meters / 1000).toFixed(1)} km`;
}

export function formatDateTime(iso: string): string {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return iso;
    return date.toLocaleString('vi-VN', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
    });
}

export function isSafeHttpUrl(url: string | null | undefined): boolean {
    if (!url) return false;
    const trimmed = url.trim();
    if (!trimmed) return false;
    try {
        const parsed = new URL(trimmed);
        return parsed.protocol === 'http:' || parsed.protocol === 'https:';
    } catch {
        return false;
    }
}

export interface PickupWindowState {
    pickupStartTime?: string;
    pickupEndTime?: string;
    isBeforePickupStart: boolean;
    countdownSeconds: number;
}

export function parsePickupWindowState(
    pickupWindow: string | null | undefined,
    now: Date = new Date()
): PickupWindowState {
    if (!pickupWindow) {
        return { isBeforePickupStart: false, countdownSeconds: 3600 };
    }
    const matches = pickupWindow.match(/(\d{1,2}):(\d{2})/g);
    if (!matches || matches.length === 0) {
        return { isBeforePickupStart: false, countdownSeconds: 3600 };
    }

    const padTime = (raw: string): string => {
        const [h, m] = raw.split(':');
        return `${h.padStart(2, '0')}:${m.padStart(2, '0')}`;
    };

    const startRaw = matches.length >= 2 ? matches[0] : undefined;
    const endRaw = matches[matches.length - 1];
    const pickupStartTime = startRaw ? padTime(startRaw) : undefined;
    const pickupEndTime = padTime(endRaw);

    const parseMinutes = (hhmm: string): number | null => {
        const [h, m] = hhmm.split(':').map(Number);
        if (Number.isNaN(h) || Number.isNaN(m)) return null;
        return h * 60 + m;
    };

    const endMins = parseMinutes(pickupEndTime);
    if (endMins === null) {
        return {
            pickupStartTime,
            pickupEndTime,
            isBeforePickupStart: false,
            countdownSeconds: 3600,
        };
    }

    const nowMins = now.getHours() * 60 + now.getMinutes();
    const startMins = pickupStartTime ? parseMinutes(pickupStartTime) : null;

    let isBeforePickupStart = false;
    if (startMins !== null && startMins !== endMins) {
        if (startMins < endMins) {
            isBeforePickupStart = nowMins < startMins;
        } else {
            // Overnight pickup window (e.g., 22:00 - 02:00)
            isBeforePickupStart = nowMins >= endMins && nowMins < startMins;
        }
    }

    const targetMins = isBeforePickupStart && startMins !== null ? startMins : endMins;
    const target = new Date(now);
    target.setHours(Math.floor(targetMins / 60), targetMins % 60, 0, 0);
    if (target.getTime() <= now.getTime()) {
        target.setDate(target.getDate() + 1);
    }
    const diff = Math.max(60, Math.floor((target.getTime() - now.getTime()) / 1000));

    return {
        pickupStartTime,
        pickupEndTime,
        isBeforePickupStart,
        countdownSeconds: diff,
    };
}
