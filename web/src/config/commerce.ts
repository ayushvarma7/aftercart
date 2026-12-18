/**
 * Demo commerce configuration: fake promo codes, shipping and tax rules, delivery options per
 * vertical. All values are invented for the demo.
 */
export interface Promo {
  code: string
  label: string
  /** percent off the merchandise subtotal */
  percent?: number
  /** fixed amount off */
  amount?: number
  freeShipping?: boolean
  minSubtotal?: number
}

export const PROMOS: Promo[] = [
  { code: 'WELCOME10', label: '10% off your order', percent: 10 },
  { code: 'SAVE5', label: '$5 off orders over $30', amount: 5, minSubtotal: 30 },
  { code: 'FREESHIP', label: 'Free standard delivery', freeShipping: true },
]

export const FREE_SHIPPING_THRESHOLD = 100
export const TAX_RATE = 0.08

export interface DeliveryOption {
  id: string
  label: string
  detail: string
  price: number
  /** days from today until it arrives */
  days: number
  /** free when merchandise subtotal reaches the store threshold */
  freeOverThreshold?: boolean
}

export const DELIVERY: Record<string, DeliveryOption[]> = {
  ticketing: [
    {
      id: 'mobile',
      label: 'Mobile tickets',
      detail: 'Delivered to your phone instantly',
      price: 0,
      days: 0,
    },
    {
      id: 'post',
      label: 'Posted tickets',
      detail: 'Tracked mail, signature not required',
      price: 6.95,
      days: 4,
    },
  ],
  travel: [
    { id: 'email', label: 'E-ticket by email', detail: 'Sent within minutes', price: 0, days: 0 },
    {
      id: 'wallet',
      label: 'E-ticket plus printed itinerary',
      detail: 'Itinerary posted in 3 to 5 days',
      price: 4.5,
      days: 4,
    },
  ],
  food: [
    { id: 'slot1', label: 'Today, 6 to 7 pm', detail: 'Delivery slot', price: 3.99, days: 0 },
    { id: 'slot2', label: 'Tomorrow, 8 to 9 am', detail: 'Delivery slot', price: 0, days: 1 },
    { id: 'slot3', label: 'Tomorrow, 12 to 1 pm', detail: 'Delivery slot', price: 1.99, days: 1 },
  ],
  default: [
    {
      id: 'standard',
      label: 'Standard',
      detail: '5 to 7 business days',
      price: 5.99,
      days: 6,
      freeOverThreshold: true,
    },
    { id: 'express', label: 'Express', detail: '2 business days', price: 14.99, days: 2 },
  ],
}

export const deliveryFor = (vertical: string | undefined): DeliveryOption[] =>
  DELIVERY[vertical ?? ''] ?? DELIVERY.default!

/** Stores that ship nothing physical: the address step is a billing address. */
export const isDigital = (vertical: string | undefined) =>
  vertical === 'ticketing' || vertical === 'travel'

export const ADDRESS_SUGGESTIONS = [
  { line1: '1 Example Street', city: 'Faketown', region: 'CA', zip: '90001' },
  { line1: '12 Sample Avenue', city: 'Mockville', region: 'NY', zip: '10001' },
  { line1: '48 Placeholder Road', city: 'Testburg', region: 'TX', zip: '73301' },
]

export const addDays = (d: number, from = new Date()) => {
  const x = new Date(from)
  x.setDate(x.getDate() + d)
  return x
}
export const dateLabel = (d: Date) =>
  d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })

/** Demo event and trip dates, relative to today so they never look stale. */
export const eventDate = () => addDays(16)
export const tripDates = () => ({ depart: addDays(30), back: addDays(37) })
export const SEATS = [
  'Section 112, Row F, seats 7 and 8',
  'Section 204, Row B, seats 3 and 4',
  'Floor standing, general entry',
]
