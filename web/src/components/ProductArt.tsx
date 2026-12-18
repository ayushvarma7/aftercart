import { hashString } from '../lib/format'

/** Deterministic abstract artwork per product (no external images, no real brands). */
export function ProductArt({
  id,
  category,
  className = '',
}: {
  id: string
  category: string
  className?: string
}) {
  const h = hashString(id + category)
  const shapes = Array.from({ length: 5 }, (_, i) => {
    const s = hashString(`${h}-${i}`)
    return {
      cx: s % 100,
      cy: (s >>> 7) % 44,
      r: 8 + ((s >>> 3) % 26),
      o: 0.25 + ((s >>> 11) % 50) / 100,
    }
  })
  const rot = h % 360
  return (
    <svg
      viewBox="0 0 100 44"
      role="img"
      aria-label={`${category} artwork`}
      className={`w-full ${className}`}
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id={`g${h}`} gradientTransform={`rotate(${rot})`}>
          <stop offset="0" stopColor="var(--accent)" />
          <stop offset="1" stopColor="var(--accent2)" />
        </linearGradient>
      </defs>
      <rect width="100" height="44" fill={`url(#g${h})`} />
      {shapes.map((s, i) => (
        <circle key={i} cx={s.cx} cy={s.cy} r={s.r} fill="var(--surface)" opacity={s.o * 0.5} />
      ))}
      <text x="6" y="40" fontSize="9" fontWeight="700" letterSpacing="1" fill="#fff" opacity=".95">
        {category.replace(/_/g, ' ').toUpperCase()}
      </text>
    </svg>
  )
}
