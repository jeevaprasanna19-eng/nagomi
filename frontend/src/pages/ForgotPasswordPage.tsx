import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react'
import { AuthLayout } from '@/layouts/AuthLayout'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, authApi } from '@/services/api'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [devResetToken, setDevResetToken] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setMessage(null)
    setDevResetToken(null)

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError('Please enter a valid email address.')
      return
    }

    setSubmitting(true)
    try {
      const res = await authApi.forgotPassword(email.trim())
      setMessage(res.message)
      if (res.reset_token) {
        setDevResetToken(res.reset_token)
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail)
      } else {
        setError('Unable to initiate password reset.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your registered email to receive a password reset token."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-[#722F37]/30 bg-[#722F37]/10 p-3 text-sm text-[#722F37]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {message && (
          <div className="space-y-2 rounded-xl border border-[#593A2B]/25 bg-[#F5EBDD] p-3 text-sm text-[#30251F]">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#722F37]" />
              <span>{message}</span>
            </div>
            {devResetToken && (
              <div className="rounded-lg bg-[#FFFCF7] p-2 text-xs">
                <p className="font-medium text-[#593A2B]">
                  Local development reset link ready:
                </p>
                <Link
                  to={`/reset-password?token=${encodeURIComponent(devResetToken)}`}
                  className="mt-1 inline-block font-semibold text-[#722F37] underline"
                >
                  Continue to Reset Password
                </Link>
              </div>
            )}
          </div>
        )}

        <div className="space-y-1.5">
          <Label htmlFor="forgot-email">Email address</Label>
          <Input
            id="forgot-email"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Requesting reset...
            </>
          ) : (
            'Send reset instructions'
          )}
        </Button>

        <div className="pt-2 text-center text-sm text-[#30251F]/75">
          Remembered your password?{' '}
          <Link to="/login" className="font-semibold text-[#722F37] hover:underline">
            Back to login
          </Link>
        </div>
      </form>
    </AuthLayout>
  )
}
