'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

interface AuthGuardProps {
    children: React.ReactNode;
    allowedRoles?: string[];
}

function clearStaleAuth(): void {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
}

export function AuthGuard({ children, allowedRoles }: AuthGuardProps) {
    const router = useRouter();
    const [isAuthorized, setIsAuthorized] = useState(false);

    const rolesKey = allowedRoles ? allowedRoles.join(',') : '';

    useEffect(() => {
        const normalizedAllowedRoles = rolesKey
            ? rolesKey
                  .split(',')
                  .map((role) => role.trim().toUpperCase())
                  .filter(Boolean)
            : [];

        const checkAuthorization = () => {
            const token = localStorage.getItem('access_token');
            const rawUser = localStorage.getItem('user');

            if (!token) {
                setIsAuthorized(false);
                router.replace('/login');
                return;
            }

            if (normalizedAllowedRoles.length > 0) {
                if (!rawUser) {
                    clearStaleAuth();
                    setIsAuthorized(false);
                    router.replace('/login');
                    return;
                }

                try {
                    const user = JSON.parse(rawUser) as { role?: unknown } | null;
                    const normalizedRole =
                        user && user.role !== undefined && user.role !== null
                            ? String(user.role).trim().toUpperCase()
                            : '';

                    if (!normalizedRole) {
                        clearStaleAuth();
                        setIsAuthorized(false);
                        router.replace('/login');
                        return;
                    }

                    if (!normalizedAllowedRoles.includes(normalizedRole)) {
                        setIsAuthorized(false);
                        router.replace('/');
                        return;
                    }
                } catch {
                    clearStaleAuth();
                    setIsAuthorized(false);
                    router.replace('/login');
                    return;
                }
            }

            setIsAuthorized(true);
        };

        checkAuthorization();
        window.addEventListener('ecobite-auth-change', checkAuthorization);
        window.addEventListener('storage', checkAuthorization);
        return () => {
            window.removeEventListener('ecobite-auth-change', checkAuthorization);
            window.removeEventListener('storage', checkAuthorization);
        };
    }, [router, rolesKey]);

    if (!isAuthorized) {
        return (
            <div className="flex min-h-screen items-center justify-center p-4 text-sm text-gray-500">
                Đang kiểm tra quyền truy cập...
            </div>
        );
    }

    return <>{children}</>;
}
