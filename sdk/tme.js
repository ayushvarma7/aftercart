/*!
 * tme.js - drop-in checkout placements for the (fictional) Transaction Moment Engine.
 *
 *   <script src="http://localhost:8000/sdk/tme.js"></script>
 *   TME.init({ retailerId: 'stagepass', apiBase: 'http://localhost:8000' })
 *   TME.placement('confirmation', document.getElementById('offer'), { items: [...] })
 *
 * Design rule: the SDK must never get in the way of a checkout. Every network call has a hard
 * timeout, every failure renders nothing, and nothing here throws into the host page.
 */
;(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory()
  else root.TME = factory()
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict'

  var cfg = null
  var PLACEMENTS = ['cart', 'payment', 'confirmation', 'order_status']

  function init(options) {
    options = options || {}
    if (!options.retailerId) throw new Error('TME.init: retailerId is required')
    cfg = {
      retailerId: options.retailerId,
      apiBase: (options.apiBase || '').replace(/\/$/, ''),
      timeoutMs: options.timeoutMs > 0 ? options.timeoutMs : 800,
      consent: options.consent === 'contextual' ? 'contextual' : 'full',
      policy: options.policy || null,
      shopperId: options.shopperId || null,
      sessionId: options.sessionId || 'ses_' + Math.random().toString(36).slice(2, 12),
      onEvent: typeof options.onEvent === 'function' ? options.onEvent : function () {},
    }
    return cfg
  }

  function emit(name, detail) {
    try {
      cfg.onEvent({ name: name, detail: detail })
    } catch (e) {
      /* host callbacks must not break us */
    }
  }

  // fetch with a hard deadline; resolves to parsed JSON or rejects
  function request(path, body, timeoutMs) {
    var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null
    var timer
    var deadline = new Promise(function (_, reject) {
      timer = setTimeout(function () {
        if (ctrl) ctrl.abort()
        reject(new Error('timeout'))
      }, timeoutMs)
    })
    var call = fetch(cfg.apiBase + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: ctrl ? ctrl.signal : undefined,
    }).then(function (r) {
      if (!r.ok) throw new Error('http ' + r.status)
      return r.json()
    })
    return Promise.race([call, deadline]).then(
      function (v) {
        clearTimeout(timer)
        return v
      },
      function (e) {
        clearTimeout(timer)
        throw e
      },
    )
  }

  function shopperId() {
    if (cfg.shopperId) return Promise.resolve(cfg.shopperId)
    var key = 'tme:shopper'
    try {
      var saved = localStorage.getItem(key)
      if (saved) {
        cfg.shopperId = saved
        return Promise.resolve(saved)
      }
    } catch (e) {
      /* storage blocked: use a per-page shopper */
    }
    return request('/v1/shoppers', { name: 'Guest', device: deviceOf() }, cfg.timeoutMs).then(
      function (s) {
        cfg.shopperId = s.shopper_id
        try {
          localStorage.setItem(key, s.shopper_id)
        } catch (e) {
          /* ignore */
        }
        return s.shopper_id
      },
    )
  }

  function deviceOf() {
    var w = typeof window !== 'undefined' ? window.innerWidth : 1200
    return w < 640 ? 'mobile' : w < 1024 ? 'tablet' : 'desktop'
  }

  function money(n) {
    return '$' + Number(n).toFixed(2)
  }

  function el(tag, props, children) {
    var n = document.createElement(tag)
    Object.keys(props || {}).forEach(function (k) {
      if (k === 'text') n.textContent = props[k]
      else n.setAttribute(k, props[k])
    })
    ;(children || []).forEach(function (c) {
      if (c) n.appendChild(c)
    })
    return n
  }

  var CSS =
    ':host{all:initial;display:block;font-family:system-ui,sans-serif;color:#1a1a2e}' +
    '.card{border:1px solid #d9d9e3;border-radius:14px;padding:14px 16px;background:#fff;' +
    'box-shadow:0 2px 8px rgba(0,0,0,.06)}.compact{padding:8px 12px}' +
    '.tag{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#555}' +
    '.badge{display:inline-block;background:#eee;border-radius:6px;padding:2px 8px;font-size:12px;' +
    'font-weight:600;margin:4px 0}h3{margin:4px 0;font-size:17px}p{margin:2px 0 8px;color:#333}' +
    'button{font:inherit;border-radius:10px;padding:8px 14px;border:1px solid #888;background:#fff;' +
    'cursor:pointer;margin-right:8px}button.go{background:#3b2fd0;color:#fff;border-color:#3b2fd0}' +
    '.done{font-weight:600}.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap}'

  function render(target, res, onAnswer) {
    var offer = res.offer
    var host = target
    var root = host.attachShadow ? host.attachShadow({ mode: 'open' }) : host
    while (root.firstChild) root.removeChild(root.firstChild)
    var compact = offer.layout === 'compact'
    var card = el('article', {
      class: 'card' + (compact ? ' compact' : ''),
      'data-testid': 'tme-offer',
      'data-creative': offer.creative,
      'data-layout': offer.layout,
      'aria-label': 'Offer: ' + offer.title,
    })
    card.appendChild(el('div', { class: 'tag', text: 'Sponsored \u00b7 ' + offer.advertiser }))
    if (offer.creative === 'urgency') card.appendChild(el('div', { class: 'badge', text: 'Today only' }))
    if (offer.creative === 'social')
      card.appendChild(el('div', { class: 'badge', text: 'Popular with shoppers like you' }))
    card.appendChild(el('h3', { text: offer.title }))
    if (offer.layout !== 'banner') card.appendChild(el('p', { text: offer.body }))
    if (offer.kind === 'addon') card.appendChild(el('p', { text: 'Adds ' + money(offer.price) + ' to your order.' }))
    if (offer.kind === 'perk') card.appendChild(el('p', { text: 'Takes ' + money(offer.discount) + ' off this order.' }))
    var row = el('div', { class: 'row' })
    var yes = el('button', { class: 'go', type: 'button', 'data-testid': 'tme-accept', text: offer.cta })
    var no = el('button', { type: 'button', 'data-testid': 'tme-decline', text: 'No thanks' })
    function answer(outcome) {
      yes.disabled = no.disabled = true
      onAnswer(outcome)
      var done = el('div', { class: 'done', role: 'status', text: outcome === 'accept' ? 'Added. Thank you.' : 'Noted.' })
      row.replaceWith ? row.replaceWith(done) : card.appendChild(done)
    }
    yes.addEventListener('click', function () {
      answer('accept')
    })
    no.addEventListener('click', function () {
      answer('ignore')
    })
    row.appendChild(yes)
    row.appendChild(no)
    card.appendChild(row)
    var style = el('style', {})
    style.textContent = CSS
    root.appendChild(style)
    root.appendChild(card)
  }

  /**
   * Fetch a decision for one placement and render it into `target`.
   * Always resolves (never rejects): {shown: boolean, reason?: string, decisionId?: string}.
   */
  function placement(name, target, context) {
    context = context || {}
    if (!cfg) return Promise.resolve({ shown: false, reason: 'not initialised' })
    if (PLACEMENTS.indexOf(name) < 0) return Promise.resolve({ shown: false, reason: 'unknown placement' })
    if (!target) return Promise.resolve({ shown: false, reason: 'no target element' })
    var items = (context.items || []).map(function (i) {
      return { product_id: String(i.product_id), category: String(i.category), price: Number(i.price), qty: Number(i.qty || 1) }
    })
    if (!items.length) return Promise.resolve({ shown: false, reason: 'no items' })
    var now = new Date()
    return shopperId()
      .then(function (sid) {
        var body = {
          shopper_id: sid,
          retailer_id: cfg.retailerId,
          items: items,
          device: context.device || deviceOf(),
          client_time: { local_hour: now.getHours(), weekday: (now.getDay() + 6) % 7, time_travel: false },
          placement: name,
          session_id: context.sessionId || cfg.sessionId,
          consent: cfg.consent,
        }
        if (cfg.policy) body.policy = cfg.policy
        return request('/v1/decide', body, cfg.timeoutMs)
      })
      .then(function (res) {
        if (!res.offer) {
          emit('no_offer', { placement: name })
          return { shown: false, reason: 'no offer', decisionId: res.decision_id }
        }
        render(target, res, function (outcome) {
          emit(outcome === 'accept' ? 'accept' : 'decline', { placement: name, offer: res.offer })
          if (outcome === 'accept' && typeof context.onAccept === 'function') {
            try {
              context.onAccept(res.offer)
            } catch (e) {
              /* host callback error */
            }
          }
          if (outcome !== 'accept' && typeof context.onDecline === 'function') {
            try {
              context.onDecline(res.offer)
            } catch (e) {
              /* host callback error */
            }
          }
          // feedback is best effort and idempotent: a retry with the same key is harmless
          request('/v1/feedback', { decision_id: res.decision_id, outcome: outcome, idempotency_key: 'sdk-' + res.decision_id }, cfg.timeoutMs * 3).catch(function () {})
        })
        emit('shown', { placement: name, offer: res.offer, tier: res.tier })
        return { shown: true, decisionId: res.decision_id, offer: res.offer, tier: res.tier }
      })
      .catch(function (e) {
        // slow, failing or unreachable service: render nothing, let the order complete
        emit('error', { placement: name, message: String(e && e.message) })
        return { shown: false, reason: String(e && e.message) }
      })
  }

  return { init: init, placement: placement, _config: function () { return cfg } }
})
