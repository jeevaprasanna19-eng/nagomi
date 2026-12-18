import React from 'react'
import { NagomiLogo } from '@/components/ui/nagomi-logo'

interface AuthLayoutProps {
  title: string
  subtitle: string
  children: React.ReactNode
}

export function AuthLayout({ title, subtitle, children }: AuthLayoutProps) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F5EBDD] px-4 py-8 text-[#30251F]">
      <div className="w-full max-w-md space-y-6">
        <div className="flex flex-col items-center text-center">
          <NagomiLogo size="lg" className="mb-3" />
          <h1 className="text-2xl font-semibold tracking-tight text-[#30251F]">{title}</h1>
          <p className="mt-1 text-sm text-[#593A2B]">{subtitle}</p>
        </div>

        <div className="rounded-2xl border border-[#593A2B]/15 bg-[#FFFCF7] p-6 shadow-card sm:p-8">
          {children}
        </div>

        <p className="text-center text-xs text-[#30251F]/60">
          NAGOMI — Stateful Conversational AI Platform
        </p>
      </div>
    </div>
  )
}
