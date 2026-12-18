import type { InputHTMLAttributes, ReactNode } from 'react'

const border = {
  borderColor: 'color-mix(in srgb, var(--ink) 28%, transparent)',
  background: 'var(--bg)',
}

/** A labelled input with an inline error that screen readers announce. */
export function Field({
  label,
  error,
  hint,
  id,
  adornment,
  className = '',
  ...rest
}: {
  label: string
  error?: string
  hint?: string
  id: string
  adornment?: ReactNode
  className?: string
} & InputHTMLAttributes<HTMLInputElement>) {
  const describedBy = [error ? `${id}-err` : '', hint ? `${id}-hint` : ''].filter(Boolean).join(' ')
  return (
    <div className={className}>
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <div className="relative mt-1">
        <input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy || undefined}
          className={`w-full rounded-lg border px-3 py-2.5 outline-none focus:ring-2 focus:ring-[var(--accent)] ${error ? 'border-red-600' : ''}`}
          style={error ? { background: 'var(--bg)' } : border}
          {...rest}
        />
        {adornment && (
          <span className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2">
            {adornment}
          </span>
        )}
      </div>
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1 text-xs opacity-90">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-err`} role="alert" className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}

export const buttonPrimary =
  'rounded-xl px-6 py-3 text-base font-bold text-white shadow-md disabled:opacity-60'
export const accentBg = {
  background:
    'linear-gradient(rgba(0,0,0,.3), rgba(0,0,0,.3)), linear-gradient(var(--accent), var(--accent))',
}
