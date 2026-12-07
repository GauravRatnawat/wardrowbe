'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import {
  API_BASE_PATH,
  api,
  apiErrorFromBody,
  getAccessToken,
  networkErrorNow,
} from '@/lib/api';
import { queryKeys } from '@/lib/hooks/query-keys';
import { applySessionToken, useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';

export interface PaletteColor {
  name: string;
  hex: string;
}

export type Undertone = 'warm' | 'cool' | 'neutral';
export type ColorDepth = 'fair' | 'light' | 'medium' | 'tan' | 'deep';
export type ColorContrast = 'low' | 'medium' | 'high';
export type HairColor =
  | 'black'
  | 'dark_brown'
  | 'brown'
  | 'light_brown'
  | 'blonde'
  | 'red'
  | 'gray'
  | 'white';

export interface ColorProfile {
  undertone: Undertone;
  depth: ColorDepth;
  contrast: ColorContrast;
  season: string;
  source: 'selfie' | 'manual';
  confidence: number;
  hair_color: string | null;
  enabled: boolean;
  analyzed_at: string | null;
  label: string;
  description: string;
  palette: PaletteColor[];
  avoid: PaletteColor[];
  families: string[];
  avoid_families: string[];
}

interface ColorProfileEnvelope {
  profile: ColorProfile | null;
}

export interface ColorProfileUpdate {
  season?: string;
  undertone?: Undertone;
  depth?: ColorDepth;
  contrast?: ColorContrast;
  hair_color?: HairColor;
  enabled?: boolean;
}

export function useColorProfile() {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: queryKeys.colorProfile,
    queryFn: () => api.get<ColorProfileEnvelope>('/users/me/color-profile'),
    enabled: status !== 'loading',
  });
}

export function useAnalyzeColorProfile() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async ({ file, hairColor }: { file: File; hairColor?: string }) => {
      const formData = new FormData();
      formData.append('image', file);
      if (hairColor) formData.append('hair_color', hairColor);

      const token = session?.accessToken || getAccessToken();
      const headers: Record<string, string> = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;

      let response: Response;
      try {
        response = await fetch(`${API_BASE_PATH}/users/me/color-profile/analyze`, {
          method: 'POST',
          body: formData,
          credentials: 'include',
          headers,
        });
      } catch {
        throw networkErrorNow();
      }

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw apiErrorFromBody(response.status, data);
      }
      return (await response.json()) as ColorProfileEnvelope;
    },
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.colorProfile, data);
    },
  });
}

export function useUpdateColorProfile() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (data: ColorProfileUpdate) => {
      applySessionToken(session);
      return api.patch<ColorProfileEnvelope>('/users/me/color-profile', data);
    },
    onSuccess: (data) => {
      queryClient.setQueryData(queryKeys.colorProfile, data);
    },
  });
}

export function useDeleteColorProfile() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async () => {
      applySessionToken(session);
      await api.delete('/users/me/color-profile');
    },
    onSuccess: () => {
      queryClient.setQueryData(queryKeys.colorProfile, { profile: null });
    },
  });
}
