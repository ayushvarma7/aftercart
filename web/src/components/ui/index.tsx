import * as RSwitch from '@radix-ui/react-switch'
import * as RTabs from '@radix-ui/react-tabs'
import * as RTooltip from '@radix-ui/react-tooltip'
import * as RDialog from '@radix-ui/react-dialog'
import { cva } from 'class-variance-authority'
import type { VariantProps } from 'class-variance-authority'
import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/cn'

const button = cva(
  'inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-60',
  {
    variants: {
      variant: {
        primary: 'bg-brand text-brand-ink hover:opacity-90 shadow-sm',
        secondary: 'bg-sunken text-ink hover:bg-line',
        outline: 'border border-line bg-surface text-ink hover:bg-sunken',
        ghost: 'text-ink hover:bg-sunken',
        danger: 'bg-red-600 text-white hover:bg-red-700',
      },
      size: { sm: 'px-3 py-1.5 text-sm', md: 'px-4 py-2.5 text-sm', lg: 'px-5 py-3 text-base' },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
)
export function Button({
  className,
  variant,
  size,
  ...p
}: ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof button>) {
  return <button type="button" className={cn(button({ variant, size }), className)} {...p} />
}

export function Card({ className, ...p }: HTMLAttributes<HTMLElement>) {
  return (
    <section
      className={cn(
        'rounded-[var(--radius-card)] bg-surface p-5 shadow-sm ring-1 ring-line',
        className,
      )}
      {...p}
    />
  )
}

const badge = cva(
  'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold',
  {
    variants: {
      tone: {
        neutral: 'bg-sunken text-muted',
        brand: 'bg-brand/15 text-brand',
        good: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
        warn: 'bg-amber-500/15 text-amber-800 dark:text-amber-300',
        bad: 'bg-red-500/15 text-red-700 dark:text-red-300',
      },
    },
    defaultVariants: { tone: 'neutral' },
  },
)
export function Badge({
  className,
  tone,
  ...p
}: HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badge>) {
  return <span className={cn(badge({ tone }), className)} {...p} />
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn('skeleton rounded-lg', className)} />
}

export function EmptyState({
  title,
  hint,
  action,
}: {
  title: string
  hint?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line p-8 text-center">
      <p className="font-semibold text-ink">{title}</p>
      {hint && <p className="max-w-sm text-sm text-muted">{hint}</p>}
      {action}
    </div>
  )
}

export function Switch({
  checked,
  onCheckedChange,
  label,
  id,
}: {
  checked: boolean
  onCheckedChange: (v: boolean) => void
  label: string
  id: string
}) {
  return (
    <div className="flex items-center gap-2">
      <RSwitch.Root
        id={id}
        checked={checked}
        onCheckedChange={onCheckedChange}
        className="relative h-6 w-11 shrink-0 rounded-full bg-line transition data-[state=checked]:bg-brand"
      >
        <RSwitch.Thumb className="block h-5 w-5 translate-x-0.5 rounded-full bg-white shadow transition data-[state=checked]:translate-x-[22px]" />
      </RSwitch.Root>
      <label htmlFor={id} className="text-sm">
        {label}
      </label>
    </div>
  )
}

export const Tabs = RTabs.Root
export function TabList({ className, ...p }: RTabs.TabsListProps) {
  return (
    <RTabs.List
      className={cn('flex gap-1 overflow-x-auto rounded-xl bg-sunken p-1 text-sm', className)}
      {...p}
    />
  )
}
export function Tab({ className, ...p }: RTabs.TabsTriggerProps) {
  return (
    <RTabs.Trigger
      className={cn(
        'whitespace-nowrap rounded-lg px-3 py-1.5 font-medium text-muted transition data-[state=active]:bg-surface data-[state=active]:text-ink data-[state=active]:shadow-sm',
        className,
      )}
      {...p}
    />
  )
}
export const TabPanel = RTabs.Content

export function Tip({ children, text }: { children: ReactNode; text: string }) {
  return (
    <RTooltip.Provider delayDuration={150}>
      <RTooltip.Root>
        <RTooltip.Trigger asChild>{children}</RTooltip.Trigger>
        <RTooltip.Portal>
          <RTooltip.Content
            sideOffset={6}
            className="z-[60] max-w-xs rounded-lg bg-slate-900 px-3 py-2 text-xs text-white shadow-xl"
          >
            {text}
          </RTooltip.Content>
        </RTooltip.Portal>
      </RTooltip.Root>
    </RTooltip.Provider>
  )
}

export const Dialog = RDialog
