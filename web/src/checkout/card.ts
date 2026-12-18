/** Card number helpers for the demo form. Brand-neutral: types are described by shape only. */
export type CardKind = 'unknown' | 'sixteen' | 'fifteen'

export const digits = (s: string) => s.replace(/\D/g, '')

export function cardKind(num: string): CardKind {
  const d = digits(num)
  if (/^3[47]/.test(d)) return 'fifteen'
  if (/^[2-6]/.test(d)) return 'sixteen'
  return 'unknown'
}

export function formatCard(num: string): string {
  const d = digits(num).slice(0, cardKind(num) === 'fifteen' ? 15 : 16)
  if (cardKind(num) === 'fifteen')
    return [d.slice(0, 4), d.slice(4, 10), d.slice(10)].filter(Boolean).join(' ')
  return d.replace(/(.{4})/g, '$1 ').trim()
}

export function formatExpiry(v: string): string {
  const d = digits(v).slice(0, 4)
  return d.length > 2 ? `${d.slice(0, 2)} / ${d.slice(2)}` : d
}

export function luhn(num: string): boolean {
  const d = digits(num)
  let sum = 0
  for (let i = 0; i < d.length; i++) {
    let n = Number(d[d.length - 1 - i])
    if (i % 2 === 1) {
      n *= 2
      if (n > 9) n -= 9
    }
    sum += n
  }
  return d.length >= 12 && sum % 10 === 0
}

export interface CardErrors {
  number?: string
  expiry?: string
  cvc?: string
  name?: string
}

export function validateCard(
  c: { number: string; expiry: string; cvc: string; name: string },
  now = new Date(),
): CardErrors {
  const e: CardErrors = {}
  const kind = cardKind(c.number)
  const d = digits(c.number)
  if (!d) e.number = 'Enter a card number.'
  else if (d.length !== (kind === 'fifteen' ? 15 : 16) || !luhn(d))
    e.number = 'That card number does not look right.'
  const x = digits(c.expiry)
  if (x.length !== 4) e.expiry = 'Enter the expiry as MM / YY.'
  else {
    const mm = Number(x.slice(0, 2))
    const yy = 2000 + Number(x.slice(2))
    if (mm < 1 || mm > 12) e.expiry = 'Month must be 01 to 12.'
    else if (yy < now.getFullYear() || (yy === now.getFullYear() && mm < now.getMonth() + 1))
      e.expiry = 'This card has expired.'
  }
  const need = kind === 'fifteen' ? 4 : 3
  if (digits(c.cvc).length !== need) e.cvc = `Security code is ${need} digits.`
  if (!c.name.trim()) e.name = 'Enter the name on the card.'
  return e
}

/** Demo outcomes keyed by test numbers. */
export const DECLINE_CARD = '4000000000000002'
export const CHALLENGE_CARD = '4000000000003220'
export const CHALLENGE_CODE = '123456'
