import { useQuery } from '@tanstack/react-query'
import { ResponsiveContainer, Sankey, Tooltip } from 'recharts'
import { api } from '../api/client'
import { money } from '../lib/format'

/** Who paid whom: advertisers to the platform, then retailer share, shopper discounts, platform fee. */
export function MoneyFlow({ retailerId }: { retailerId?: string }) {
  const q = useQuery({
    queryKey: ['money', retailerId],
    queryFn: () => api.money(retailerId),
    refetchInterval: 5000,
  })
  const links = q.data?.links ?? []
  if (links.length === 0) {
    return (
      <p className="text-sm text-muted" data-testid="money-empty">
        No accepted offers yet. Place an order and accept an offer to see money move.
      </p>
    )
  }
  const names = [...new Set(links.flatMap((l) => [l.source, l.target]))]
  const data = {
    nodes: names.map((name) => ({ name })),
    links: links.map((l) => ({
      source: names.indexOf(l.source),
      target: names.indexOf(l.target),
      value: l.value,
    })),
  }
  return (
    <div data-testid="money-flow">
      <p className="mb-2 text-sm text-muted tnum">
        Advertisers paid {money(q.data?.total ?? 0)} for accepted offers.
      </p>
      <div className="h-72 w-full">
        <ResponsiveContainer>
          <Sankey
            data={data}
            nodePadding={24}
            margin={{ left: 8, right: 120, top: 8, bottom: 8 }}
            link={{ stroke: 'var(--c-brand, #7c5cff)', strokeOpacity: 0.25 }}
            node={<Node />}
          >
            <Tooltip formatter={(v) => money(Number(v))} />
          </Sankey>
        </ResponsiveContainer>
      </div>
      <ul className="sr-only">
        {links.map((l) => (
          <li key={l.source + l.target}>
            {l.source} to {l.target}: {money(l.value)}
          </li>
        ))}
      </ul>
    </div>
  )
}

interface NodeProps {
  x?: number
  y?: number
  width?: number
  height?: number
  payload?: { name: string; value: number }
}
function Node({ x = 0, y = 0, width = 10, height = 0, payload }: NodeProps) {
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} fill="#7c5cff" />
      <text
        x={x + width + 6}
        y={y + height / 2}
        dominantBaseline="middle"
        fontSize={12}
        fill="currentColor"
      >
        {payload?.name}
      </text>
    </g>
  )
}
