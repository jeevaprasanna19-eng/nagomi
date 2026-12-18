import * as React from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#722F37] focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        default: 'bg-[#593A2B] text-[#FFFCF7] hover:bg-[#492F22] shadow-soft',
        accent: 'bg-[#722F37] text-[#FFFCF7] hover:bg-[#5E252C] shadow-soft',
        outline:
          'border border-[#593A2B]/25 bg-[#FFFCF7] text-[#30251F] hover:bg-[#F5EBDD]',
        secondary: 'bg-[#F5EBDD] text-[#30251F] hover:bg-[#EADBC6]',
        ghost: 'text-[#30251F] hover:bg-[#F5EBDD]',
        link: 'text-[#722F37] underline-offset-4 hover:underline',
        destructive: 'bg-[#722F37] text-[#FFFCF7] hover:bg-[#5E252C]',
      },
      size: {
        default: 'h-10 px-4 py-2',
        sm: 'h-8 rounded-md px-3 text-xs',
        lg: 'h-11 rounded-lg px-6 text-base',
        icon: 'h-9 w-9',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  }
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button'
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    )
  }
)
Button.displayName = 'Button'

export { Button, buttonVariants }
