import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ColorProfileCard } from '@/components/color-profile-card'
import type { ColorProfile } from '@/lib/hooks/use-color-profile'

const state = vi.hoisted(() => ({
  profile: null as ColorProfile | null,
  update: vi.fn(),
  remove: vi.fn(),
  analyze: vi.fn(),
}))

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

vi.mock('@/lib/hooks/use-color-profile', () => ({
  useColorProfile: () => ({ data: { profile: state.profile }, isLoading: false }),
  useUpdateColorProfile: () => ({ mutateAsync: state.update, isPending: false }),
  useDeleteColorProfile: () => ({ mutateAsync: state.remove, isPending: false }),
  useAnalyzeColorProfile: () => ({ mutateAsync: state.analyze, isPending: false }),
}))

const PROFILE: ColorProfile = {
  undertone: 'warm',
  depth: 'deep',
  contrast: 'medium',
  season: 'deep_autumn',
  source: 'selfie',
  confidence: 0.72,
  hair_color: 'black',
  enabled: true,
  analyzed_at: '2026-12-07T10:00:00+00:00',
  label: 'Deep Autumn',
  description: 'Rich warm colours',
  palette: [
    { name: 'chocolate', hex: '#3E2723' },
    { name: 'olive', hex: '#556B2F' },
  ],
  avoid: [{ name: 'icy pink', hex: '#F8D7E3' }],
  families: ['brown'],
  avoid_families: ['pink'],
}

describe('ColorProfileCard', () => {
  beforeEach(() => {
    state.profile = null
    state.update.mockReset().mockResolvedValue({})
    state.remove.mockReset().mockResolvedValue(undefined)
    state.analyze.mockReset().mockResolvedValue({})
  })

  it('invites a selfie when no profile is stored yet', () => {
    render(<ColorProfileCard />)

    expect(screen.getByText('colorProfile.empty')).toBeTruthy()
    expect(screen.getByText('colorProfile.selfieHint')).toBeTruthy()
    expect(screen.queryByText('colorProfile.palette')).toBeNull()
  })

  it('shows the season, the palette and the colours to avoid', () => {
    state.profile = PROFILE
    render(<ColorProfileCard />)

    expect(screen.getByText('Deep Autumn')).toBeTruthy()
    expect(screen.getByText('chocolate')).toBeTruthy()
    expect(screen.getByText('olive')).toBeTruthy()
    expect(screen.getByText('icy pink')).toBeTruthy()
    expect(screen.getByText('colorProfile.palette')).toBeTruthy()
    expect(screen.getByText('colorProfile.avoid')).toBeTruthy()
  })

  it('spells out the axes it read from the photo', () => {
    state.profile = PROFILE
    render(<ColorProfileCard />)

    expect(screen.getByText('colorProfile.detected')).toBeTruthy()
    expect(screen.getByText('colorProfile.confidence')).toBeTruthy()
  })

  it('does not claim a confidence for a manually picked season', () => {
    state.profile = { ...PROFILE, source: 'manual', confidence: 0 }
    render(<ColorProfileCard />)

    expect(screen.queryByText('colorProfile.confidence')).toBeNull()
  })

  it('only enables save after something changed', () => {
    state.profile = PROFILE
    render(<ColorProfileCard />)

    expect(screen.getByRole('button', { name: 'colorProfile.save' })).toBeDisabled()
    fireEvent.click(screen.getByRole('switch'))
    expect(screen.getByRole('button', { name: 'colorProfile.save' })).toBeEnabled()
  })

  it('saves the enable toggle', async () => {
    state.profile = PROFILE
    render(<ColorProfileCard />)

    fireEvent.click(screen.getByRole('switch'))
    fireEvent.click(screen.getByRole('button', { name: 'colorProfile.save' }))

    await waitFor(() => expect(state.update).toHaveBeenCalledTimes(1))
    expect(state.update.mock.calls[0][0]).toEqual({
      season: 'deep_autumn',
      hair_color: 'black',
      enabled: false,
    })
  })

  it('asks before removing the profile', async () => {
    state.profile = PROFILE
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false)
    render(<ColorProfileCard />)

    fireEvent.click(screen.getByRole('button', { name: 'colorProfile.remove' }))
    expect(confirm).toHaveBeenCalled()
    expect(state.remove).not.toHaveBeenCalled()

    confirm.mockReturnValueOnce(true)
    fireEvent.click(screen.getByRole('button', { name: 'colorProfile.remove' }))
    await waitFor(() => expect(state.remove).toHaveBeenCalledTimes(1))
    confirm.mockRestore()
  })

  it('sends the chosen selfie for analysis', async () => {
    render(<ColorProfileCard />)

    const file = new File(['fake'], 'selfie.jpg', { type: 'image/jpeg' })
    fireEvent.change(screen.getByLabelText('colorProfile.selfie'), {
      target: { files: [file] },
    })
    fireEvent.click(screen.getByRole('button', { name: 'colorProfile.analyze' }))

    await waitFor(() => expect(state.analyze).toHaveBeenCalledWith({ file, hairColor: undefined }))
  })
})
