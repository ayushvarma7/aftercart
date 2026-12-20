"""Builds the text-only walkthrough: video/work/walk/scenes.html (then render.mjs + ffmpeg).

Run:  python3 video/walkthrough/build.py        (needs stills and data.json from
      WALK=../video/work/walk npx playwright test e2e/walkthrough.spec.ts --project=desktop)
Every number on screen comes from data.json, which holds the real API responses of that capture.
"""

from __future__ import annotations

import json
import shutil
import statistics
from pathlib import Path

from engine import ACCENT, INK, LINE, MUTED, PURPLE, STAGE, SUNK, Page, esc

ROOT = Path(__file__).resolve().parent.parent
WALK = ROOT / "work" / "walk"
NM = ROOT.parent / "web" / "node_modules" / "@fontsource-variable"
DATA = json.loads((WALK / "data.json").read_text())
RECT, VPORT = DATA["rects"], DATA["viewport"]

for f, src in (("inter.woff2", NM / "inter/files/inter-latin-wght-normal.woff2"),
               ("jakarta.woff2", NM / "plus-jakarta-sans/files/plus-jakarta-sans-latin-wght-normal.woff2")):
    shutil.copy(src, WALK / f)

FONTS = """
@font-face{font-family:'Inter V';src:url(inter.woff2) format('woff2');font-weight:100 900}
@font-face{font-family:'Jakarta V';src:url(jakarta.woff2) format('woff2');font-weight:200 800}
"""
CSS = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1920px;height:1080px;overflow:hidden;background:#fff}}
body{{font-family:'Inter V',system-ui,sans-serif;color:{INK};font-feature-settings:'tnum','cv11','ss01'}}
#stage{{position:relative;width:1920px;height:1080px;overflow:hidden;
 background:radial-gradient(1200px 700px at 85% -10%,#efe6fb 0,transparent 60%),radial-gradient(900px 600px at -5% 110%,#f3ecfb 0,transparent 60%),#fbfaff}}
.abs{{position:absolute}}
.eyebrow{{font:700 26px/1 'Inter V';letter-spacing:.14em;text-transform:uppercase;color:{ACCENT}}}
.h1{{font:800 60px/1.06 'Jakarta V';letter-spacing:-.03em;color:{INK};text-wrap:balance}}
.h2{{font:800 46px/1.1 'Jakarta V';letter-spacing:-.025em;color:{INK}}}
.body{{font:500 36px/1.34 'Inter V';color:{MUTED};text-wrap:pretty}}
.tnum{{font-variant-numeric:tabular-nums}}
.card{{background:#fff;border-radius:28px;box-shadow:0 1px 2px rgba(29,27,46,.06),0 18px 50px rgba(60,20,110,.14);border:1px solid {LINE}}}
.vp{{overflow:hidden;position:absolute}}
.phone{{background:{INK};border-radius:68px;box-shadow:0 30px 80px rgba(60,20,110,.28)}}
.browser{{background:#fff;border-radius:22px;border:1px solid {LINE};box-shadow:0 30px 80px rgba(60,20,110,.22);overflow:hidden}}
.bbar{{height:46px;background:{SUNK};border-bottom:1px solid {LINE};display:flex;align-items:center;gap:9px;padding:0 18px}}
.bbar i{{width:13px;height:13px;border-radius:50%;background:#d8d0ea;display:block}}
.bbar b{{margin-left:14px;font:600 17px 'Inter V';color:{MUTED};background:#fff;border-radius:9px;padding:6px 16px;border:1px solid {LINE}}}
.pill{{display:inline-block;font:700 24px/1 'Inter V';letter-spacing:.02em;border-radius:999px;padding:11px 20px;background:{SUNK};color:{PURPLE}}}
.ring{{border:6px solid {ACCENT};border-radius:20px;box-shadow:0 0 0 3000px rgba(29,27,46,.42),0 0 28px rgba(123,44,191,.7)}}
.ringsoft{{border:6px solid {ACCENT};border-radius:20px;box-shadow:0 0 24px rgba(123,44,191,.6)}}
img{{display:block}}
"""

p = Page()
add = p.add
TICKS: list[float] = []


# ---------------------------------------------------------------- data helpers
def dec(label: str) -> dict:
    for d in DATA["decisions"]:
        if d["label"] == label:
            return d
    raise KeyError(label)


def offer(label: str) -> dict:
    return dec(label)["res"]["offer"]


# variants: side-effect free what-ifs
def vres(k: str) -> dict:
    return DATA["variants"][k]["res"]


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def cand(label: str, offer_id: str) -> dict | None:
    for c in dec(label)["res"]["explanation"]["candidates"]:
        if c["offer_id"] == offer_id:
            return c
    return None


def basket(label: str) -> float:
    return sum(i["price"] * i["qty"] for i in dec(label)["req"]["items"])


# ---------------------------------------------------------------- text blocks
def words(*s: str) -> int:
    return sum(len(x.split()) for x in s)


def beat(x, y, w, eyebrow, title, body, a, b, cls="h1", effect="rise"):
    """Headline block. Shown at least 0.3 s per word plus a 1.2 s read margin."""
    need = 0.3 * words(title, body) + 1.2
    TICKS.append(a + 0.1)
    assert b - a >= need - 1e-6, f"beat too short ({b-a:.1f}s < {need:.1f}s): {title}"
    inner = f'<div class="eyebrow">{esc(eyebrow)}</div>'
    inner += f'<div class="{cls}" style="margin-top:16px">{title}</div>'
    if body:
        inner += f'<div class="body" style="margin-top:20px">{body}</div>'
    add(p.box(x, y, w, 0, inner, anim=p.anim(a, b, effect)))


def logo():
    add(p.box(48, 26, 0, 0,
              '<svg width="34" height="34" viewBox="0 0 32 32" style="vertical-align:middle"><rect width="32" height="32" rx="8" fill="#8f27d4"/>'
              '<circle cx="16" cy="16" r="7" fill="none" stroke="#fff" stroke-width="3"/><circle cx="16" cy="16" r="2.5" fill="#fff"/></svg>'
              f'<span style="margin-left:12px;font:800 26px \'Jakarta V\';letter-spacing:-.02em;vertical-align:middle">After<span style="color:{PURPLE}">cart</span></span>',
              anim=p.anim(0.2, 1e4, "fade", 0.6, 0.01)))


# ---------------------------------------------------------------- screens
OLD_LOGO = {'d-experiments', 'd-home', 'd-insights', 'd-journey', 'd-partner', 'd-studio-form'}


class Screen:
    """A screenshot shown in a clipped area, with optional zoom and spotlight rings."""

    def __init__(self, x, y, w, h, shot_w, shot_h, radius=0):
        self.x, self.y, self.w, self.h = x, y, w, h
        self.k = w / shot_w
        self.sw, self.sh = shot_w, shot_h
        self.radius = radius

    def show(self, name, a, b, zoom=None, rings=(), effect="fade"):
        """zoom=(scale, focus_x, focus_y, t_start, t_len) with focus in screenshot px."""
        k = self.k
        inner = f'<img src="{name}.png" style="width:{self.w}px;height:{self.sh * k:.1f}px">'
        if name in OLD_LOGO:  # captured before the rename: cover the old wordmark with the new one
            inner += (f'<div class="abs" style="left:{122 * k:.1f}px;top:{14 * k:.1f}px;width:{186 * k:.1f}px;height:{36 * k:.1f}px;background:#fff;'
                      f'display:flex;align-items:center;padding-left:{4 * k:.1f}px;box-sizing:border-box;'
                      f'font:800 {18 * k:.2f}px \'Jakarta V\';letter-spacing:-.02em;color:#1d1b2e;white-space:nowrap">'
                      f'After<span style="color:#5b0e9e">cart</span></div>')
        for key, ra, rb, spot in rings:
            r = RECT[name].get(key)
            if not r:
                continue
            pad = 10
            style = (f"left:{(r['x'] - pad) * k:.1f}px;top:{(r['y'] - pad) * k:.1f}px;"
                     f"width:{(r['w'] + 2 * pad) * k:.1f}px;height:{(r['h'] + 2 * pad) * k:.1f}px;")
            cls = "ring" if spot else "ringsoft"
            inner += f'<div class="abs {cls}" style="{style}{p.anim(a + ra, a + rb, "pop", 0.45, 0.35)}"></div>'
        if zoom:
            z, fx, fy, zs, zl = zoom
            origin = f"{fx * k:.1f}px {fy * k:.1f}px"
            style = p.custom(a + zs, zl, [(0, "transform:scale(1)"), (zl, f"transform:scale({z})")])
            inner = f'<div class="abs" style="left:0;top:0;width:{self.w}px;height:{self.sh * k:.1f}px;transform-origin:{origin};{style}">{inner}</div>'
        r = f"border-radius:{self.radius}px;" if self.radius else ""
        add(f'<div class="vp" style="left:{self.x}px;top:{self.y}px;width:{self.w}px;height:{self.h}px;{r}'
            f'{p.anim(a, b, effect, 0.5, 0.4)}">{inner}</div>')


def phone(a, b, x=150, y=92, h=846):
    """Phone bezel; returns a Screen for the 390x844 captures."""
    w = round(h * 390 / 844)
    add(p.box(x - 14, y - 14, w + 28, h + 28, "", "phone", anim=p.anim(a, b, "left", 0.7, 0.4)))
    add(p.box(x + w / 2 - 70, y - 4, 140, 22, "", "", f"background:{INK};border-radius:12px;z-index:5;" + p.anim(a, b, "fade", 0.7, 0.4)))
    return Screen(x, y, w, h, 390, 844, 54)


def browser(a, b, x=60, y=76, w=1240, url="app.local"):
    h = round(w * 720 / 1280)
    add(p.box(x, y, w, h + 46,
              f'<div class="bbar"><i></i><i></i><i></i><b>{url}</b></div>', "browser", anim=p.anim(a, b, "rise", 0.7, 0.4)))
    return Screen(x, y + 46, w, h, 1280, 720)


# ---------------------------------------------------------------- chapter cover
def chapter(t: float, title: str, big: bool = False, sub: str = "") -> float:
    """Purple wipe with a title and, when given, one explaining line. Returns the time content may start."""
    hold = 2.6 if big else 0.95
    if sub:
        hold = max(hold, 0.3 * len(sub.split()) + 1.1)
    TICKS.append(t + 0.38)
    dur = 0.38 + hold + 0.4
    frames = [(0, "transform:translateX(-101%)"), (0.38, "transform:translateX(0)"),
              (0.38 + hold, "transform:translateX(0)"), (dur, "transform:translateX(101%)")]
    size = 118 if big else (112 if sub else 150)
    top = 360 if big else (330 if sub else 430)
    subhtml = (f'<div style="font:500 50px/1.3 \'Inter V\';color:#e6d3fa;margin-top:34px;max-width:1400px">{esc(sub)}</div>' if sub else "")
    inner = (f'<div class="abs" style="left:170px;top:{top}px;width:1580px;{p.anim(t + 0.3, t + 0.38 + hold + 0.05, "rise", 0.45, 0.25)}">'
             f'<div style="font:800 {size}px/1.04 \'Jakarta V\';letter-spacing:-.04em;color:#fff">{esc(title)}</div>{subhtml}</div>')
    add(f'<div class="abs" style="left:0;top:0;width:1920px;height:1080px;background:linear-gradient(120deg,#3c0768,#5b0e9e 55%,#7b2cbf);'
        f'z-index:50;{p.custom(t, dur, frames)}">{inner}</div>')
    return t + 0.38 + hold + 0.05


# ================================================================== SCENES
def kinetic(y, parts, a, step, end, size=170):
    """Centered kinetic headline: parts = [(text, color)], one word at a time."""
    spans, i = [], 0
    for text, color in parts:
        for w in text.split():
            st = p.anim(a + i * step, end, "rise", 0.5, 0.45)
            spans.append(f'<span style="display:inline-block;margin:0 .14em;color:{color};{st}">{esc(w)}</span>')
            i += 1
    add(f'<div class="abs" style="left:0;top:{y}px;width:1920px;text-align:center;font:800 {size}px/1.05 \'Jakarta V\';letter-spacing:-.04em">{"".join(spans)}</div>')


def bar_row(label, frac, a, value_html, w=440, color=ACCENT, hl=False):
    """One labeled horizontal bar that fills at time a."""
    fill = p.custom(a, 0.9, [(0, "width:0%"), (0.9, f"width:{100 * frac:.2f}%")])
    return (f'<div style="margin:20px 0"><div style="display:flex;justify-content:space-between;font:{"800" if hl else "600"} 28px \'Inter V\';color:{INK}">'
            f'<span>{esc(label)}</span><span class="tnum">{value_html}</span></div>'
            f'<div style="height:22px;background:{SUNK};border-radius:11px;margin-top:10px;width:{w}px;overflow:hidden">'
            f'<div style="height:22px;border-radius:11px;background:{color};{fill}"></div></div></div>')


t = 0.0
# ---- cold open + title
kinetic(250, [("You're about to place an order.", INK)], 0.5, 0.28, 6.0, size=108)
kinetic(470, [("Suddenly, here's something you might like.", PURPLE)], 2.5, 0.3, 6.4, size=108)
t = 6.8
add(p.box(0, 270, 1920, 0,
          '<svg width="96" height="96" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#8f27d4"/><circle cx="16" cy="16" r="7" fill="none" stroke="#fff" stroke-width="3"/><circle cx="16" cy="16" r="2.5" fill="#fff"/></svg>',
          style="text-align:center", anim=p.anim(t, t + 5.0, "pop", 0.6, 0.5)))
add(p.box(0, 410, 1920, 0,
          f'<div style="font:800 118px/1 \'Jakarta V\';letter-spacing:-.04em">After<span style="color:{PURPLE}">cart</span></div>'
          f'<div class="body" style="margin-top:34px;font-size:44px">How a checkout becomes the right offer, in milliseconds.</div>',
          style="text-align:center", anim=p.anim(t + 0.5, t + 5.0, "rise", 0.7, 0.5)))
t += 5.0
LOGO_FROM = t

AY = "ayush"

# ---- 1 Cart (phone)
s = t + 0.2
cart_boost = offer(f"{AY}:cart")
ph = phone(s, s + 15)
ph.show("p-store", s + 0.2, s + 6.2, rings=[("add", 3.2, 5.6, True)])
ph.show("p-cart", s + 5.8, s + 15, zoom=(1.35, 195, 430, 1.6, 2.5), rings=[("boost", 2.4, 8.6, True)])
beat(760, 300, 1020, "Let's look at the shopper's side", "Ayush opens Stagepass.", "Friday, 8 PM, on his phone. Two Arena Night Tour tickets.", s + 0.6, s + 6.2)
beat(760, 300, 1020, "Placement 1 · Cart Boost", "A small add-on, picked for this cart.",
     f"{esc(cart_boost['title'])}. One tap to add it.", s + 6.6, s + 14.6)
t = s + 15

# ---- 2 Checkout (phone)
s = chapter(t, "A deal at the payment step", sub="While he enters his card, one more offer appears.")
perk = offer(f"{AY}:payment")
ph = phone(s, s + 14)
ph.show("p-checkout", s + 0.2, s + 5.2)
ph.show("p-pay", s + 4.8, s + 14, zoom=(1.25, 195, 520, 1.4, 2.5), rings=[("perk", 2.2, 8.6, True)])
beat(760, 300, 1020, "Checkout", "Four quick steps.", "Contact, billing, delivery, payment. Nothing new to learn.", s + 0.6, s + 5.2)
beat(760, 300, 1020, "Placement 2 · Pay Perk", f"Save ${perk['discount']:.0f} if he takes the offer.",
     "The advertiser funds the discount. The choice is his.", s + 5.6, s + 13.6)
t = s + 14

# ---- 3 Offer (phone)
s = chapter(t, "The moment after paying", sub="The page says it is choosing one offer. Here is what he sees.")
conf = dec(f"{AY}:confirmation")["res"]
ph = phone(s, s + 15)
ph.show("p-processing", s + 0.2, s + 4.8)
ph.show("p-confirm", s + 4.4, s + 15, zoom=(1.3, 195, 700, 1.5, 2.5), rings=[("offer", 2.5, 10.2, True)])
beat(760, 300, 1020, "The moment after paying", "He taps Pay.", "Behind the spinner, the engine chooses one offer.", s + 0.6, s + 5.2)
beat(760, 300, 1020, "Placement 3 · Confirmation", "One offer, chosen for this moment.",
     f"{esc(conf['offer']['title'])}. Predicted chance he takes it: {pct(conf['p_accept'], 0)}.", s + 5.8, s + 14.6)
t = s + 15

# ---- 4 Everywhere
s = chapter(t, "The same engine, in four places", sub="Cart, payment, confirmation and order status, for every kind of shopper.")
a0 = s
add(p.box(0, 24, 1920, 0, '<div class="h1" style="text-align:center;font-size:56px">Four moments. Same engine.</div>',
          anim=p.anim(a0 + 0.2, a0 + 9.4, "rise", 0.6, 0.5)))
tiles = [("d-jess-cart", "1 · Cart", "jessica:cart"), ("d-jess-pay", "2 · Payment", "jessica:payment"),
         ("d-jess-confirm", "3 · Confirmation", "jessica:confirmation"), ("d-jess-status", "4 · Order status", "jessica:order_status")]
pos = [(170, 120), (1030, 120), (170, 560), (1030, 560)]
for i, ((name, lab, dl), (x, y)) in enumerate(zip(tiles, pos)):
    ta = a0 + 0.8 + i * 1.8
    ot = esc(dec(dl)["res"]["offer"]["title"])
    add(p.box(x, y, 720, 405, f'<img src="{name}.png" style="width:720px;height:405px">', "card",
              "overflow:hidden;padding:0;border-radius:20px", p.anim(ta, a0 + 9.4, "rise", 0.6, 0.5)))
    add(p.box(x + 18, y + 16, 0, 0, f'<span class="pill" style="background:{PURPLE};color:#fff">{lab}</span>', anim=p.anim(ta + 0.3, a0 + 9.4, "pop", 0.4, 0.4)))
    add(p.box(x, y + 405 - 70, 720, 70, f'<div style="padding:0 24px;line-height:70px;font:700 30px \'Inter V\';color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{ot}</div>',
              "", f"background:linear-gradient(90deg,{PURPLE},{ACCENT});border-radius:0 0 20px 20px", p.anim(ta + 0.8, a0 + 9.4, "fade", 0.4, 0.4)))
t = a0 + 9.8

b0 = t


def crop_card(x, y, w, name, rect_key, head, sub, a, b, big=True):
    r = RECT[name][rect_key]
    pad = 16
    sc = (w - 2 * 24) / (r["w"] + 2 * pad)
    ch = (r["h"] + 2 * pad) * sc
    img = (f'<div style="width:{w - 48}px;height:{ch:.0f}px;overflow:hidden;border-radius:16px;position:relative;background:#fff;border:1px solid {LINE}">'
           f'<img src="{name}.png" style="position:absolute;width:{1280 * sc:.1f}px;left:{-(r["x"] - pad) * sc:.1f}px;top:{-(r["y"] - pad) * sc:.1f}px"></div>')
    add(p.box(x, y, w, 0, f'<div style="padding:24px">{img}<div style="font:800 {34 if big else 36}px \'Jakarta V\';margin-top:18px;letter-spacing:-.02em">{head}</div>'
              f'<div style="font:600 28px \'Inter V\';color:{MUTED};margin-top:8px">{sub}</div></div>', "card", "padding:0", p.anim(a, b, "rise", 0.6, 0.5)))


t = b0

# two shoppers, two screens
c1 = t
jc = dec("jessica:confirmation")["res"]
jo = dec("jessica:order_status")["res"]
add(p.box(0, 90, 1920, 0, '<div class="h1" style="text-align:center;font-size:58px">Two shoppers. Same moment. Different offers.</div>',
          anim=p.anim(c1, c1 + 10, "rise", 0.6, 0.5)))
ph = phone(c1 + 0.4, c1 + 10, x=330, y=250, h=620)
ph.show("p-confirm", c1 + 0.6, c1 + 10, rings=[("offer", 1.5, 9.0, False)])
br = browser(c1 + 1.0, c1 + 10, x=760, y=250, w=1040, url="app.local/farway")
br.show("d-jess-confirm", c1 + 1.2, c1 + 10, rings=[("offer", 2.0, 9.0, False)])
add(p.box(190, 900, 580, 0,
          f'<div style="font:800 34px \'Jakarta V\';letter-spacing:-.02em">Ayush · phone · Fri 8 PM</div>'
          f'<div style="font:600 28px \'Inter V\';color:{MUTED};margin-top:6px">{esc(conf["offer"]["title"])} · {pct(conf["p_accept"])}</div>',
          anim=p.anim(c1 + 2.0, c1 + 10, "rise", 0.5, 0.5)))
add(p.box(760, 900, 1040, 0,
          f'<div style="font:800 34px \'Jakarta V\';letter-spacing:-.02em">Jessica · laptop · Tue 8 AM · one flight, $459.26</div>'
          f'<div style="font:600 28px \'Inter V\';color:{MUTED};margin-top:6px">{esc(jc["offer"]["title"])} · {pct(jc["p_accept"])}'
          f'<br>Later, on order status: {esc(jo["offer"]["title"])} · {pct(jo["p_accept"])}</div>',
          anim=p.anim(c1 + 3.0, c1 + 10, "rise", 0.5, 0.5)))
t = c1 + 10.4

# a guest books two flights and takes an offer
g0 = t
gacc = next(d for d in DATA["decisions"] if d["label"] == "jessica-accept:confirmation")["res"]
gfb = next(f for f in DATA["feedback"] if f["label"] == "jessica-accept" and f["req"]["outcome"] == "accept")["res"]["diff"]
br = browser(g0, g0 + 7.2, url="app.local/farway")
br.show("d-jess2-confirm", g0 + 0.2, g0 + 7.2, rings=[("offer", 2.5, 6.6, False)])
beat(1360, 260, 520, "A different shopper", "Jessica books two flights as a guest.",
     f"{esc(gacc['offer']['title'])}: {pct(gacc['p_accept'])} chance. She takes it.", g0 + 0.6, g0 + 6.9, cls="h2")
br = browser(g0 + 7.4, g0 + 14.0, url="app.local/farway")
br.show("d-jess2-learn", g0 + 7.6, g0 + 14.0, rings=[("diff", 1.5, 5.4, False)])
beat(1360, 260, 520, "She accepted", "Her profile moves right away.",
     f"For this offer, her score goes from {gfb['shopper']['before']:.2f} to {gfb['shopper']['after']:.2f}.", g0 + 7.8, g0 + 13.7, cls="h2")
t = g0 + 14.4

# ---- 5 Signals
s = chapter(t, "Now, how it happens behind the offer", big=True)
br = browser(s, s + 7.2, url="app.local/journey")
br.show("d-journey", s + 0.3, s + 7.2, zoom=(1.3, 330, 300, 1.5, 2.5), rings=[("timeline", 3.0, 6.4, False)])
beat(1360, 300, 520, "What it knows", "His history, plus the moment.",
     "Past orders, what he accepted, what he ignored.", s + 0.7, s + 6.9, cls="h2")
a1 = s + 7.6


def vres(k: str) -> dict:
    return DATA["variants"][k]["res"]


AO = vres("personal")["offer"]["offer_id"]
AOT = vres("personal")["offer"]["title"]


def pval(k):
    for c in vres(k)["explanation"]["candidates"]:
        if c["offer_id"] == AO:
            return c["p"] if c.get("p") is not None else 0.0
    return 0.0


groups = [
    ("Time of day", [("9 AM", "9am"), ("8 PM", "personal"), ("2 AM", "2am")]),
    ("Device", [("Mobile", "personal"), ("Desktop", "desktop"), ("Tablet", "tablet")]),
    ("Privacy", [("Personalized", "personal"), ("Contextual", "contextual")]),
]
add(p.box(80, 100, 1760, 0, f'<div class="eyebrow">Same cart, same offer</div><div class="h1" style="margin-top:14px;font-size:58px">{esc(AOT)}: how likely is he to take it?</div>',
          anim=p.anim(a1, a1 + 12.5, "rise", 0.6, 0.5)))
top = max(pval(l) for _, g in groups for _, l in g) or 1.0
for gi, (gname, rows) in enumerate(groups):
    ga = a1 + 1.0 + gi * 3.3
    inner = f'<div class="eyebrow" style="font-size:24px">{gname}</div>'
    for ri, (rl, lab) in enumerate(rows):
        v = pval(lab)
        inner += bar_row(rl, v / top, ga + 0.7 + ri * 0.5, p.counter(ga + 0.7 + ri * 0.5, 0.9, 0, 100 * v, 1, "%"), w=470, hl=(ri == 1 and gi < 2))
    add(p.box(80 + gi * 600, 300, 540, 0, inner, "card", "padding:30px 34px", p.anim(ga, a1 + 12.5, "rise", 0.6, 0.5)))
sig_p = vres("personal")["explanation"]["signals_used"]
sig_c = vres("contextual")["explanation"]["signals_used"]
chips = lambda L, col: "".join(f'<span class="pill" style="margin:6px 8px 6px 0;font-size:22px;background:{col}">{esc(x)}</span>' for x in L)
add(p.box(80, 720, 1760, 0,
          f'<div style="font:700 24px \'Inter V\';color:{MUTED};margin-bottom:6px;letter-spacing:.1em">PERSONALIZED USES</div>{chips(sig_p, SUNK)}'
          f'<div style="font:700 24px \'Inter V\';color:{MUTED};margin:14px 0 6px;letter-spacing:.1em">CONTEXTUAL ONLY USES</div>{chips(sig_c, "#e9f7ef")}',
          anim=p.anim(a1 + 8.0, a1 + 12.5, "rise", 0.6, 0.5)))
t = a1 + 12.9

# ---- How does the engine decide?
s = chapter(t, "How does the engine decide who gets which offer?", big=True)
TITLES: dict[str, str] = {}
for d_ in DATA["decisions"]:
    for c_ in d_["res"]["explanation"]["candidates"]:
        TITLES[c_["offer_id"]] = c_["title"]
    if d_["res"].get("offer"):
        TITLES[d_["res"]["offer"]["offer_id"]] = d_["res"]["offer"]["title"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
def hr(h):
    return f"{(h % 12) or 12} {'AM' if h < 12 else 'PM'}"
trio = [("Ayush", f"{AY}:confirmation"), ("Jessica", "jessica-accept:confirmation"), ("Jo", "jo:confirmation")]
E1 = s + 9.4
add(p.box(0, 70, 1920, 0, '<div class="h1" style="text-align:center;font-size:56px">Same engine. Three shoppers. Three different picks.</div>',
          anim=p.anim(s, E1, "rise", 0.6, 0.5)))
for i, (nm, lab) in enumerate(trio):
    d_ = dec(lab)
    r_, q_ = d_["res"], d_["req"]
    ct = q_["client_time"]
    basket_ = sum(i_["price"] * i_["qty"] for i_ in q_["items"])
    n_all = len(r_["explanation"]["candidates"])
    n_el = sum(1 for c_ in r_["explanation"]["candidates"] if c_["eligible"])
    o_ = r_["offer"]
    x = 90 + i * 600
    row = lambda k, v: f'<div style="font:700 22px \'Inter V\';letter-spacing:.1em;color:{MUTED};margin-top:26px">{k}</div><div style="font:700 32px/1.2 \'Inter V\';margin-top:6px">{v}</div>'
    a_ = s + 0.8 + i * 0.25
    add(p.box(x, 200, 540, 0,
              f'<div class="h2" style="color:{PURPLE}">{nm}</div>'
              f'<div style="font:600 28px \'Inter V\';color:{MUTED};margin-top:8px">{q_["device"].capitalize()} · {DAYS[ct["weekday"]]} {hr(ct["local_hour"])} · ${basket_:,.2f} basket</div>',
              "card", "padding:30px 34px;height:760px", p.anim(a_, E1, "rise", 0.6, 0.5)))
    inner = row("1 · ELIGIBILITY", f"{n_el} of {n_all} offers pass the filters")
    add(p.box(x + 34, 380, 470, 0, inner, anim=p.anim(s + 2.0, E1, "rise", 0.5, 0.5)))
    add(p.box(x + 34, 500, 470, 0, row("2 · PREDICTED CHANCE", f"{pct(r_['p_accept'])} from shopper, device, hour and basket"), anim=p.anim(s + 3.6, E1, "rise", 0.5, 0.5)))
    add(p.box(x + 34, 700, 470, 0,
              row("3 · EXPECTED VALUE", f"{pct(r_['p_accept'])} x ${o_['payout']:.0f} payout = <span style='color:{PURPLE}'>${r_['expected_value']:.2f}</span>"),
              anim=p.anim(s + 5.2, E1, "rise", 0.5, 0.5)))
    add(p.box(x + 34, 850, 470, 0,
              f'<div style="font:800 34px/1.15 \'Jakarta V\';letter-spacing:-.02em;color:{INK}">{esc(o_["title"])}</div>',
              anim=p.anim(s + 6.8, E1, "pop", 0.5, 0.5)))
t = E1 + 0.4

# what moved each score
m0 = t
E2 = m0 + 7.0
add(p.box(0, 70, 1920, 0, '<div class="h1" style="text-align:center;font-size:56px">What moved each score</div>', anim=p.anim(m0, E2, "rise", 0.6, 0.5)))
for i, (nm, lab) in enumerate(trio):
    ex = dec(lab)["res"]["explanation"]
    cs = sorted(ex["contributions"], key=lambda c: -abs(c["value"]))[:4]
    mx = max(abs(c["value"]) for c in cs) or 1
    inner = f'<div class="h2" style="color:{PURPLE}">{nm}</div>'
    for j, c in enumerate(cs):
        inner += bar_row(c["feature"].replace("_", " "), abs(c["value"]) / mx, m0 + 1.0 + i * 0.3 + j * 0.4, f'{c["value"]:+.2f}', w=470,
                         color="#10b981" if c["value"] >= 0 else "#f59e0b")
    add(p.box(90 + i * 600, 200, 540, 0, inner, "card", "padding:30px 34px;height:700px", p.anim(m0 + 0.5 + i * 0.25, E2, "rise", 0.6, 0.5)))
add(p.box(90, 930, 1740, 0, f'<div style="font:600 30px \'Inter V\';color:{MUTED}">Green raises the chance, orange lowers it. The offer with the highest chance times payout wins.</div>',
          anim=p.anim(m0 + 3.4, E2, "fade", 0.6, 0.5)))
t = E2 + 0.4

# learning from accepts and ignores
l0 = t
E3 = l0 + 9.0
acc = next(f for f in DATA["feedback"] if f["label"] == "jessica-accept" and f["req"]["outcome"] == "accept")["res"]["diff"]
ign = next(f for f in DATA["feedback"] if f["label"] == "jo" and f["req"]["outcome"] == "ignore")["res"]["diff"]
def nice(i_):
    return esc(TITLES.get(i_, i_.replace("_", " ")))
def learn_card(x, head, df, col, a):
    rb = df["ranking_before"][0]
    rn = df["next_ranking_preview"][0]
    tags = ", ".join(f"{k} {v:+.2f}" for k, v in list(df["shopper"]["tags"].items())[:3])
    inner = (f'<div class="eyebrow" style="color:{col}">{head}</div>'
             f'<div class="h2" style="margin-top:14px">{nice(df["offer_id"])}</div>'
             f'<div style="font:600 30px/1.3 \'Inter V\';color:{MUTED};margin-top:18px">Her score for it: {df["shopper"]["before"]:.2f} to <b style="color:{INK}">{df["shopper"]["after"]:+.2f}</b></div>'
             f'<div style="font:600 30px/1.3 \'Inter V\';color:{MUTED};margin-top:10px">Tags: {esc(tags)}</div>'
             f'<div style="font:600 30px/1.3 \'Inter V\';color:{MUTED};margin-top:10px">Next ranking, first place: <b style="color:{INK}">{nice(rn["offer_id"])}</b>, expected value ${rn["ev"]:.2f}</div>')
    add(p.box(x, 270, 800, 0, inner.replace("Her score", "The shopper's score"), "card", "padding:34px 40px;height:560px", p.anim(a, E3, "rise", 0.6, 0.5)))
add(p.box(0, 70, 1920, 0, '<div class="h1" style="text-align:center;font-size:56px">Then it learns from every answer.</div>', anim=p.anim(l0, E3, "rise", 0.6, 0.5)))
learn_card(100, "When a shopper accepts", acc, "#10b981", l0 + 1.0)
learn_card(1020, "When a shopper ignores", ign, "#f59e0b", l0 + 2.6)
add(p.box(100, 880, 1720, 0, f'<div style="font:600 30px \'Inter V\';color:{MUTED}">The next decision for the same shopper already reflects it.</div>', anim=p.anim(l0 + 5.0, E3, "fade", 0.6, 0.5)))
t = E3 + 0.4

# ---- 6 Decision: laptop frame, then wide readable panels
s = t + 0.2
cands = dec(f"{AY}:confirmation")["res"]["explanation"]["candidates"]
elig = [c for c in cands if c["eligible"]]
filt = [c for c in cands if not c["eligible"]]
br = browser(s, s + 6.4, url="app.local/why-this-offer")
br.show("d-why", s + 0.2, s + 6.4, rings=[("table", 1.6, 5.8, False)])
beat(1360, 300, 520, "Step 1 · Candidates", f"{len(cands)} offers considered.", "Why this offer? lists every one.", s + 0.6, s + 6.0, cls="h2")
# B: every filter reason, wide
b1 = s + 6.6
half = (len(filt) + 1) // 2
def frow(c):
    return (f'<div style="padding:11px 0;border-bottom:1px solid {LINE}"><div style="font:700 29px \'Inter V\';color:{INK}">{esc(c["title"])}</div>'
            f'<div style="font:600 25px \'Inter V\';color:#b42318;margin-top:3px">{esc(c.get("filter_reason") or c.get("filter_code") or "")}</div></div>')
cols = "".join(f'<div style="width:800px">{"".join(frow(c) for c in part)}</div>' for part in (filt[:half], filt[half:]))
add(p.box(80, 96, 1760, 0,
          f'<div class="eyebrow">Step 2 · Filters</div><div class="h1" style="margin-top:8px;font-size:48px">{len(filt)} offers do not qualify. Here is why.</div>',
          anim=p.anim(b1, b1 + 7.2, "rise", 0.6, 0.5)))
add(p.box(80, 352, 1760, 0, f'<div style="display:flex;gap:60px">{cols}</div>', "card", "padding:22px 44px", p.anim(b1 + 0.8, b1 + 7.2, "rise", 0.6, 0.5)))
add(p.box(80, 212, 1760, 0,
          f'<div style="font:700 26px \'Inter V\';letter-spacing:.1em;color:{MUTED}">STILL ELIGIBLE ({len(elig)})</div><div style="margin-top:8px">'
          + "".join(f'<span class="pill" style="margin:6px 10px 6px 0;font-size:26px">{esc(c["title"])}</span>' for c in elig) + '</div>',
          anim=p.anim(b1 + 0.6, b1 + 7.2, "rise", 0.6, 0.5)))
# C: scores
c2 = b1 + 7.6
ranked = sorted([c for c in elig if c.get("ev") is not None], key=lambda c: -c["ev"])[:5]
top_ev = max((c["ev"] for c in ranked), default=1) or 1
sc = '<div class="eyebrow">Step 3 · Scores</div><div class="h1" style="margin:14px 0 14px;font-size:58px">Chance he accepts, times what it earns.</div>'
for i, c in enumerate(ranked):
    sc += bar_row(c["title"], c["ev"] / top_ev, c2 + 1.0 + i * 0.35, f'{pct(c["p"])} · ${c["ev"]:.2f}', w=1600, hl=(i == 0))
add(p.box(160, 130, 1600, 0, sc, anim=p.anim(c2, c2 + 5.8, "rise", 0.6, 0.5)))
# D: the pick
d2 = c2 + 6.2
contrib = sorted(dec(f"{AY}:confirmation")["res"]["explanation"]["contributions"], key=lambda c: -abs(c["value"]))[:4]
cm = max((abs(c["value"]) for c in contrib), default=1) or 1
pk = (f'<div class="eyebrow">Step 4 · The pick</div><div class="h1" style="margin:14px 0 8px;font-size:64px">{esc(conf["offer"]["title"])}</div>'
      f'<div class="body" style="font-size:36px">{pct(conf["p_accept"])} chance · ${conf["expected_value"]:.2f} expected value</div>'
      f'<div style="font:700 26px \'Inter V\';letter-spacing:.1em;color:{MUTED};margin-top:34px">SIGNALS THAT MOVED THE SCORE</div>')
for i, c in enumerate(contrib):
    pk += bar_row(c["feature"].replace("_", " "), abs(c["value"]) / cm, d2 + 1.0 + i * 0.35, f'{c["value"]:+.2f}', w=1600, color="#10b981" if c["value"] >= 0 else "#f59e0b")
add(p.box(160, 150, 1600, 0, pk, anim=p.anim(d2, d2 + 5.8, "rise", 0.6, 0.5)))
t = d2 + 6.2

# ---- 7 Milliseconds
s = chapter(t, "How long does the decision take?", sub="Four stages, timed on a real decision, against a 50 ms budget.")
tm = conf["timings_ms"]
tot = sum(tm.get(k, 0) for k, _, _ in STAGE)
BUDGET = 50.0
TW, TX = 1680, 120
END7 = s + 17.2
add(p.box(TX, 90, TW, 0, '<div class="eyebrow">The clock</div><div class="h1" style="margin-top:14px;font-size:64px">One real decision, stage by stage.</div>',
          anim=p.anim(s + 0.3, END7, "rise", 0.6, 0.5)))
ya = 330
add(p.box(TX, ya - 52, TW, 0, f'<div style="font:700 30px \'Inter V\';color:{MUTED}">Against the {BUDGET:.0f} ms budget</div>', anim=p.anim(s + 1.0, END7, "fade", 0.5, 0.5)))
add(p.box(TX, ya, TW, 56, "", "", f"background:{SUNK};border-radius:14px;border:1px solid {LINE}", p.anim(s + 1.0, END7, "fade", 0.5, 0.5)))
acc = 0.0
segs = []
for i, (k, name, col) in enumerate(STAGE):
    v = tm.get(k, 0)
    w = max(TW * v / BUDGET, 3)
    st = p.custom(s + 1.8 + i * 0.7, 0.6, [(0, "width:0px"), (0.6, f"width:{w:.1f}px")])
    segs.append(p.box(TX + TW * acc / BUDGET, ya, 0, 56, "", "", f"background:{col};border-radius:6px;{st}"))
    acc += v
add(p.box(TX + TW - 4, ya - 14, 8, 84, "", "", f"background:{INK};border-radius:4px", p.anim(s + 1.2, END7, "fade", 0.5, 0.5)))
add(p.box(TX + TW - 330, ya + 70, 330, 0, f'<div style="font:700 28px \'Inter V\';color:{INK};text-align:right">{BUDGET:.0f} ms budget</div>', anim=p.anim(s + 1.4, END7, "fade", 0.5, 0.5)))
add(p.box(TX + 70, ya + 70, 900, 0,
          f'<div style="font:800 34px \'Jakarta V\';color:{PURPLE}">Total {p.counter(s + 1.8, 2.8, 0, tot, 2, " ms")}</div>',
          anim=p.anim(s + 1.8, END7, "fade", 0.5, 0.5)))
yb = 610
add(p.box(TX, yb - 52, TW, 0, f'<div style="font:700 30px \'Inter V\';color:{MUTED}">The same bar, magnified. Widths are to scale; time is slowed down.</div>', anim=p.anim(s + 4.4, END7, "fade", 0.5, 0.5)))
add(p.box(TX, yb, TW, 70, "", "", f"background:{SUNK};border-radius:16px;border:1px solid {LINE}", p.anim(s + 4.4, END7, "fade", 0.5, 0.5)))
acc = 0.0
for i, (k, name, col) in enumerate(STAGE):
    v = tm.get(k, 0)
    w = TW * v / tot if tot else 0
    a = s + 5.0 + i * 1.1
    st = p.custom(a, 1.1, [(0, "width:0px"), (1.1, f"width:{w:.1f}px")])
    segs.append(p.box(TX + TW * acc / tot, yb, 0, 70, "", "", f"background:{col};border-radius:8px;{st}"))
    add(p.box(TX + TW * acc / tot, yb + 90, max(w, 240), 0,
              f'<div style="font:700 30px \'Inter V\';color:{col}">{name}</div><div style="font:800 52px \'Jakarta V\';letter-spacing:-.03em">{p.counter(a, 1.1, 0, v, 2, " ms")}</div>',
              anim=p.anim(a + 0.2, END7, "rise", 0.5, 0.5)))
    acc += v
add(p.box(0, 0, 1920, 1080, "".join(segs), anim=p.anim(s + 1.0, END7, "fade", 0.5, 0.5)))
lat = [d["res"]["latency_ms"] for d in DATA["decisions"] if d["res"].get("latency_ms") is not None]
stats = [(f"{len(lat)}", "real decisions captured for this video"), (f"{statistics.median(lat):.2f} ms", "median server time"),
         (f"{max(lat):.2f} ms", "slowest one"), ("3.3 ms", "p95 in the README load test, 200 requests a second")]
for i, (big, small) in enumerate(stats):
    add(p.box(TX + i * 430, 880, 400, 0,
              f'<div style="font:800 46px \'Jakarta V\';letter-spacing:-.03em;color:{PURPLE}">{big}</div><div style="font:600 22px/1.25 \'Inter V\';color:{MUTED};margin-top:6px">{small}</div>',
              anim=p.anim(s + 10.0 + i * 0.8, END7, "rise", 0.5, 0.5)))
t = END7 + 0.2

# ---- 8 Learning
s = chapter(t, "What happens after he answers", sub="Every accept or ignore updates the model right away.")
ph = phone(s, s + 7)
ph.show("p-learn", s + 0.2, s + 7)
beat(760, 300, 1020, "He accepts", "The model moves, right away.", "This offer, its tags, and the next ranking all update.", s + 0.6, s + 6.8)
br = browser(s + 7.2, s + 13.6, url="app.local/journey")
br.show("d-journey-2", s + 7.4, s + 13.6, zoom=(1.45, 640, 330, 1.2, 2.5))
beat(1360, 300, 520, "Every order adds up", "His Journey keeps score.", "What he did, and what we learned.", s + 7.6, s + 13.2, cls="h2")
t = s + 13.6

# ---- 9 Audiences
s = chapter(t, "Who is this for?", sub="Retailers, advertisers, and the team that runs the experiments.")
SEQ = [
    ("d-partner", "app.local/partner", "For retailers", "Set the guardrails.", "Which placements, how many offers, when to pause.", ("save", 2.5, 5.2), 5.8),
    ("d-studio-form", "app.local/studio", "For advertisers", "Launch a campaign.", "Write the offer. Set a bid per accepted offer.", ("launch", 2.5, 5.0), 5.7),
    ("d-studio-live", "app.local/studio", "For advertisers", "It is live right away.", "It joins the next decision as a candidate.", ("table", 2.5, 5.4), 6.0),
    ("d-experiments", "app.local/experiments", "For the team", "Test every change.", "Peek at results without fooling yourself.", None, 5.0),
    ("d-insights", "app.local/insights", "For the team", "Measure what matters.", "Revenue per checkout, accept rate, latency.", None, 5.0),
]
cur = s
for name, url, eb, title, body, ring, L in SEQ:
    br = browser(cur, cur + L, url=url)
    br.show(name, cur + 0.2, cur + L, rings=[(ring[0], ring[1], ring[2], False)] if ring else ())
    beat(1360, 300, 520, eb, title, body, cur + 0.6, cur + L - 0.3, cls="h2")
    cur += L
t = cur

# ---- outro (no wipe)
o = t + 0.2
add(p.box(0, 150, 1920, 0, '<div class="h1" style="text-align:center;font-size:84px">The right offer, the second after you pay.</div>',
          anim=p.anim(o, o + 6.2, "rise", 0.7, 0.6)))
aud = [("Retailers", "Earn a revenue share, and keep control of their checkout."),
       ("Advertisers", "Pay only for accepted offers, and reach someone ready to buy."),
       ("Shoppers", "See one useful thing instead of generic ads.")]
for i, (h, b) in enumerate(aud):
    add(p.box(150 + i * 580, 400, 520, 0,
              f'<div class="h2" style="color:{PURPLE}">{h}</div><div class="body" style="margin-top:16px;font-size:32px">{b}</div>', "card",
              "padding:34px 36px", p.anim(o + 1.0 + i * 0.7, o + 6.2, "rise", 0.6, 0.6)))
add(p.box(0, 800, 1920, 0, f'<div style="text-align:center;font:600 30px \'Inter V\';color:{MUTED}">Results shown come from a simulated shopper crowd.</div>',
          anim=p.anim(o + 3.0, o + 6.2, "fade", 0.6, 0.6)))
END = o + 6.2

add(p.box(48, 26, 0, 0,
          '<svg width="34" height="34" viewBox="0 0 32 32" style="vertical-align:middle"><rect width="32" height="32" rx="8" fill="#8f27d4"/><circle cx="16" cy="16" r="7" fill="none" stroke="#fff" stroke-width="3"/><circle cx="16" cy="16" r="2.5" fill="#fff"/></svg>'
          f'<span style="margin-left:12px;font:800 26px \'Jakarta V\';letter-spacing:-.02em;vertical-align:middle">After<span style="color:{PURPLE}">cart</span></span>',
          style="z-index:10", anim=p.anim(LOGO_FROM, o, "fade", 0.6, 0.6)))
(WALK / "scenes.html").write_text(p.render(END, FONTS, CSS))
print("total seconds", round(END, 1))
# ---------------------------------------------------------------- audio: quiet generated bed and soft ticks
import wave
import numpy as np

SR = 44100
n = int(END * SR)
tt = np.arange(n) / SR
bed = np.zeros(n)
BPM = 96
beat_s = 60 / BPM
chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
bar = beat_s * 4
for i, f in enumerate(range(int(END / bar) + 1)):
    a, b = int(i * bar * SR), min(n, int((i + 1) * bar * SR))
    if a >= n:
        break
    seg = tt[a:b] - i * bar
    env = np.minimum(1, seg / 0.6) * np.minimum(1, (bar - seg) / 0.6)
    pad = sum(np.sin(2 * np.pi * fq * seg) + 0.4 * np.sin(2 * np.pi * fq * 2 * seg) for fq in chords[i % 4])
    bed[a:b] += 0.020 * pad * env
    bass = np.sin(2 * np.pi * (chords[i % 4][0] / 2) * seg) * env
    bed[a:b] += 0.040 * bass
rng = np.random.default_rng(7)
k = 0.0
while k < END:
    a = int(k * SR)
    m = min(n - a, int(0.05 * SR))
    if m > 0:
        env = np.exp(-np.arange(m) / (0.012 * SR))
        hat = rng.standard_normal(m) * env
        hat = np.diff(hat, prepend=0)  # crude high-pass
        bed[a:a + m] += 0.020 * hat * (1.0 if int(k / beat_s) % 2 else 0.6)
    k += beat_s
ticks = np.zeros(n)
for tk in TICKS:
    a = int(tk * SR)
    m = min(n - a, int(0.12 * SR))
    if m > 0:
        x = np.arange(m) / SR
        ticks[a:a + m] += 0.10 * np.sin(2 * np.pi * 1318.5 * x) * np.exp(-x / 0.03)
MUSIC = False  # the generated pad was dropped; only the soft ticks remain
mix = (bed if MUSIC else 0) + 0 * ticks  # no ticks, silent track
fade = np.minimum(1, tt / 2.0) * np.minimum(1, (END - tt) / 2.5)
mix = mix * fade
mix = (0.30 * mix / max(1e-9, np.abs(mix).max())) if MUSIC else mix
with wave.open(str(WALK / "bed.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("ticks", len(TICKS))

