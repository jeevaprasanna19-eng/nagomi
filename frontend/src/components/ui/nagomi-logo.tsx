import { useState } from 'react'
import { cn } from '@/lib/utils'

interface NagomiLogoProps {
  className?: string
  size?: 'sm' | 'md' | 'lg'
  variant?: 'light' | 'dark'
}

const SIZE_CLASSES: Record<'sm' | 'md' | 'lg', string> = {
  sm: 'h-10 w-10',
  md: 'h-14 w-14',
  lg: 'h-20 w-20',
}

/**
 * Displays the user-supplied official NAGOMI cherry blossom tree logo
 * from /assets/nagomi-logo.png without distorting proportions or substituting artwork.
 */
export function NagomiLogo({ className, size = 'md', variant = 'dark' }: NagomiLogoProps) {
  const [imageMissing, setImageMissing] = useState(false)

  if (imageMissing) {
    return (
      <div
        role="img"
        aria-label="NAGOMI official logo awaiting file at /assets/nagomi-logo.png"
        title="Place official cherry blossom logo at frontend/public/assets/nagomi-logo.png"
        className={cn(
          'flex items-center justify-center rounded-xl border border-dashed px-2 text-center text-[10px] font-semibold tracking-wider select-none',
          SIZE_CLASSES[size],
          variant === 'light'
            ? 'border-[#F5EBDD]/50 bg-[#FFFCF7]/10 text-[#F5EBDD]'
            : 'border-[#593A2B]/40 bg-[#FFFCF7] text-[#593A2B]',
          className
        )}
      >
        NAGOMI
      </div>
    )
  }

  return (
    <div
      className={cn(
        'flex shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-white p-0.5 shadow-soft ring-1 ring-[#593A2B]/15',
        SIZE_CLASSES[size],
        className
      )}
    >
      <img
        src="/assets/nagomi-logo.png"
        alt="NAGOMI official cherry blossom logo"
        className="h-full w-full object-contain"
        onError={() => setImageMissing(true)}
      />
    </div>
  )
}
