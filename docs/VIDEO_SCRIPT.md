# Launch video script: Transaction Moment Engine

Status: script only. Nothing here has been captured, rendered or edited yet.

## 1. Logline, tone, format

**Logline.** Six shoppers check out at five stores on phones, tablets and laptops, at breakfast and at midnight, and the moment after each one pays, the engine picks one extra offer that fits: parking for a Friday night concert, trip cover for a big flight, a warranty for a bargain laptop. It explains every choice, learns from every answer, keeps working with the shopper's history switched off, and gives the retailer and the advertiser their own controls, all in about a millisecond per decision.

| Item | Choice |
|---|---|
| Recommended tone | **polished**. The story is range and trust (privacy, guardrails, honest stats), so clean motion, calm voice, crisp captions and one or two playful lines work better than parody or chaos. *default* is the fallback if polished feels too slick. |
| Format | Landscape 1920x1080, 30 fps, captions burned in, voiceover plus a light beat track (about 100 to 110 BPM so cuts land every 2 or 4 beats). |
| Main cut | about 96 s, 15 scenes |
| Social cut | 20 s, keeps scenes 1, 3, 9, 12 and 15 (details in section 3) |
| Look | The app is light themed: white surfaces, deep purple accent. Keep title cards in the same white and purple so cuts between UI and cards feel like one piece. |

Production note: the script is written so it can be fed to a "/brag-slim" style run (hook in the first 2 s, real product footage only, captions held about 0.3 s per word, cuts on the beat, every frame postable).

Shoppers: the two featured shoppers are **Ayush** and **Jessica**. The other seeded shoppers are Dev, Sam, Lena and Jo; more shoppers can be added or renamed later without changing the structure of this script.

## 2. Main cut storyboard (about 96 s)

Global setup for every store scene unless noted: Policy picker set to **Logistic regression** (all numbers below were measured with it), Privacy set to **Personalized**, clock set to **Time travel**. Probabilities appear in the app as percentages in the **Why this offer?** panel (P(accept) column), for example 0.4422 shows as 44.2%.

