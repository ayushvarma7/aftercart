import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'framer-motion'
import { LatencyBar } from '../components/offer/LatencyBar'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api/client'
import { buildDecideRequest, endSession, getSessionId, saveOrder } from '../lib/order'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { PayPerk, usePayPerk } from '../components/placements/PayPerk'
import { money } from '../lib/format'
import { StoreBar } from '../components/StoreBar'
import { storeStyle } from '../lib/theme'
import { useSession } from '../stores/session'
import { useStore } from './Store'
import {
  ADDRESS_SUGGESTIONS,
  SEATS,
  addDays,
  dateLabel,
  deliveryFor,
  eventDate,
  isDigital,
  tripDates,
} from '../config/commerce'
import { computeTotals } from '../checkout/totals'
import { Summary } from '../checkout/Summary'
import { Field, accentBg, buttonPrimary } from '../checkout/Field'
import { useCheckoutForm, validateStep } from '../checkout/form'
import type { Errors } from '../checkout/form'
import {
  CHALLENGE_CARD,
  CHALLENGE_CODE,
  DECLINE_CARD,
  cardKind,
  digits,
  formatCard,
  formatExpiry,
  validateCard,
} from '../checkout/card'
import type { CardErrors } from '../checkout/card'

const STEPS = [
  'Contacting your bank (pretend)…',
  'Confirming payment (pretend)…',
  'Choosing your one offer…',
  'Decision made',
]
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
const border = { borderColor: 'color-mix(in srgb, var(--ink) 28%, transparent)' }

function CardIcon({ kind }: { kind: ReturnType<typeof cardKind> }) {
  // generic shapes only: no brand marks
  return (
    <svg
      width="34"
      height="22"
      viewBox="0 0 34 22"
      aria-hidden="true"
      data-testid="card-icon"
      data-kind={kind}
    >
      <rect
        x="1"
        y="1"
        width="32"
        height="20"
        rx="3"
        fill="none"
        stroke="currentColor"
        opacity=".6"
      />
      <rect x="1" y="5" width="32" height="4" fill="currentColor" opacity=".35" />
      <text x="5" y="18" fontSize="6" fill="currentColor" opacity=".8">
        {kind === 'fifteen' ? '15' : kind === 'sixteen' ? '16' : '··'}
      </text>
    </svg>
  )
}

