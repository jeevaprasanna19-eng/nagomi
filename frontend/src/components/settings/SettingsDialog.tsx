import React, { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, LogOut, Palette, Sliders, User as UserIcon } from 'lucide-react'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { ApiError, authApi, settingsApi } from '@/services/api'
import { evaluatePasswordStrength } from '@/pages/RegisterPage'
import type { User, UserPreferences, UserSettings } from '@/types'

interface SettingsDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  user: User
  settings: UserSettings | null
  onUserUpdated: (user: User) => void
  onSettingsUpdated: (settings: UserSettings) => void
  onOpenMemories: () => void
  onLogout: () => void
}

const OFFICIAL_SWATCHES = [
  { name: 'Primary Brown', hex: '#593A2B', role: 'Sidebar, navigation & primary actions' },
  { name: 'Secondary Cream', hex: '#F5EBDD', role: 'Page backgrounds & cards' },
  { name: 'Accent Red Wine', hex: '#722F37', role: 'Active navigation & highlights' },
  { name: 'Dark Espresso', hex: '#30251F', role: 'Headings, body text & icons' },
  { name: 'Warm White', hex: '#FFFCF7', role: 'Chat surfaces & input areas' },
]

export function SettingsDialog({
  open,
  onOpenChange,
  user,
  settings,
  onUserUpdated,
  onSettingsUpdated,
  onOpenMemories,
  onLogout,
}: SettingsDialogProps) {
  const [fullName, setFullName] = useState(user.full_name)
  const [profileStatus, setProfileStatus] = useState<string | null>(null)
  const [profileError, setProfileError] = useState<string | null>(null)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordStatus, setPasswordStatus] = useState<string | null>(null)
  const [passwordError, setPasswordError] = useState<string | null>(null)

  const [prefs, setPrefs] = useState<UserPreferences>(
    settings?.preferences ?? {
      preferred_language: 'English',
      response_style: 'balanced',
      context_window_budget: 16000,
      recent_messages_limit: 12,
      enable_memory: true,
      enable_auto_summary: true,
      enable_thinking: false,
    }
  )
  const [prefsStatus, setPrefsStatus] = useState<string | null>(null)

  useEffect(() => {
    setFullName(user.full_name)
  }, [user.full_name])

  useEffect(() => {
    if (settings?.preferences) {
      setPrefs(settings.preferences)
    }
  }, [settings])

  const handleSaveName = async (e: React.FormEvent) => {
    e.preventDefault()
    setProfileStatus(null)
    setProfileError(null)
    try {
      const updated = await authApi.updateProfile(fullName.trim())
      onUserUpdated(updated)
      setProfileStatus('Profile updated successfully.')
    } catch (err) {
      setProfileError(err instanceof ApiError ? err.detail : 'Failed to update name.')
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setPasswordStatus(null)
    setPasswordError(null)
    if (evaluatePasswordStrength(newPassword).score < 5) {
      setPasswordError('New password must meet all complexity requirements.')
      return
    }
    if (newPassword !== confirmPassword) {
      setPasswordError('New passwords do not match.')
      return
    }
    try {
      const res = await authApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
        confirm_password: confirmPassword,
      })
      setPasswordStatus(res.message)
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
    } catch (err) {
      setPasswordError(err instanceof ApiError ? err.detail : 'Unable to change password.')
    }
  }

  const handleSavePreferences = async () => {
    setPrefsStatus(null)
    const updated = await settingsApi.update({
      theme: 'nagomi-default',
      preferences: prefs,
    })
    onSettingsUpdated(updated)
    setPrefsStatus('AI & context preferences saved.')
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[86vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Account &amp; Platform Settings</DialogTitle>
          <DialogDescription>
            Manage your NAGOMI profile, context engineering preferences, memory, and official appearance.
          </DialogDescription>
        </DialogHeader>

        <Tabs defaultValue="profile" className="w-full">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="profile" className="gap-1.5 text-xs sm:text-sm">
              <UserIcon className="h-3.5 w-3.5" />
              Profile
            </TabsTrigger>
            <TabsTrigger value="context" className="gap-1.5 text-xs sm:text-sm">
              <Sliders className="h-3.5 w-3.5" />
              AI &amp; Context
            </TabsTrigger>
            <TabsTrigger value="appearance" className="gap-1.5 text-xs sm:text-sm">
              <Palette className="h-3.5 w-3.5" />
              Appearance
            </TabsTrigger>
          </TabsList>

          {/* Profile & Security Tab */}
          <TabsContent value="profile" className="space-y-5">
            <form onSubmit={handleSaveName} className="space-y-3 rounded-xl bg-[#F5EBDD]/70 p-4">
              <h4 className="text-sm font-semibold text-[#30251F]">Account Information</h4>
              {profileError && (
                <p className="flex items-center gap-1.5 text-xs text-[#722F37]">
                  <AlertCircle className="h-3.5 w-3.5" /> {profileError}
                </p>
              )}
              {profileStatus && (
                <p className="flex items-center gap-1.5 text-xs text-[#593A2B]">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#722F37]" /> {profileStatus}
                </p>
              )}
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <Label htmlFor="settings-name">Full name</Label>
                  <Input
                    id="settings-name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="settings-email">Email</Label>
                  <Input id="settings-email" value={user.email} disabled />
                </div>
              </div>
              <div className="flex items-center justify-between pt-1">
                <span className="text-xs text-[#30251F]/65">
                  Member since {new Date(user.created_at).toLocaleDateString()}
                </span>
                <Button type="submit" size="sm">
                  Update Name
                </Button>
              </div>
            </form>

            <form
              onSubmit={handleChangePassword}
              className="space-y-3 rounded-xl border border-[#593A2B]/15 p-4"
            >
              <h4 className="text-sm font-semibold text-[#30251F]">Change Password</h4>
              {passwordError && (
                <p className="flex items-center gap-1.5 text-xs text-[#722F37]">
                  <AlertCircle className="h-3.5 w-3.5" /> {passwordError}
                </p>
              )}
              {passwordStatus && (
                <p className="flex items-center gap-1.5 text-xs text-[#593A2B]">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#722F37]" /> {passwordStatus}
                </p>
              )}
              <div className="space-y-2">
                <Input
                  type="password"
                  placeholder="Current password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
                <Input
                  type="password"
                  placeholder="New strong password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
                <Input
                  type="password"
                  placeholder="Confirm new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              <Button type="submit" size="sm" variant="outline">
                Change Password
              </Button>
            </form>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  onOpenChange(false)
                  onOpenMemories()
                }}
              >
                Manage Saved Memories
              </Button>
              <Button type="button" variant="accent" onClick={onLogout}>
                <LogOut className="h-4 w-4" />
                Sign out
              </Button>
            </div>
          </TabsContent>

          {/* Context Engineering & AI Preferences Tab */}
          <TabsContent value="context" className="space-y-4">
            {prefsStatus && (
              <p className="flex items-center gap-1.5 rounded-lg bg-[#F5EBDD] px-3 py-2 text-xs text-[#593A2B]">
                <CheckCircle2 className="h-3.5 w-3.5 text-[#722F37]" /> {prefsStatus}
              </p>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-language">Preferred language</Label>
                <Input
                  id="pref-language"
                  value={prefs.preferred_language}
                  onChange={(e) =>
                    setPrefs({ ...prefs, preferred_language: e.target.value })
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-style">Response style</Label>
                <select
                  id="pref-style"
                  value={prefs.response_style}
                  onChange={(e) =>
                    setPrefs({
                      ...prefs,
                      response_style: e.target.value as UserPreferences['response_style'],
                    })
                  }
                  className="flex h-10 w-full rounded-lg border border-[#593A2B]/25 bg-[#FFFCF7] px-3 text-sm text-[#30251F]"
                >
                  <option value="balanced">Balanced</option>
                  <option value="concise">Concise</option>
                  <option value="detailed">Detailed</option>
                  <option value="technical">Technical</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-budget">Context token budget</Label>
                <Input
                  id="pref-budget"
                  type="number"
                  min={2000}
                  max={128000}
                  step={1000}
                  value={prefs.context_window_budget}
                  onChange={(e) =>
                    setPrefs({
                      ...prefs,
                      context_window_budget: Number(e.target.value) || 16000,
                    })
                  }
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-recent">Recent messages limit</Label>
                <Input
                  id="pref-recent"
                  type="number"
                  min={2}
                  max={50}
                  value={prefs.recent_messages_limit}
                  onChange={(e) =>
                    setPrefs({
                      ...prefs,
                      recent_messages_limit: Number(e.target.value) || 12,
                    })
                  }
                />
              </div>
            </div>

            <div className="space-y-3 rounded-xl bg-[#F5EBDD]/70 p-4">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-[#30251F]">Use approved memories</p>
                  <p className="text-xs text-[#30251F]/65">
                    Retrieve relevant approved memories when assembling Nemotron context.
                  </p>
                </div>
                <Switch
                  checked={prefs.enable_memory}
                  onCheckedChange={(checked) =>
                    setPrefs({ ...prefs, enable_memory: checked })
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-[#30251F]">
                    Automatic conversation summarization
                  </p>
                  <p className="text-xs text-[#30251F]/65">
                    Compress older turns into persistent summaries without deleting history.
                  </p>
                </div>
                <Switch
                  checked={prefs.enable_auto_summary}
                  onCheckedChange={(checked) =>
                    setPrefs({ ...prefs, enable_auto_summary: checked })
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="text-sm font-medium text-[#30251F]">
                    Nemotron 3 Ultra reasoning trace
                  </p>
                  <p className="text-xs text-[#30251F]/65">
                    Enable step-by-step model reasoning output when supported.
                  </p>
                </div>
                <Switch
                  checked={prefs.enable_thinking}
                  onCheckedChange={(checked) =>
                    setPrefs({ ...prefs, enable_thinking: checked })
                  }
                />
              </div>
            </div>

            <div className="flex justify-end">
              <Button type="button" onClick={handleSavePreferences}>
                Save Preferences
              </Button>
            </div>
          </TabsContent>

          {/* Official NAGOMI Theme Tab */}
          <TabsContent value="appearance" className="space-y-4">
            <div className="rounded-xl border border-[#593A2B]/15 bg-[#F5EBDD]/60 p-4">
              <p className="text-sm font-semibold text-[#30251F]">
                Official NAGOMI Design System
              </p>
              <p className="mt-1 text-xs text-[#30251F]/70">
                NAGOMI uses the calibrated cherry-blossom &amp; warm espresso theme across all screens.
              </p>
              <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                {OFFICIAL_SWATCHES.map((swatch) => (
                  <div
                    key={swatch.hex}
                    className="flex items-center gap-3 rounded-xl border border-[#593A2B]/15 bg-[#FFFCF7] p-2.5"
                  >
                    <span
                      className="h-9 w-9 shrink-0 rounded-lg border border-[#30251F]/15"
                      style={{ backgroundColor: swatch.hex }}
                    />
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-[#30251F]">
                        {swatch.name}{' '}
                        <span className="font-mono font-normal text-[#593A2B]">
                          {swatch.hex}
                        </span>
                      </p>
                      <p className="truncate text-[11px] text-[#30251F]/65">{swatch.role}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  )
}
