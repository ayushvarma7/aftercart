import { useCallback, useEffect, useState } from 'react'
import { ADDRESS_SUGGESTIONS } from '../config/commerce'

export interface CheckoutForm {
  step: number
  email: string
  phone: string
  updates: boolean
  name: string
  line1: string
  city: string
  region: string
  zip: string
  deliveryId: string
  /** ticketing: seats, travel: traveler name, food: delivery note */
  extra: string
  billingSame: boolean
  billLine1: string
  billZip: string
  cardName: string
  cardNumber: string
  cardExpiry: string
  cardCvc: string
}

const demoAddress = ADDRESS_SUGGESTIONS[0]!

export const defaultForm = (): CheckoutForm => ({
  step: 0,
  email: 'demo.shopper@example.test',
  phone: '555 0100',
  updates: false,
  name: 'Demo Shopper',
  line1: demoAddress.line1,
  city: demoAddress.city,
  region: demoAddress.region,
  zip: demoAddress.zip,
  deliveryId: '',
  extra: '',
  billingSame: true,
  billLine1: '',
  billZip: '',
  cardName: 'Demo Shopper',
  cardNumber: '4242 4242 4242 4242',
  cardExpiry: '12 / 34',
  cardCvc: '123',
})

const key = (store: string) => `tme:checkout:${store}`

/** Form state that survives a refresh (sessionStorage, per store). Card details are excluded. */
export function useCheckoutForm(storeId: string) {
  const [form, setForm] = useState<CheckoutForm>(() => {
    try {
      const raw = sessionStorage.getItem(key(storeId))
      if (raw) return { ...defaultForm(), ...(JSON.parse(raw) as Partial<CheckoutForm>) }
    } catch {
      /* ignore corrupt storage */
    }
    return defaultForm()
  })
  useEffect(() => {
    // card details are never written to storage
    const safe: Partial<CheckoutForm> = { ...form }
    delete safe.cardNumber
    delete safe.cardExpiry
    delete safe.cardCvc
    sessionStorage.setItem(key(storeId), JSON.stringify(safe))
  }, [form, storeId])
  const patch = useCallback((p: Partial<CheckoutForm>) => setForm((f) => ({ ...f, ...p })), [])
  const reset = useCallback(() => {
    sessionStorage.removeItem(key(storeId))
    setForm(defaultForm())
  }, [storeId])
  return { form, patch, reset }
}

export type Errors = Partial<Record<keyof CheckoutForm | 'card', string>>

export function validateStep(step: number, f: CheckoutForm, digital: boolean): Errors {
  const e: Errors = {}
  if (step === 0) {
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email)) e.email = 'Enter a valid email address.'
  }
  if (step === 1) {
    if (!f.name.trim()) e.name = 'Enter your full name.'
    if (!f.line1.trim()) e.line1 = digital ? 'Enter a billing address.' : 'Enter a street address.'
    if (!f.city.trim()) e.city = 'Enter a city.'
    if (!/^\d{5}$/.test(f.zip.trim())) e.zip = 'ZIP code is 5 digits.'
  }
  return e
}
