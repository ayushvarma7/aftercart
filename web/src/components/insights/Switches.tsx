import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../../api/client'
import { Card, Switch } from '../ui'

const ROWS: { key: string; label: string; hint: string }[] = [
  {
    key: 'network_learning',
    label: 'Network learning',
    hint: 'One model learns from every retailer. Off: each retailer learns alone.',
  },
  {
    key: 'creative_optimization',
    label: 'Creative and layout optimization',
    hint: 'Learn how to present an offer per device. Off: always plain card.',
  },
  {
    key: 'offer_sequence',
    label: 'Offer sequencing',
    hint: 'Show a second offer on the confirmation page after an accept.',
  },
  {
    key: 'per_shopper_layer',
    label: 'Per-shopper personalization',
    hint: 'Adjust the model with this shopper’s own history.',
  },
]

export function Switches() {
  const qc = useQueryClient()
  const flags = useQuery({ queryKey: ['flags'], queryFn: api.flags })
  const set = useMutation({
    mutationFn: (f: Record<string, unknown>) => api.putFlags(f),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['flags'] }),
  })
  return (
    <Card aria-label="Platform switches" data-testid="switches">
      <h2 className="mb-3 font-semibold">Platform switches</h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {ROWS.map((r) => (
          <li key={r.key} className="rounded-xl p-3 ring-1 ring-line">
            <Switch
              id={`flag-${r.key}`}
              label={r.label}
              checked={Boolean(flags.data?.[r.key])}
              onCheckedChange={(v) => set.mutate({ [r.key]: v })}
            />
            <p className="mt-1 text-xs text-muted">{r.hint}</p>
          </li>
        ))}
      </ul>
    </Card>
  )
}