| # | Time | On-screen action | Voiceover | Caption | Real data point shown |
|---|---|---|---|---|---|
| 1 | 0:00 to 0:03 | Hard open on a phone frame: Stagepass confirmation page, the offer card slides in under "Order confirmed": *Reserve parking near the venue*. | "You just paid. Now what?" | **The second after you pay.** | Offer title only |
| 2 | 0:03 to 0:08 | Pull back to the full app at `/`, header nav (Stores, Journey, Studio, Partner, ...) and the five store tiles: Stagepass, Threadline, Farway, Voltcart, Pantry Now. | "This engine picks one extra offer, the one most likely to help, and never slows checkout." | **One offer. Picked in about a millisecond.** | Decisions took about 0.5 to 1.1 ms in our runs |
| 3 | 0:08 to 0:20 | **Ayush**, Shopper picker: *Ayush · returning (Concertgoer)*. Device **Mobile**, clock **Time travel, 8 PM, Fri**. `/s/stagepass`: add 2 x Arena Night Tour ($114.91), open `/s/stagepass/cart` (Cart Boost visible), **Go to checkout**, step through Contact, Shipping/Billing, Delivery with **Continue**, Payment shows the Pay Perk, tap **Pay**, latency bar, land on `/s/stagepass/confirmation/:orderId`. | "Meet Ayush. Friday night, phone in hand, two arena tickets. He spends a little more and he never misses a show. The engine offers him parking by the venue." | **Ayush. Friday, 8 PM. Two arena tickets.** | Reserve parking near the venue (ParkRight), P(accept) 44.2%, EV $5.31 |
| 4 | 0:20 to 0:26 | Click **Why this offer?** (every candidate, filters, score contributions). Then click Accept on the offer card: **Watch it learn** panel shows the bars move for "This offer". | "Ask it why, and it shows its work. Say yes, and you watch it learn." | **Every choice explained. Every answer learned.** | Candidate table with 44.2% for parking |
| 5 | 0:26 to 0:34 | **Four placements.** Split screen of Jessica's flight order on desktop, four tiles appearing on the beat: cart (`/s/farway/cart`, Cart Boost), payment step (Pay Perk), confirmation (offer card), order status (`/s/farway/orders/:orderId`, "While you wait"). | "Four moments, one session: in the cart, at payment, after the order, and while you wait." | **Cart. Payment. Confirmation. Order status.** | Lounge pass, $28 (7.1%); Save $8 and add trip cover (10.9%, EV $2.40); SafeTrip Premium (1.8%); Airport transfer, fixed price, Zoomly Rides (2.1%) |
| 6 | 0:34 to 0:42 | **Jessica**, Shopper: *Jessica · returning (Business Traveler)*. Device **Desktop**, clock **8 AM, Tue**. `/s/farway`: confirmation for a $82.70 hotel basket, then a hard cut to the confirmation for 2 x Lisbon Return Flight ($918.52). | "Jessica flies for work. Tuesday, 8 AM, laptop open. Book a small hotel and she gets a streaming trial. Book two flights and the offer becomes full trip protection." | **Same shopper. Bigger basket. Different offer.** | $82.70: 30 days of StreamBox, free (1.6%); $918.52: SafeTrip Premium, full protection (8.9%, EV $3.56) |
| 7 | 0:42 to 0:50 | **Montage**, 2 s each, each a confirmation offer card with the controls bar visible. Sam: Mobile, 11 PM, Sat, `/s/threadline`, Marlow Parka. Lena: Desktop, 10 AM, Sun, `/s/pantrynow`, Fresh Stock-up. Jo: Tablet, 1 PM, Wed, `/s/voltcart`, Arc Laptop 14. Dev: Mobile, 8 PM, Fri, `/s/stagepass`, same cart as Ayush. | "A student at midnight. A family stocking up on Sunday. A bargain hunter at lunch. And Dev, brand new, no history at all, still gets something that fits." | Sam: **Student. Saturday, 11 PM.** Lena: **Family. Sunday morning.** Jo: **Bargain hunter. Wednesday lunch.** Dev: **Brand new. Zero history.** | Sam: Meal kit box, 50% off (6.2%). Lena: 30 days of StreamBox, free (1.5%). Jo: 2-year CareShield warranty (4.7%). Dev: Reserve parking near the venue (38.1%) |
| 8 | 0:50 to 0:56 | Back to Ayush's exact cart. Open the clock dialog and drag **Hour of day**: 9 AM, 8 PM, 2 AM; the P(accept) value in Why this offer? updates. Then tap the Device toggle: Mobile, Desktop, Tablet. | "Same cart, same offer. But at 9 AM it is a long shot, and on a tablet it is less likely than on his phone." | **Time and device change the odds.** | By hour (mobile): 9 AM 12.5%, 8 PM 44.2%, 2 AM 15.5%. By device (8 PM): mobile 44.2%, desktop 23.2%, tablet 13.7% |
| 9 | 0:56 to 1:02 | Side by side, Ayush, same cart, mobile, 8 PM Fri. Left: Privacy **Personalized**. Right: Privacy **Contextual only**. Both show the parking offer; the P(accept) values differ. | "Switch off his history and it still works: the same offer, chosen from the moment alone, with a little less confidence." | **Privacy on. Offer still fits.** | Personalized 44.2% (EV $5.31) vs Contextual only 39.1% (EV $4.69). Crowd-wide cost of all-contextual: about 4% of revenue, borderline |
| 10 | 1:02 to 1:08 | `/journey` with Ayush selected: "Ayush's journey" heading, timeline (newest first), "Offer mix shown", "What we have learned about Ayush" and the Affinity by offer and tag chart. | "Every order adds to his journey, so the next offer is a little sharper." | **His journey, in one page.** | Timeline entry for the parking offer he accepted |
| 11 | 1:08 to 1:16 | `/partner/stagepass`, Partner Console: Placements checkboxes, "Most offers one shopper sees per checkout", "Pause cart and payment offers above this abandon rate (%)", **Save guardrails**, Performance by placement table, Money flow diagram. | "Retailers stay in charge: choose the placements, cap the offers, and pause anything that makes shoppers abandon." | **Retailers set the rules.** | Abandonment guardrail: abandon rate 1.57% to 1.05% |
| 12 | 1:16 to 1:22 | `/studio`, Campaign Studio: fill the New campaign form, pick **Show in**, set Bid, click **Launch campaign**; cut to a store confirmation where the new offer can now appear; the campaign shows in "Campaigns you launched". | "Advertisers launch an offer, set a bid and a budget, and it is live within a second. They pay only when someone says yes." | **Live within a second.** | Studio copy: "It is live for shoppers within a second." Ranking = P(accept) x bid x quality |
| 13 | 1:22 to 1:27 | `/experiments`: pick a Scenario, click **Inspect**, the confidence sequence chart narrows and the verdict badge lands (Ship, Don't ship, No effect found or Keep running). | "Every change is tested on identical shoppers, with a test you can check as often as you like." | **Peek anytime. Still honest.** | Sequential test false-positive rate 0.014 over 1,000 simulated A/A streams |
| 14 | 1:27 to 1:31 | `/insights`: Key metrics row (Revenue / checkout, Accept rate, p95 latency), Drift panel, Off-policy evaluation. Lower third fades in. | "Learned models beat plain popularity, and the dashboards show it." | **Results from a simulated shopper crowd, not real-world sales.** | Logistic +0.24 ± 0.10 revenue per checkout over popularity (1.34); p95 latency 3.3 ms at 200 requests per second |
| 15 | 1:31 to 1:36 | White title card, purple wordmark, terminal strip below with three commands. | "The right offer, the second after you pay. Run it yourself." | **Transaction Moment Engine** / `make setup data train` · `make serve` · `make web` | None |

Caption timing check (0.3 s per word): the longest caption is scene 14 (10 words, needs 3.0 s, has 4 s). Scene 7 captions are 4 to 5 words in 2 s slots (needs 1.2 to 1.5 s). Scene 15 commands stay on screen for the full 5 s.

## 3. Social cut (20 s)

Keeps scenes **1, 3, 9, 12, 15**, trimmed.

| Time | From main scene | Trim |
|---|---|---|
| 0:00 to 0:02 | 1 | Hook as is, "You just paid. Now what?" |
| 0:02 to 0:09 | 3 | Ayush: skip the checkout steps, go store, Pay, confirmation offer (parking, 44.2%). VO: "Friday night, two arena tickets. It offers parking by the venue." |
| 0:09 to 0:14 | 9 | Personalized vs Contextual only side by side (44.2% vs 39.1%). Caption "Privacy on. Offer still fits." |
| 0:14 to 0:17 | 12 | Launch campaign click, "Live within a second." |
| 0:17 to 0:20 | 15 | Title card plus `make serve` · `make web`. Add a small footer: "Simulated shopper crowd." |

## 4. Journey of a profile: Ayush

What Ayush does from landing to Journey, and what the viewer should see change at each step.

1. **Landing (`/`).** Shopper picker set to *Ayush · returning (Concertgoer)*, Mobile, Time travel 8 PM Fri. The viewer sees the controls bar change: the clock button turns amber with a "travel" tag.
2. **Store (`/s/stagepass`).** He adds 2 x Arena Night Tour. The cart count in the store bar ticks to 2.
3. **Cart (`/s/stagepass/cart`).** A Cart Boost card appears under the line items. The viewer sees the first placement: an add-on picked for this cart.
4. **Checkout (`/s/stagepass/checkout`).** Contact, Shipping/Billing and Delivery steps tick to "completed" one by one. On the Payment step a Pay Perk appears with a switch.
5. **Pay.** The latency bar shows real per-stage timings, about a millisecond for the decision.
6. **Confirmation (`/s/stagepass/confirmation/:orderId`).** "Order confirmed", then the offer card: *Reserve parking near the venue*. **Why this offer?** opens the candidate table: parking at 44.2%, every other candidate and why it lost or was filtered.
7. **Accept.** **Watch it learn** appears: the "This offer" bar moves from before to after, tag bars grow, and the next ranking updates. A follow-up offer may appear on the confirmation page.
8. **Replay.** "Change the time to 09:00 and replay" drops the same parking offer to 12.5%. The viewer learns the engine reads the moment, not just the person.
9. **Order status (`/s/stagepass/orders/:orderId`).** "Track your order" opens the timeline and the "While you wait" offer, the fourth placement.
10. **Journey (`/journey`).** "Ayush's journey": the order and the parking offer sit at the top of the timeline, Offer mix shown counts it, and "What we have learned about Ayush" shows his affinity for the parking offer and its tags. This is the payoff shot: one person, one evening, a profile that is visibly sharper than when he arrived.

## 5. Capture notes

General:

- Reuse the pattern in `web/e2e/screenshots.spec.ts`: a single Playwright test gated by an env var (for example `VIDEO=1`), `page.setViewportSize`, `page.goto`, `getByTestId` and `getByRole` clicks, short `waitForTimeout` pauses before each shot. For motion, use Playwright's `recordVideo` context option at 1920x1080 instead of screenshots, or take a screenshot sequence per beat and cut them in the editor.
- Start from a fresh database before each persona so numbers match the claims table, run the API with `make serve` and the site with `make web`, and keep the policy on **Logistic regression**.
- Select shoppers with `page.getByLabel('Shopper').selectOption('shp_demo_ayush')` (also `shp_demo_jessica`, `shp_demo_sam`, `shp_demo_lena`, `shp_demo_jo`, `shp_demo_dev`). Policy: `getByLabel('Policy').selectOption('logistic')`. Privacy: `getByLabel('Privacy').selectOption('full' | 'contextual')`. Device: `getByRole('group', { name: 'Device' }).getByRole('button', { name: 'mobile' })`. Clock: click the clock button, then `getByRole('button', { name: 'Time travel' })`, `getByLabel('Hour of day').fill('20')`, `getByLabel('Weekday').selectOption({ label: 'Fri' })`.
- Phone and tablet scenes: capture at a phone or tablet viewport (for example 390x844 and 820x1180) and place the recording inside a device frame on the 1920x1080 canvas. Desktop scenes: capture at 1920x1080 directly.
- The app is light themed with a deep purple accent. Do not add dark overlays; title cards should use the same white and purple.
- Show obviously fictional placeholder data only: seeded shoppers, fictional stores and advertisers, placeholder contact, address and card values typed by the script (for example "Test Shopper", "123 Example St"). Never type a real name, address, email or card number on camera.

Per scene:

| # | How to capture |
|---|---|
| 1 | Reuse the end of scene 3's recording: crop to the phone frame as the `offer-card` test id becomes visible. |
| 2 | `page.goto('/')` at 1920x1080, wait 800 ms, slow pan in the editor. |
| 3 | Ayush setup as above at a phone viewport. `goto('/s/stagepass')`, click the Arena Night Tour add button twice (test id `add-sp_100`, confirmed in the catalog), click **View full cart**, wait for `cart-boost`, click **Go to checkout**, click `continue` three times, wait for `pay-perk`, click `pay`, wait for `latency-bar` then `offer-card`. |
| 4 | Click `why-toggle`, wait 900 ms, scroll `candidate-table` into view. Click `accept`, wait for `learn-diff`, scroll it into view. |
| 5 | Jessica at 1920x1080. Record four short clips: cart page with `cart-boost`, payment step with `pay-perk`, confirmation `offer-card`, then click `track-order` and record the order status page. Composite as four tiles. |
| 6 | Jessica, Desktop, 8 AM Tue. Two fresh runs: one with the Osaka City Package hotel (`add-fw_101`, $82.70), one with 2 x Lisbon Return Flight. Record the confirmation `offer-card` for each. |
| 7 | Four short runs, each persona at their own store, device and hour from the table, fresh database each. Record 2 s of the confirmation `offer-card` with the controls bar in frame. |
| 8 | Ayush cart at confirmation with Why this offer? open. Use the clock dialog `Hour of day` slider at 9, 20, 2 and the Device toggle; each change needs a new decision, so use "Place the same order again" (`replay-same`) after each setting, or rerun the flow per setting and cut on the beat. |
| 9 | Two runs of Ayush's flow, one with Privacy Personalized and one with Contextual only, recorded at the same phone viewport; composite side by side. |
| 10 | After scene 3 and 4 on the same database, `goto('/journey')`, wait for `timeline`, record a slow scroll to the Affinity chart. |
| 11 | `goto('/partner/stagepass')`, wait 1500 ms, record the Guardrails card, hover **Save guardrails**, scroll to Performance by placement and the `money-flow` diagram. |
| 12 | `goto('/studio')`, fill the `campaign-form` with a fictional advertiser and offer, choose Show in, click `launch`, wait for `campaign-table`. Then run one store checkout and record the confirmation. |
| 13 | `goto('/experiments')`, click the first **Inspect**, wait 1200 ms, record the chart and verdict badge. |
| 14 | `goto('/insights')`, wait 2500 ms (live stream), record the Key metrics row; if empty, click `run-crowd` first and wait for data. |
| 15 | Editor-only title card. |

## 6. Share copy

1. Six shoppers, five stores, three devices: the second after each one pays, one offer that actually fits, explained and learned from. Tested on a simulated shopper crowd, runnable on your laptop.
2. Parking for a Friday night concert, trip cover for a big flight, a warranty for a bargain laptop. Same engine, about a millisecond per decision, and it still works with shopper history switched off.
3. A post-purchase offer engine with the retailer and the advertiser in the loop: guardrails that pause offers when shoppers abandon, campaigns live within a second, and A/B tests you can peek at without fooling yourself.

## 7. Claims check

Every number in this script, and where it comes from. "Run data" means the measured runs supplied with the brief (fresh database per case, logistic policy, deterministic). Acceptance is simulated in all of them.

| Number used | Where | Source |
|---|---|---|
| About 0.5 to 1.1 ms per decision | Scene 2 | Run data (latency of those runs) |
| p95 3.3 ms at 200 requests per second | Scene 14 | README, Results, measured |
| Arena Night Tour $114.91, 2 tickets | Scene 3 | Run data (seeded catalogue price) |
| Ayush parking P(accept) 44.2%, EV $5.31 | Scenes 3, 4, 8, 9, social | Run data: p 0.4422, ev 5.306 |
| Lounge pass, $28: 7.1% | Scene 5 | Run data: p 0.0709 |
| Save $8 and add trip cover: 10.9%, EV $2.40 | Scene 5 | Run data: p 0.1092, ev 2.4013 |
| SafeTrip Premium on $459.26 flight: 1.8% | Scene 5 | Run data: p 0.0175 |
| Airport transfer, fixed price: 2.1% | Scene 5 | Run data: p 0.0209 |
| Hotel basket $82.70, StreamBox 1.6% | Scene 6 | Run data: p 0.0155, ev 0.3884 |
| Two flights $918.52, SafeTrip 8.9%, EV $3.56 | Scene 6 | Run data: p 0.0889, ev 3.5559 |
| Sam meal kit 6.2% | Scene 7 | Run data: p 0.0622 |
| Lena StreamBox 1.5% | Scene 7 | Run data: p 0.0148 |
| Jo CareShield 4.7% | Scene 7 | Run data: p 0.0468 |
| Dev parking 38.1% | Scene 7 | Run data: p 0.3811 |
| By hour 12.5%, 44.2%, 15.5% | Scenes 8, journey step 8 | Run data: p 0.1247, 0.4422, 0.1554 |
| By device 44.2%, 23.2%, 13.7% | Scene 8 | Run data: p 0.4422, 0.2318, 0.1373 |
| Contextual only 39.1%, EV $4.69 | Scene 9, social | Run data: p 0.3907, ev 4.688 |
| Privacy mode costs about 4% of revenue, borderline | Scene 9 | README: -0.07 ± 0.06 when everyone is contextual |
| Abandon rate 1.57% to 1.05% | Scene 11 | README: abandonment guardrail |
| Live within a second | Scene 12 | Campaign Studio page copy (not separately timed) |
| False-positive rate 0.014 over 1,000 A/A streams | Scene 13 | README: sequential test false positives |
| Logistic +0.24 ± 0.10 over popularity 1.34 | Scene 14 | README: learned model vs popularity (mean over 5 seeds, 95% interval) |

Verified after drafting: Arena Night Tour is `add-sp_100` and the $82.70 Farway hotel is Osaka City Package, `add-fw_101`. The on-screen numbers come from runs with the policy picker set to the logistic model, so set Policy to that before capture (the default Thompson policy explores and will not match). Still not verified: whether a follow-up offer appears after Ayush accepts in a given run, and the "live within a second" claim, which is the Studio page's own copy and was not timed. Product prices such as Arc Laptop 14 at $39.87 and Marlow Parka at $29.84 are seeded placeholder values, so avoid lingering on them on screen.
