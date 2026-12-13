'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactNode, useEffect, useState } from 'react';

export default function QueryProvider({ children }: { children: ReactNode }) {
    const [queryClient] = useState(
        () =>
            new QueryClient({
                defaultOptions: {
                    queries: {
                        staleTime: 30 * 1000,
                        retry: 1,
                        refetchOnWindowFocus: false,
                    },
                },
            })
    );

    useEffect(() => {
        const handleAuthChange = () => {
            queryClient.clear();
        };
        const handleStorage = (event: StorageEvent) => {
            if (
                !event.key ||
                event.key === 'access_token' ||
                event.key === 'refresh_token' ||
                event.key === 'user'
            ) {
                queryClient.clear();
            }
        };

        window.addEventListener('ecobite-auth-change', handleAuthChange);
        window.addEventListener('storage', handleStorage);
        return () => {
            window.removeEventListener('ecobite-auth-change', handleAuthChange);
            window.removeEventListener('storage', handleStorage);
        };
    }, [queryClient]);

    return (
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
}
