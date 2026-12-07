'use client';

import { useEffect, useRef, useState } from 'react';
import { Camera, Loader2, Palette, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import { useTranslations } from 'next-intl';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { useDescribeError } from '@/lib/errors';
import { ACCEPTED_IMAGE_INPUT } from '@/lib/image-types';
import {
  useAnalyzeColorProfile,
  useColorProfile,
  useDeleteColorProfile,
  useUpdateColorProfile,
  type HairColor,
  type PaletteColor,
} from '@/lib/hooks/use-color-profile';

const SEASONS = [
  'light_spring',
  'warm_spring',
  'clear_spring',
  'light_summer',
  'cool_summer',
  'soft_summer',
  'soft_autumn',
  'warm_autumn',
  'deep_autumn',
  'deep_winter',
  'cool_winter',
  'clear_winter',
] as const;

const HAIR_COLORS: HairColor[] = [
  'black',
  'dark_brown',
  'brown',
  'light_brown',
  'blonde',
  'red',
  'gray',
  'white',
];

function Swatches({ colors, label }: { colors: PaletteColor[]; label: string }) {
  return (
    <div className="space-y-2">
      <Label className="text-muted-foreground">{label}</Label>
      <div className="grid grid-cols-4 gap-2 sm:grid-cols-8">
        {colors.map((color) => (
          <div key={color.hex} className="space-y-1">
            <div
              className="h-10 w-full rounded-md border"
              style={{ backgroundColor: color.hex }}
              title={color.hex}
            />
            <p className="truncate text-xs text-muted-foreground" title={color.name}>
              {color.name}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ColorProfileCard() {
  const t = useTranslations('settings');
  const describeError = useDescribeError();

  const { data, isLoading } = useColorProfile();
  const profile = data?.profile ?? null;
  const analyze = useAnalyzeColorProfile();
  const update = useUpdateColorProfile();
  const remove = useDeleteColorProfile();

  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [season, setSeason] = useState('');
  const [hair, setHair] = useState<string>('');
  const [enabled, setEnabled] = useState(true);

  useEffect(() => {
    setSeason(profile?.season ?? '');
    setHair(profile?.hair_color ?? '');
    setEnabled(profile?.enabled ?? true);
  }, [profile]);

  const dirty =
    profile !== null &&
    (season !== profile.season ||
      hair !== (profile.hair_color ?? '') ||
      enabled !== profile.enabled);

  const handleAnalyze = async () => {
    if (!file) return;
    try {
      await analyze.mutateAsync({ file, hairColor: hair || undefined });
      setFile(null);
      if (fileInput.current) fileInput.current.value = '';
      toast.success(t('colorProfile.saved'));
    } catch (error) {
      toast.error(describeError(error, t('colorProfile.errors.analyze')));
    }
  };

  const handleSave = async () => {
    try {
      await update.mutateAsync({
        season: season || undefined,
        hair_color: (hair || undefined) as HairColor | undefined,
        enabled,
      });
      toast.success(t('colorProfile.saved'));
    } catch (error) {
      toast.error(describeError(error, t('colorProfile.errors.save')));
    }
  };

  const handleRemove = async () => {
    if (!window.confirm(t('colorProfile.confirmRemove'))) return;
    try {
      await remove.mutateAsync();
      toast.success(t('colorProfile.removed'));
    } catch (error) {
      toast.error(describeError(error, t('colorProfile.errors.remove')));
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Palette className="h-5 w-5" />
          {t('colorProfile.title')}
        </CardTitle>
        <CardDescription>{t('colorProfile.description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {isLoading ? (
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
        ) : profile ? (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Badge>{profile.label}</Badge>
              <span className="text-sm text-muted-foreground">
                {t('colorProfile.detected', {
                  undertone: t(`colorProfile.undertones.${profile.undertone}`),
                  depth: t(`colorProfile.depths.${profile.depth}`),
                  contrast: t(`colorProfile.contrasts.${profile.contrast}`),
                })}
              </span>
              {profile.source === 'selfie' && (
                <Badge variant="outline">
                  {t('colorProfile.confidence', {
                    percent: Math.round(profile.confidence * 100),
                  })}
                </Badge>
              )}
            </div>

            <Swatches colors={profile.palette} label={t('colorProfile.palette')} />
            <Swatches colors={profile.avoid} label={t('colorProfile.avoid')} />

            <p className="text-xs text-muted-foreground">{t('colorProfile.manualHint')}</p>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label>{t('colorProfile.season')}</Label>
                <Select value={season} onValueChange={setSeason}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {SEASONS.map((value) => (
                      <SelectItem key={value} value={value}>
                        {t(`colorProfile.seasons.${value}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label>{t('colorProfile.hairColor')}</Label>
                <Select value={hair} onValueChange={setHair}>
                  <SelectTrigger>
                    <SelectValue placeholder={t('colorProfile.hairColor')} />
                  </SelectTrigger>
                  <SelectContent>
                    {HAIR_COLORS.map((value) => (
                      <SelectItem key={value} value={value}>
                        {t(`colorProfile.hairColors.${value}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <Label>{t('colorProfile.enabled')}</Label>
              <Switch checked={enabled} onCheckedChange={setEnabled} />
            </div>

            <div className="flex flex-wrap gap-2">
              <Button onClick={handleSave} disabled={!dirty || update.isPending} size="sm">
                {update.isPending ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <Save className="mr-2 h-4 w-4" />
                )}
                {t('colorProfile.save')}
              </Button>
              <Button
                onClick={handleRemove}
                disabled={remove.isPending}
                size="sm"
                variant="outline"
              >
                <Trash2 className="mr-2 h-4 w-4" />
                {t('colorProfile.remove')}
              </Button>
            </div>
          </>
        ) : (
          <p className="text-sm text-muted-foreground">{t('colorProfile.empty')}</p>
        )}

        <div className="space-y-3 border-t pt-4">
          <div className="space-y-1">
            <Label htmlFor="color-profile-selfie">{t('colorProfile.selfie')}</Label>
            <Input
              id="color-profile-selfie"
              ref={fileInput}
              type="file"
              accept={ACCEPTED_IMAGE_INPUT}
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
            <p className="text-xs text-muted-foreground">{t('colorProfile.selfieHint')}</p>
          </div>
          <Button onClick={handleAnalyze} disabled={!file || analyze.isPending} size="sm">
            {analyze.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Camera className="mr-2 h-4 w-4" />
            )}
            {analyze.isPending ? t('colorProfile.analyzing') : t('colorProfile.analyze')}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