export function Checkout() {
  const { storeId = '' } = useParams()
  const store = useStore(storeId)
  const vertical = store?.vertical ?? ''
  const digital = isDigital(vertical)
  const { state, dispatch, hour, weekday, travel } = useSession()
  const nav = useNavigate()
  const qc = useQueryClient()
  const items = state.carts[storeId] ?? []
  const sid = getSessionId(storeId)
  const { form, patch, reset } = useCheckoutForm(storeId)
  const [errors, setErrors] = useState<Errors>({})
  const [cardErrors, setCardErrors] = useState<CardErrors>({})
  const [perkTaken, setPerkTaken] = useState(false)
  const perk = usePayPerk(storeId, items, true)
  const perkOffer = perk.data?.offer ?? null
  const options = deliveryFor(vertical)
  const deliveryId = options.some((o) => o.id === form.deliveryId)
    ? form.deliveryId
    : options[0]!.id
  const totals = computeTotals({
    items,
    vertical,
    promoCode: state.promo?.[storeId],
    deliveryId,
    perkDiscount: perkTaken && perkOffer ? perkOffer.discount : 0,
  })
  const delivery = options.find((o) => o.id === deliveryId)!
  const [step, setStep] = useState<number | null>(null)
  const [challenge, setChallenge] = useState(false)
  const [code, setCode] = useState('')
  const [codeError, setCodeError] = useState('')
  const verify = useRef<((ok: boolean) => void) | null>(null)
  const [timings, setTimings] = useState<Record<string, number> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const first = useRef(true)

  const stepNames = ['Contact', digital ? 'Billing' : 'Shipping', 'Delivery', 'Payment']
  const cur = Math.min(form.step, 3)

  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    heading.current?.focus()
  }, [cur])

  const extra = useMemo(() => {
    if (form.extra) return form.extra
    if (vertical === 'ticketing') return SEATS[0]!
    if (vertical === 'travel') return form.name
    return ''
  }, [form.extra, form.name, vertical])

  if (items.length === 0 && step === null) return <Navigate to={`/s/${storeId}`} replace />

  function next() {
    const e = validateStep(cur, form, digital)
    setErrors(e)
    if (Object.keys(e).length === 0) patch({ step: cur + 1 })
  }

  async function run(express: boolean) {
    setError(null)
    const number = express ? '4242424242424242' : digits(form.cardNumber)
    if (!express) {
      const ce = validateCard(
        {
          number: form.cardNumber,
          expiry: form.cardExpiry,
          cvc: form.cardCvc,
          name: form.cardName,
        },
        new Date(),
      )
      setCardErrors(ce)
      if (Object.keys(ce).length) return
    }
    setStep(0)
    await sleep(700)
    if (number === DECLINE_CARD) {
      setStep(null)
      setError('Your card was declined (demo). Try the default demo card or a different one.')
      return
    }
    if (number === CHALLENGE_CARD) {
      setChallenge(true)
      const ok = await new Promise<boolean>((r) => (verify.current = r))
      setChallenge(false)
      if (!ok) {
        setStep(null)
        setError('Verification was cancelled, so nothing was charged.')
        return
      }
    }
    const req = buildDecideRequest({
      shopperId: state.shopperId,
      storeId,
      items,
      device: state.device,
      hour,
      weekday,
      travel,
      policy: state.policy,
      consent: state.consent,
      sessionId: sid,
    })
    const timers = [setTimeout(() => setStep(1), 450), setTimeout(() => setStep(2), 900)]
    try {
      if (perk.data?.offer)
        await api.feedback(perk.data.decision_id, perkTaken ? 'accept' : 'ignore')
      const [res] = await Promise.all([api.decideSafe(req), sleep(1300)])
      setTimings(res.timings_ms ?? null)
      setStep(3)
      await sleep(1500)
      const trip = tripDates()
      saveOrder(res.order_id, {
        storeId,
        items,
        total: totals.total,
        rounds: [{ id: res.decision_id, label: 'Your order', req, res }],
        sessionId: sid,
        discount: totals.perkDiscount,
        checkout: {
          email: form.email,
          name: form.name,
          address: `${form.line1}, ${form.city}, ${form.region} ${form.zip}`,
          vertical,
          deliveryLabel: delivery.label,
          deliveryDetail: delivery.detail,
          arrives: addDays(delivery.days).toISOString(),
          subtotal: totals.subtotal,
          promoCode: totals.promo?.code,
          promoDiscount: totals.promoDiscount,
          shipping: totals.shipping,
          tax: totals.tax,
          extra: extra || undefined,
          eventDate: vertical === 'ticketing' ? eventDate().toISOString() : undefined,
          trip:
            vertical === 'travel'
              ? { depart: trip.depart.toISOString(), back: trip.back.toISOString() }
              : undefined,
          cardLast4: number.slice(-4),
          guest: true,
        },
      })
      endSession(storeId)
      dispatch({ type: 'clear', store: storeId })
      reset()
      void qc.invalidateQueries({ queryKey: ['shoppers'] })
      nav(`/s/${storeId}/confirmation/${res.order_id}`)
    } catch (err) {
      setStep(null)
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      timers.forEach(clearTimeout)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    if (cur < 3) next()
    else void run(false)
  }

  const kind = cardKind(form.cardNumber)
  const inputStyle = { background: 'var(--bg)' }

  return (
    <div style={storeStyle(store)} className="min-h-screen">
      <StoreBar name={store?.name ?? ''} storeId={storeId} step="Secure checkout (demo)" />
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
        <Link
          to={`/s/${storeId}/cart`}
          className="text-sm opacity-90 hover:opacity-100"
          onClick={() => {
            // leaving with a perk on screen counts as an abandon for the placement guardrail
            if (perk.data?.offer && step === null)
              void api.feedback(perk.data.decision_id, 'abandon')
          }}
        >
          ← Back to cart
        </Link>
        <h1 className="mb-4 mt-2 text-3xl font-extrabold">Checkout</h1>
        <nav aria-label="Checkout progress" className="mb-6">
          <ol className="flex flex-wrap gap-x-2 gap-y-2 text-sm">
            {stepNames.map((n, i) => (
              <li
                key={n}
                aria-current={i === cur ? 'step' : undefined}
                className="flex items-center gap-2"
              >
                <button
                  type="button"
                  disabled={i >= cur}
                  onClick={() => patch({ step: i })}
                  className={`flex items-center gap-2 rounded-full px-3 py-1.5 ${i === cur ? 'font-bold text-white' : 'ring-1 ring-black/15'}`}
                  style={i === cur ? accentBg : undefined}
                >
                  <span aria-hidden="true">{i < cur ? '✓' : i + 1}</span>
                  <span>{n}</span>
                  {i < cur && <span className="sr-only">(completed, edit)</span>}
                </button>
                {i < 3 && (
                  <span aria-hidden="true" className="opacity-40">
                    ›
                  </span>
                )}
              </li>
            ))}
          </ol>
        </nav>
        <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
          <form
            onSubmit={submit}
            noValidate
            className="space-y-4 rounded-2xl p-5 shadow-sm ring-1 ring-black/10"
            style={{ background: 'var(--surface)' }}
          >
            <div
              role="note"
              className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"
            >
              <strong>Demo, nothing is charged.</strong> Every field holds a fake prefilled value.
              Please do not type real payment or personal details.
            </div>
            <h2
              ref={heading}
              tabIndex={-1}
              className="text-xl font-bold outline-none"
              data-testid="step-heading"
            >
              {cur === 0 && 'Contact'}
              {cur === 1 && (digital ? 'Billing address' : 'Shipping address')}
              {cur === 2 && 'Delivery method'}
              {cur === 3 && 'Payment'}
            </h2>

            {cur === 0 && (
              <>
                <Field
                  id="email"
                  label="Email"
                  type="email"
                  autoComplete="off"
                  value={form.email}
                  onChange={(e) => patch({ email: e.target.value })}
                  error={errors.email}
                  hint="We send the receipt here (demo address)."
                />
                <Field
                  id="phone"
                  label="Phone (optional)"
                  type="tel"
                  autoComplete="off"
                  value={form.phone}
                  onChange={(e) => patch({ phone: e.target.value })}
                />
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={form.updates}
                    onChange={(e) => patch({ updates: e.target.checked })}
                  />
                  Email me news and offers (off by default)
                </label>
                <p className="text-sm opacity-90">
                  Checking out as a guest. You can create an account after your order.
                </p>
              </>
            )}

            {cur === 1 && (
              <>
                <Field
                  id="name"
                  label="Full name"
                  autoComplete="off"
                  value={form.name}
                  onChange={(e) => patch({ name: e.target.value })}
                  error={errors.name}
                />
                <Field
                  id="line1"
                  label="Street address"
                  autoComplete="off"
                  value={form.line1}
                  onChange={(e) => patch({ line1: e.target.value })}
                  error={errors.line1}
                />
                <div
                  role="group"
                  aria-label="Suggested addresses (demo)"
                  className="flex flex-wrap gap-2"
                >
                  <span className="text-xs opacity-80">Suggestions:</span>
                  {ADDRESS_SUGGESTIONS.map((a) => (
                    <button
                      key={a.line1}
                      type="button"
                      onClick={() => patch({ ...a })}
                      className="rounded-full px-3 py-1 text-xs ring-1 ring-black/20 hover:bg-black/5"
                    >
                      {a.line1}, {a.city}
                    </button>
                  ))}
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-[1fr_90px_110px]">
                  <Field
                    id="city"
                    label="City"
                    autoComplete="off"
                    value={form.city}
                    onChange={(e) => patch({ city: e.target.value })}
                    error={errors.city}
                    className="col-span-2 sm:col-span-1"
                  />
                  <Field
                    id="region"
                    label="State"
                    autoComplete="off"
                    value={form.region}
                    onChange={(e) => patch({ region: e.target.value.toUpperCase().slice(0, 2) })}
                  />
                  <Field
                    id="zip"
                    label="ZIP code"
                    inputMode="numeric"
                    autoComplete="off"
                    value={form.zip}
                    onChange={(e) => patch({ zip: e.target.value })}
                    error={errors.zip}
                  />
                </div>
              </>
            )}

            {cur === 2 && (
              <>
                <fieldset>
                  <legend className="sr-only">Delivery options</legend>
                  <div className="space-y-2">
                    {options.map((o) => {
                      const free =
                        computeTotals({
                          items,
                          vertical,
                          promoCode: state.promo?.[storeId],
                          deliveryId: o.id,
                        }).shipping === 0
                      return (
                        <label
                          key={o.id}
                          className={`flex cursor-pointer items-center gap-3 rounded-xl border p-3 ${o.id === deliveryId ? 'ring-2 ring-[var(--accent)]' : ''}`}
                          style={border}
                        >
                          <input
                            type="radio"
                            name="delivery"
                            checked={o.id === deliveryId}
                            onChange={() => patch({ deliveryId: o.id })}
                          />
                          <span className="flex-1">
                            <span className="block font-semibold">{o.label}</span>
                            <span className="block text-sm opacity-90">
                              {o.detail}
                              {o.days > 0 && <> · arrives by {dateLabel(addDays(o.days))}</>}
                            </span>
                          </span>
                          <span className="tnum font-semibold">
                            {free ? 'Free' : money(o.price)}
                          </span>
                        </label>
                      )
                    })}
                  </div>
                </fieldset>
                {vertical === 'ticketing' && (
                  <div>
                    <p className="text-sm font-medium">
                      Event date: <span data-testid="event-date">{dateLabel(eventDate())}</span>,
                      doors 7:00 pm
                    </p>
                    <label htmlFor="seat" className="mt-3 block text-sm font-medium">
                      Seats
                    </label>
                    <select
                      id="seat"
                      value={extra}
                      onChange={(e) => patch({ extra: e.target.value })}
                      className="mt-1 w-full rounded-lg border px-3 py-2.5"
                      style={{ ...border, ...inputStyle }}
                    >
                      {SEATS.map((s) => (
                        <option key={s}>{s}</option>
                      ))}
                    </select>
                  </div>
                )}
                {vertical === 'travel' && (
                  <div>
                    <p className="text-sm font-medium" data-testid="trip-dates">
                      Trip: {dateLabel(tripDates().depart)} to {dateLabel(tripDates().back)}
                    </p>
                    <Field
                      id="traveler"
                      label="Traveler name (as on ID)"
                      className="mt-3"
                      autoComplete="off"
                      value={extra}
                      onChange={(e) => patch({ extra: e.target.value })}
                    />
                  </div>
                )}
                {vertical === 'food' && (
                  <Field
                    id="note"
                    label="Note for the driver (optional)"
                    autoComplete="off"
                    value={form.extra}
                    onChange={(e) => patch({ extra: e.target.value })}
                    hint="For example: leave at the door."
                  />
                )}
              </>
            )}

            {cur === 3 && (
              <>
                <section aria-label="Express checkout">
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider opacity-80">
                    Express checkout
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                    {['Express pay', 'Wallet pay', 'Pay in 4 (demo)'].map((n) => (
                      <button
                        key={n}
                        type="button"
                        data-testid="express"
                        disabled={step !== null}
                        onClick={() => void run(true)}
                        className="rounded-xl bg-slate-900 px-4 py-3 text-sm font-semibold text-white disabled:opacity-60"
                      >
                        {n}
                      </button>
                    ))}
                  </div>
                  <p className="my-3 text-center text-xs opacity-80">or pay with a card</p>
                </section>
                {perk.data && (
                  <ErrorBoundary fallback={null} label="perk">
                    {perkOffer && (
                      <p className="text-sm font-semibold" data-testid="perk-save">
                        Save {money(Math.min(perkOffer.discount, totals.subtotal))} on this order
                      </p>
                    )}
                    <PayPerk res={perk.data} taken={perkTaken} onToggle={setPerkTaken} />
                  </ErrorBoundary>
                )}
                <Field
                  id="cardname"
                  label="Name on card"
                  autoComplete="off"
                  value={form.cardName}
                  onChange={(e) => patch({ cardName: e.target.value })}
                  error={cardErrors.name}
                />
                <Field
                  id="cardnum"
                  label="Card number"
                  inputMode="numeric"
                  autoComplete="off"
                  className="tnum"
                  value={form.cardNumber}
                  onChange={(e) => patch({ cardNumber: formatCard(e.target.value) })}
                  error={cardErrors.number}
                  adornment={<CardIcon kind={kind} />}
                />
                <div className="grid grid-cols-2 gap-3">
                  <Field
                    id="cardexp"
                    label="Expiry (MM / YY)"
                    inputMode="numeric"
                    autoComplete="off"
                    value={form.cardExpiry}
                    onChange={(e) => patch({ cardExpiry: formatExpiry(e.target.value) })}
                    error={cardErrors.expiry}
                  />
                  <Field
                    id="cardcvc"
                    label="Security code"
                    inputMode="numeric"
                    autoComplete="off"
                    value={form.cardCvc}
                    onChange={(e) => patch({ cardCvc: digits(e.target.value).slice(0, 4) })}
                    error={cardErrors.cvc}
                  />
                </div>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={form.billingSame}
                    onChange={(e) => patch({ billingSame: e.target.checked })}
                  />
                  Billing address is the same as {digital ? 'above' : 'shipping'}
                </label>
                {!form.billingSame && (
                  <div className="grid grid-cols-[1fr_110px] gap-3">
                    <Field
                      id="billline"
                      label="Billing street address"
                      autoComplete="off"
                      value={form.billLine1}
                      onChange={(e) => patch({ billLine1: e.target.value })}
                    />
                    <Field
                      id="billzip"
                      label="ZIP code"
                      autoComplete="off"
                      value={form.billZip}
                      onChange={(e) => patch({ billZip: e.target.value })}
                    />
                  </div>
                )}
                <p className="text-xs opacity-80">
                  Demo cards: 4242 4242 4242 4242 works,{' '}
                  {DECLINE_CARD.replace(/(.{4})/g, '$1 ').trim()} is declined,{' '}
                  {CHALLENGE_CARD.replace(/(.{4})/g, '$1 ').trim()} asks you to verify.
                </p>
                {error && (
                  <p
                    role="alert"
                    data-testid="pay-error"
                    className="rounded-lg bg-red-50 p-3 text-sm text-red-700"
                  >
                    {error}
                  </p>
                )}
              </>
            )}

            <div className="flex items-center justify-between gap-3 pt-2">
              {cur > 0 ? (
                <button
                  type="button"
                  onClick={() => patch({ step: cur - 1 })}
                  className="rounded-xl px-4 py-3 text-sm font-semibold ring-1 ring-black/20"
                >
                  Back
                </button>
              ) : (
                <span />
              )}
              {cur < 3 ? (
                <button
                  type="submit"
                  data-testid="continue"
                  className={buttonPrimary}
                  style={accentBg}
                >
                  Continue to {stepNames[cur + 1]!.toLowerCase()}
                </button>
              ) : (
                <button
                  type="submit"
                  data-testid="pay"
                  disabled={step !== null}
                  className={`${buttonPrimary} flex-1 text-lg`}
                  style={accentBg}
                >
                  Pay {money(totals.total)}
                </button>
              )}
            </div>
          </form>
          <Summary
            items={items}
            totals={totals}
            shippingLabel={`Delivery (${delivery.label})`}
            note={
              <Link to={`/s/${storeId}/cart`} className="underline">
                Edit cart
              </Link>
            }
          />
        </div>
      </div>
      <AnimatePresence>
        {step !== null && (
          <motion.div
            role="status"
            aria-live="polite"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6 backdrop-blur-sm"
          >
            <motion.div
              initial={{ scale: 0.95, y: 10 }}
              animate={{ scale: 1, y: 0 }}
              className="w-full max-w-md rounded-2xl bg-white p-8 text-slate-900 shadow-2xl"
            >
              {challenge ? (
                <form
                  data-testid="challenge"
                  onSubmit={(e) => {
                    e.preventDefault()
                    if (code.trim() === CHALLENGE_CODE) {
                      setCodeError('')
                      verify.current?.(true)
                    } else setCodeError('That code is not right. Use the demo code shown.')
                  }}
                >
                  <h2 className="text-lg font-bold">Verify your payment</h2>
                  <p className="mt-1 text-sm text-slate-600">
                    Your bank (pretend) texted a code to your phone. Demo code:{' '}
                    <strong className="tnum">{CHALLENGE_CODE}</strong>
                  </p>
                  <label htmlFor="otp" className="mt-4 block text-sm font-medium">
                    6-digit code
                  </label>
                  <input
                    id="otp"
                    autoFocus
                    inputMode="numeric"
                    autoComplete="off"
                    value={code}
                    onChange={(e) => setCode(digits(e.target.value).slice(0, 6))}
                    aria-invalid={codeError ? true : undefined}
                    aria-describedby={codeError ? 'otp-err' : undefined}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 tnum"
                  />
                  {codeError && (
                    <p id="otp-err" role="alert" className="mt-1 text-sm text-red-700">
                      {codeError}
                    </p>
                  )}
                  <div className="mt-4 flex gap-2">
                    <button
                      type="submit"
                      data-testid="verify"
                      className="flex-1 rounded-xl bg-slate-900 py-3 font-semibold text-white"
                    >
                      Verify
                    </button>
                    <button
                      type="button"
                      onClick={() => verify.current?.(false)}
                      className="rounded-xl px-4 py-3 ring-1 ring-slate-300"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              ) : (
                <>
                  <ol className="space-y-3" aria-label="Payment progress">
                    {STEPS.map((label, i) => (
                      <li key={label} className="flex items-center gap-3 text-sm">
                        <span
                          aria-hidden="true"
                          className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${
                            i < step
                              ? 'bg-emerald-500 text-white'
                              : i === step
                                ? 'bg-amber-400 text-slate-900'
                                : 'bg-slate-200 text-slate-500'
                          }`}
                        >
                          {i < step || (i === 3 && step === 3) ? '✓' : i + 1}
                        </span>
                        <span className={i <= step ? 'font-medium' : 'text-slate-500'}>
                          {label}
                        </span>
                      </li>
                    ))}
                  </ol>
                  {timings && (
                    <div className="mt-6 border-t border-slate-200 pt-4">
                      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
                        How the decision spent its milliseconds
                      </p>
                      <LatencyBar timings={timings} />
                    </div>
                  )}
                </>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
