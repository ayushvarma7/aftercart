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
CHAPTERS = ["Cart", "Checkout", "Offer", "Everywhere", "Signals", "Decision", "Milliseconds", "Learning", "Audiences"]
chapter_marks: list[tuple[float, float]] = []   # (start, end) of each chapter's content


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
              f'<span style="margin-left:12px;font:800 26px \'Jakarta V\';letter-spacing:-.02em;vertical-align:middle">Transaction<span style="color:{PURPLE}"> Moment</span></span>',
              anim=p.anim(0.2, 1e4, "fade", 0.6, 0.01)))


# ---------------------------------------------------------------- screens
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


# ---------------------------------------------------------------- chapter cover and progress
def chapter(t: float, idx: int, title: str, kicker: str) -> float:
    """Purple wipe that doubles as a chapter card. Returns the time content may start (t+1.45)."""
    dur = 1.7
    frames = [(0, "transform:translateX(-101%)"), (0.38, "transform:translateX(0)"),
              (1.3, "transform:translateX(0)"), (1.7, "transform:translateX(101%)")]
    inner = (f'<div class="abs" style="left:170px;top:330px;width:1500px;{p.anim(t + 0.3, t + 1.45, "rise", 0.45, 0.25)}">'
             f'<div style="font:700 30px \'Inter V\';letter-spacing:.16em;text-transform:uppercase;color:#d9bdf5">{esc(kicker)}</div>'
             f'<div style="font:800 150px/1 \'Jakarta V\';letter-spacing:-.04em;color:#fff;margin-top:22px">'
             f'<span style="color:#c79af0">{idx:02d}</span>&nbsp; {esc(title)}</div></div>')
    add(f'<div class="abs" style="left:0;top:0;width:1920px;height:1080px;background:linear-gradient(120deg,#3c0768,#5b0e9e 55%,#7b2cbf);'
        f'z-index:50;{p.custom(t, dur, frames)}">{inner}</div>')
    return t + 1.45


def progress(marks: list[tuple[float, float]]) -> None:
    n = len(CHAPTERS)
    x0, x1, y = 160, 1760, 1024
    seg = (x1 - x0) / n
    # part labels
    for i, (lab, c0, c1) in enumerate((("PART 1  ·  THE SHOPPER'S SIDE", 0, 4), ("PART 2  ·  BEHIND THE OFFER", 4, 9))):
        a = marks[c0][0]
        b = marks[c1 - 1][1]
        add(p.box(x0 + seg * c0, y - 36, seg * (c1 - c0), 0,
                  f'<div style="font:700 17px \'Inter V\';letter-spacing:.14em;color:{ACCENT}">{lab}</div>',
                  anim=p.anim(a, b, "fade", 0.4, 0.3), style="z-index:20"))
    for i, name in enumerate(CHAPTERS):
        a, b = marks[i]
        xs = x0 + seg * i
        add(p.box(xs + 4, y, seg - 8, 7, "", "", f"background:{LINE};border-radius:4px;z-index:20", p.anim(marks[0][0] - 0.2, marks[-1][1] + 0.4, "fade", 0.6, 0.4)))
        dur = b - a
        fill = p.custom(a, dur, [(0, "width:0%"), (dur, "width:100%")])
        add(p.box(xs + 4, y, seg - 8, 7, f'<div style="height:7px;border-radius:4px;background:{ACCENT};{fill}"></div>', "", "z-index:21"))
        # label: bold ink while active
        act = p.custom(a, max(dur, 0.1), [(0, f"color:{MUTED}"), (0.01, f"color:{INK}"), (max(dur, 0.1) - 0.01, f"color:{INK}"), (max(dur, 0.1), f"color:{MUTED}")])
        add(p.box(xs + 4, y + 14, seg - 8, 0,
                  f'<div style="font:600 18px \'Inter V\';color:{MUTED};{act}">{i + 1:02d} {esc(name)}</div>', "", "z-index:20", p.anim(marks[0][0] - 0.2, marks[-1][1] + 0.4, "fade", 0.6, 0.4)))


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


def phone_split(a, b):
    return phone(a, b)


def hero_card(x, y, w, inner, a, b, effect="rise", extra=""):
    add(p.box(x, y, w, 0, inner, "card", "padding:34px 38px;" + extra, p.anim(a, b, effect, 0.6, 0.4)))


def bar_row(label, frac, a, value_html, w=440, color=ACCENT, hl=False):
    """One labeled horizontal bar that fills at time a."""
    fill = p.custom(a, 0.9, [(0, "width:0%"), (0.9, f"width:{100 * frac:.2f}%")])
    return (f'<div style="margin:20px 0"><div style="display:flex;justify-content:space-between;font:{"800" if hl else "600"} 28px \'Inter V\';color:{INK}">'
            f'<span>{esc(label)}</span><span class="tnum">{value_html}</span></div>'
            f'<div style="height:22px;background:{SUNK};border-radius:11px;margin-top:10px;width:{w}px;overflow:hidden">'
            f'<div style="height:22px;border-radius:11px;background:{color};{fill}"></div></div></div>')


t = 0.0
# ---- cold open + title
kinetic(380, [("You just paid.", INK)], 0.5, 0.32, 3.9)
kinetic(560, [("Now what?", PURPLE)], 2.0, 0.34, 4.9)
t = 5.4
add(p.box(0, 250, 1920, 0,
          '<svg width="96" height="96" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="#8f27d4"/><circle cx="16" cy="16" r="7" fill="none" stroke="#fff" stroke-width="3"/><circle cx="16" cy="16" r="2.5" fill="#fff"/></svg>',
          style="text-align:center", anim=p.anim(t, t + 5.8, "pop", 0.6, 0.5)))
add(p.box(0, 380, 1920, 0,
          f'<div style="font:800 118px/1 \'Jakarta V\';letter-spacing:-.04em">Transaction<span style="color:{PURPLE}"> Moment</span></div>'
          f'<div class="body" style="margin-top:34px;font-size:44px">How a checkout becomes the right offer, in milliseconds.</div>',
          style="text-align:center", anim=p.anim(t + 0.5, t + 5.8, "rise", 0.7, 0.5)))
add(p.box(0, 700, 1920, 0,
          '<span class="pill" style="margin:0 12px;font-size:28px">Part 1 · The shopper\'s side</span>'
          '<span class="pill" style="margin:0 12px;font-size:28px">Part 2 · Behind the offer</span>',
          style="text-align:center", anim=p.anim(t + 1.6, t + 5.8, "rise", 0.6, 0.5)))
add(p.box(0, 850, 1920, 0,
          f'<div style="font:600 28px \'Inter V\';color:{MUTED}">No narration. Every number on screen comes from a real run of the engine.</div>',
          style="text-align:center", anim=p.anim(t + 2.8, t + 5.8, "fade", 0.7, 0.5)))
t += 5.8
LOGO_FROM = t

AY = "ayush"
marks: list[tuple[float, float]] = []

# ---- 1 Cart (phone)
s = chapter(t, 1, "Cart", "Part 1 · The shopper's side")
cart_boost = offer(f"{AY}:cart")
ph = phone(s, s + 17)
ph.show("p-store", s + 0.2, s + 7.4, rings=[("add", 4.6, 7.0, True)])
ph.show("p-cart", s + 6.9, s + 17, zoom=(1.35, 195, 430, 8.6, 3.0), rings=[("boost", 9.2, 16.4, True)])
beat(760, 300, 1020, "A shopper", "Ayush opens Stagepass.", "Friday, 8 PM, on his phone. Two Arena Night Tour tickets.", s + 0.6, s + 7.0)
beat(760, 300, 1020, "Placement 1 · Cart Boost", "A small add-on, picked for this cart.",
     f"{esc(cart_boost['title'])}. One tap to add it.", s + 7.6, s + 16.6)
marks.append((s, s + 17)); t = s + 17

# ---- 2 Checkout (phone)
s = chapter(t, 2, "Checkout", "Part 1 · The shopper's side")
perk = offer(f"{AY}:payment")
ph = phone(s, s + 16)
ph.show("p-checkout", s + 0.2, s + 6.4)
ph.show("p-pay", s + 5.9, s + 16, zoom=(1.25, 195, 520, 7.6, 2.8), rings=[("perk", 8.4, 15.4, True)])
beat(760, 300, 1020, "Checkout", "Four quick steps.", "Contact, billing, delivery, payment. Nothing new to learn.", s + 0.6, s + 6.0)
beat(760, 300, 1020, "Placement 2 · Pay Perk", f"Save ${perk['discount']:.0f} if he takes the offer.",
     "The advertiser funds the discount. The choice is his.", s + 6.6, s + 15.6)
marks.append((s, s + 16)); t = s + 16

# ---- 3 Offer (phone)
s = chapter(t, 3, "Offer", "Part 1 · The shopper's side")
conf = dec(f"{AY}:confirmation")["res"]
ph = phone(s, s + 17)
ph.show("p-processing", s + 0.2, s + 5.6)
ph.show("p-confirm", s + 5.2, s + 17, zoom=(1.3, 195, 700, 7.0, 3.0), rings=[("offer", 8.0, 16.4, True)])
beat(760, 300, 1020, "The moment after paying", "He taps Pay.", "Behind the spinner, the engine chooses one offer.", s + 0.6, s + 5.4)
beat(760, 300, 1020, "Placement 3 · Confirmation", "One offer, chosen for this moment.",
     f"{esc(conf['offer']['title'])}. Predicted chance he takes it: {pct(conf['p_accept'], 0)}.", s + 6.0, s + 16.6)
marks.append((s, s + 17)); t = s + 17

# ---- 4 Everywhere: Jessica's four placements, basket size, other shoppers
s = chapter(t, 4, "Everywhere", "Part 1 · The shopper's side")
a0 = s
add(p.box(0, 24, 1920, 0, f'<div class="h1" style="text-align:center;font-size:56px">Four moments. Same engine.</div>',
          anim=p.anim(a0 + 0.2, a0 + 13.6, "rise", 0.6, 0.5)))
tiles = [("d-jess-cart", "1 · Cart", "jessica:cart"), ("d-jess-pay", "2 · Payment", "jessica:payment"),
         ("d-jess-confirm", "3 · Confirmation", "jessica:confirmation"), ("d-jess-status", "4 · Order status", "jessica:order_status")]
pos = [(170, 120), (1030, 120), (170, 560), (1030, 560)]
for i, ((name, lab, dl), (x, y)) in enumerate(zip(tiles, pos)):
    ta = a0 + 1.0 + i * 2.7
    try:
        ot = esc(dec(dl)["res"]["offer"]["title"])
    except (KeyError, TypeError):
        ot = ""
    add(p.box(x, y, 720, 405, f'<img src="{name}.png" style="width:720px;height:405px">', "card",
              "overflow:hidden;padding:0;border-radius:20px", p.anim(ta, a0 + 13.6, "rise", 0.6, 0.5)))
    add(p.box(x + 18, y + 16, 0, 0, f'<span class="pill" style="background:{PURPLE};color:#fff">{lab}</span>', anim=p.anim(ta + 0.3, a0 + 13.6, "pop", 0.4, 0.4)))
    if ot:
        add(p.box(x, y + 405 - 70, 720, 70, f'<div style="padding:0 24px;line-height:70px;font:700 30px \'Inter V\';color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{ot}</div>',
                  "", f"background:linear-gradient(90deg,{PURPLE},{ACCENT});border-radius:0 0 20px 20px", p.anim(ta + 0.8, a0 + 13.6, "fade", 0.4, 0.4)))
t = a0 + 14.0
b0 = t
add(p.box(0, 110, 1920, 0, f'<div class="h1" style="text-align:center;font-size:58px">Same shopper. Bigger basket. A different offer.</div>',
          anim=p.anim(b0, b0 + 8.2, "rise", 0.6, 0.5)))


def crop_card(x, y, w, name, rect_key, head, sub, a, b, big=True):
    r = RECT[name][rect_key]
    pad = 16
    sc = (w - 2 * 24) / (r["w"] + 2 * pad)
    ch = (r["h"] + 2 * pad) * sc
    img = (f'<div style="width:{w - 48}px;height:{ch:.0f}px;overflow:hidden;border-radius:16px;position:relative;background:#fff;border:1px solid {LINE}">'
           f'<img src="{name}.png" style="position:absolute;width:{1280 * sc:.1f}px;left:{-(r["x"] - pad) * sc:.1f}px;top:{-(r["y"] - pad) * sc:.1f}px"></div>')
    add(p.box(x, y, w, 0, f'<div style="padding:24px">{img}<div style="font:800 {34 if big else 36}px \'Jakarta V\';margin-top:18px;letter-spacing:-.02em">{head}</div>'
              f'<div style="font:600 {28 if big else 28}px \'Inter V\';color:{MUTED};margin-top:8px">{sub}</div></div>', "card", "padding:0", p.anim(a, b, "rise", 0.6, 0.5)))


for i, lab in enumerate(("jess-hotel", "jess-flights")):
    d = dec(f"{lab}:confirmation")["res"]
    crop_card(140 + i * 880, 230, 800, f"d-{lab}", "offer", f"${basket(f'{lab}:confirmation'):,.2f} basket",
              f"{esc(d['offer']['title'])} · {pct(d['p_accept'])}", b0 + 1.2 + i * 2.4, b0 + 8.2)
t = b0 + 8.6
c0 = t
add(p.box(0, 120, 1920, 0, f'<div class="h1" style="text-align:center;font-size:58px">Different shoppers. Different stores. Offers that fit.</div>',
          anim=p.anim(c0, c0 + 8.8, "rise", 0.6, 0.5)))
persona = [("sam", "Sam", "Threadline · phone · Sat 11 PM"), ("lena", "Lena", "Pantry Now · laptop · Sun 10 AM"),
           ("jo", "Jo", "Voltcart · tablet · Tue 2 PM"), ("dev", "Dev", "Stagepass · phone · Fri 8 PM")]
for i, (lab, name, sub) in enumerate(persona):
    d = dec(f"{lab}:confirmation")["res"]
    ot = esc(d["offer"]["title"]) if d.get("offer") else "No offer"
    crop_card(70 + i * 450, 300, 420, f"d-{lab}", "offer", f"{name}: {pct(d['p_accept'])}", f"{ot}<br><span style='font-size:22px'>{sub}</span>",
              c0 + 1.0 + i * 1.5, c0 + 8.8, big=False)
t = c0 + 9.2
marks.append((s, t - 0.2))

# ---- 5 Signals
s = chapter(t, 5, "Signals", "Part 2 · Behind the offer")
br = browser(s, s + 9.6, url="app.local/journey")
br.show("d-journey", s + 0.3, s + 9.6, zoom=(1.3, 330, 300, 2.4, 3.0), rings=[("timeline", 5.2, 9.0, False)])
beat(1360, 300, 520, "What it knows", "His history, plus the moment.",
     "Past orders, what he accepted, what he ignored.", s + 0.7, s + 9.2, cls="h2")
a1 = s + 10.0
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
add(p.box(80, 60, 1760, 0, f'<div class="eyebrow">Same cart, same offer</div><div class="h1" style="margin-top:14px;font-size:58px">{esc(AOT)}: how likely is he to take it?</div>',
          anim=p.anim(a1, a1 + 16.5, "rise", 0.6, 0.5)))
top = max(pval(l) for _, g in groups for _, l in g) or 1.0
for gi, (gname, rows) in enumerate(groups):
    ga = a1 + 1.4 + gi * 4.6
    inner = f'<div class="eyebrow" style="font-size:24px">{gname}</div>'
    for ri, (rl, lab) in enumerate(rows):
        v = pval(lab)
        inner += bar_row(rl, v / top, ga + 0.7 + ri * 0.5, p.counter(ga + 0.7 + ri * 0.5, 0.9, 0, 100 * v, 1, "%"), w=470, hl=(ri == 1 and gi < 2))
    add(p.box(80 + gi * 600, 270, 540, 0, inner, "card", "padding:30px 34px", p.anim(ga, a1 + 16.5, "rise", 0.6, 0.5)))
sig_p = vres("personal")["explanation"]["signals_used"]
sig_c = vres("contextual")["explanation"]["signals_used"]
chips = lambda L, col: "".join(f'<span class="pill" style="margin:6px 8px 6px 0;font-size:22px;background:{col}">{esc(x)}</span>' for x in L)
add(p.box(80, 680, 1760, 0,
          f'<div style="font:700 24px \'Inter V\';color:{MUTED};margin-bottom:6px;letter-spacing:.1em">PERSONALIZED USES</div>{chips(sig_p, SUNK)}'
          f'<div style="font:700 24px \'Inter V\';color:{MUTED};margin:14px 0 6px;letter-spacing:.1em">CONTEXTUAL ONLY USES</div>{chips(sig_c, "#e9f7ef")}',
          anim=p.anim(a1 + 10.5, a1 + 16.5, "rise", 0.6, 0.5)))
t = a1 + 16.9
marks.append((s, t - 0.2))

# ---- 6 Decision: candidates, filters, scores
s = chapter(t, 6, "Decision", "Part 2 · Behind the offer")
ph = phone(s, s + 25)
ph.show("p-why", s + 0.2, s + 25, zoom=(1.2, 195, 500, 1.5, 3.0), rings=[("table", 3.0, 24.5, False)])
cands = dec(f"{AY}:confirmation")["res"]["explanation"]["candidates"]
elig = [c for c in cands if c["eligible"]]
filt = [c for c in cands if not c["eligible"]]
reasons: dict[str, int] = {}
for c in filt:
    reasons[c.get("filter_reason") or c.get("filter_code") or "other"] = reasons.get(c.get("filter_reason") or c.get("filter_code") or "other", 0) + 1
top_r = sorted(reasons.items(), key=lambda kv: -kv[1])[:3]
RX, RW = 760, 1080
n_inner = (f'<div class="eyebrow">Step 1 · Candidates</div><div class="h1" style="margin-top:16px;font-size:64px">'
           f'{p.counter(s + 1.0, 1.2, 0, len(cands), 0)} offers considered.</div>'
           f'<div class="body" style="margin-top:22px"><b style="color:{INK}">{len(filt)}</b> filtered out, <b style="color:{INK}">{len(elig)}</b> still eligible.</div>')
n_inner += "".join(f'<div style="margin-top:18px;font:600 30px \'Inter V\';color:{MUTED}"><span class="pill" style="margin-right:14px">{n}</span>{esc(r)}</div>' for r, n in top_r)
add(p.box(RX, 230, RW, 0, n_inner, anim=p.anim(s + 0.6, s + 9.0, "rise", 0.6, 0.4)))
ranked = sorted([c for c in elig if c.get("ev") is not None], key=lambda c: -c["ev"])[:5]
top_ev = max((c["ev"] for c in ranked), default=1) or 1
sc_inner = f'<div class="eyebrow">Step 2 · Scores</div><div class="h2" style="margin:14px 0 8px">Chance he accepts, times what it earns.</div>'
for i, c in enumerate(ranked):
    sc_inner += bar_row(c["title"], c["ev"] / top_ev, s + 10.4 + i * 0.35,
                        f'{pct(c["p"])} · ${c["ev"]:.2f}', w=1000, hl=(i == 0))
add(p.box(RX, 190, RW, 0, sc_inner, anim=p.anim(s + 9.4, s + 18.0, "rise", 0.6, 0.4)))
contrib = sorted(dec(f"{AY}:confirmation")["res"]["explanation"]["contributions"], key=lambda c: -abs(c["value"]))[:4]
cm = max((abs(c["value"]) for c in contrib), default=1) or 1
pk = (f'<div class="eyebrow">Step 3 · The pick</div><div class="h1" style="margin:14px 0 6px;font-size:56px">{esc(conf["offer"]["title"])}</div>'
      f'<div class="body" style="font-size:32px">{pct(conf["p_accept"])} chance · ${conf["expected_value"]:.2f} expected value</div>'
      f'<div style="font:700 24px \'Inter V\';letter-spacing:.1em;color:{MUTED};margin-top:20px">SIGNALS THAT MOVED THE SCORE</div>')
for i, c in enumerate(contrib):
    pk += bar_row(c["feature"].replace("_", " "), abs(c["value"]) / cm, s + 19.6 + i * 0.35, f'{c["value"]:+.2f}', w=1000, color="#10b981" if c["value"] >= 0 else "#f59e0b")
add(p.box(RX, 200, RW, 0, pk, anim=p.anim(s + 18.4, s + 24.6, "rise", 0.6, 0.4)))
marks.append((s, s + 25)); t = s + 25

# ---- 7 Milliseconds
s = chapter(t, 7, "Milliseconds", "Part 2 · Behind the offer")
tm = conf["timings_ms"]
tot = sum(tm.get(k, 0) for k, _, _ in STAGE)
BUDGET = 50.0
TW, TX = 1680, 120
add(p.box(TX, 90, TW, 0, f'<div class="eyebrow">The clock</div><div class="h1" style="margin-top:14px;font-size:64px">One real decision, stage by stage.</div>',
          anim=p.anim(s + 0.3, s + 23.2, "rise", 0.6, 0.5)))
# A: against the 50 ms budget
ya = 330
add(p.box(TX, ya - 52, TW, 0, f'<div style="font:700 30px \'Inter V\';color:{MUTED}">Against the {BUDGET:.0f} ms budget</div>', anim=p.anim(s + 1.2, s + 23.2, "fade", 0.5, 0.5)))
add(p.box(TX, ya, TW, 56, "", "", f"background:{SUNK};border-radius:14px;border:1px solid {LINE}", p.anim(s + 1.2, s + 23.2, "fade", 0.5, 0.5)))
acc = 0.0
segs = []
for i, (k, name, col) in enumerate(STAGE):
    v = tm.get(k, 0)
    w = max(TW * v / BUDGET, 3)
    st = p.custom(s + 2.0 + i * 0.7, 0.6, [(0, "width:0px"), (0.6, f"width:{w:.1f}px")])
    segs.append(p.box(TX + TW * acc / BUDGET, ya, 0, 56, "", "", f"background:{col};border-radius:6px;{st}"))
    acc += v
add(p.box(TX + TW - 4, ya - 14, 8, 84, "", "", f"background:{INK};border-radius:4px", p.anim(s + 1.4, s + 23.2, "fade", 0.5, 0.5)))
add(p.box(TX + TW - 330, ya + 70, 330, 0, f'<div style="font:700 28px \'Inter V\';color:{INK};text-align:right">{BUDGET:.0f} ms budget</div>', anim=p.anim(s + 1.6, s + 23.2, "fade", 0.5, 0.5)))
add(p.box(TX + 70, ya + 70, 900, 0,
          f'<div style="font:800 34px \'Jakarta V\';color:{PURPLE}">Total {p.counter(s + 2.0, 2.8, 0, tot, 2, " ms")}</div>',
          anim=p.anim(s + 2.0, s + 23.2, "fade", 0.5, 0.5)))
# B: magnified
yb = 610
add(p.box(TX, yb - 52, TW, 0, f'<div style="font:700 30px \'Inter V\';color:{MUTED}">The same bar, magnified. Widths are to scale; time is slowed down.</div>', anim=p.anim(s + 6.2, s + 23.2, "fade", 0.5, 0.5)))
add(p.box(TX, yb, TW, 70, "", "", f"background:{SUNK};border-radius:16px;border:1px solid {LINE}", p.anim(s + 6.2, s + 23.2, "fade", 0.5, 0.5)))
acc = 0.0
for i, (k, name, col) in enumerate(STAGE):
    v = tm.get(k, 0)
    w = TW * v / tot if tot else 0
    a = s + 7.0 + i * 1.7
    st = p.custom(a, 1.2, [(0, "width:0px"), (1.2, f"width:{w:.1f}px")])
    segs.append(p.box(TX + TW * acc / tot, yb, 0, 70, "", "", f"background:{col};border-radius:8px;{st}"))
    add(p.box(TX + TW * acc / tot, yb + 90, max(w, 240), 0,
              f'<div style="font:700 30px \'Inter V\';color:{col}">{name}</div><div style="font:800 52px \'Jakarta V\';letter-spacing:-.03em">{p.counter(a, 1.2, 0, v, 2, " ms")}</div>',
              anim=p.anim(a + 0.2, s + 23.2, "rise", 0.5, 0.5)))
    acc += v
add(p.box(0, 0, 1920, 1080, "".join(segs), anim=p.anim(s + 1.2, s + 23.2, "fade", 0.5, 0.5)))
lat = [d["res"]["latency_ms"] for d in DATA["decisions"] if d["res"].get("latency_ms") is not None]
stats = [(f"{len(lat)}", "real decisions captured for this video"), (f"{statistics.median(lat):.2f} ms", "median server time"),
         (f"{max(lat):.2f} ms", "slowest one"), ("3.3 ms", "p95 in the README load test, 200 requests a second")]
for i, (big, small) in enumerate(stats):
    add(p.box(TX + i * 430, 880, 400, 0,
              f'<div style="font:800 46px \'Jakarta V\';letter-spacing:-.03em;color:{PURPLE}">{big}</div><div style="font:600 22px/1.25 \'Inter V\';color:{MUTED};margin-top:6px">{small}</div>',
              anim=p.anim(s + 15.0 + i * 1.2, s + 23.2, "rise", 0.5, 0.5)))
marks.append((s, s + 23.4)); t = s + 23.4

# ---- 8 Learning
s = chapter(t, 8, "Learning", "Part 2 · Behind the offer")
ph = phone(s, s + 8)
ph.show("p-learn", s + 0.2, s + 8, zoom=(1.3, 195, 300, 2.0, 2.5), rings=[("diff", 3.2, 7.4, True)])
beat(760, 300, 1020, "He accepts", "The model moves, right away.", "This offer, its tags, and the next ranking all update.", s + 0.6, s + 7.6)
br = browser(s + 8.2, s + 15.5, url="app.local/journey")
br.show("d-journey-2", s + 8.4, s + 15.5, zoom=(1.45, 640, 330, 9.4, 3.0))
beat(1360, 300, 520, "Every order adds up", "His Journey keeps score.",
     "What he did, and what we learned.", s + 8.8, s + 15.1, cls="h2")
marks.append((s, s + 15.5)); t = s + 15.5

# ---- 9 Audiences
s = chapter(t, 9, "Audiences", "Part 2 · Behind the offer")
SEQ = [
    ("d-partner", "app.local/partner", "For retailers", "Set the guardrails.", "Which placements, how many offers, when to pause.", ("save", 3.0, 6.0), 6.4),
    ("d-studio-form", "app.local/studio", "For advertisers", "Launch a campaign.", "Write the offer. Set a bid per accepted offer.", ("launch", 3.0, 6.0), 6.4),
    ("d-studio-live", "app.local/studio", "For advertisers", "It is live right away.", "It joins the next decision as a candidate.", ("table", 2.4, 5.4), 6.6),
    ("d-experiments", "app.local/experiments", "For the team", "Test every change.", "Peek at results without fooling yourself.", None, 6.0),
    ("d-insights", "app.local/insights", "For the team", "Measure what matters.", "Revenue per checkout, accept rate, latency.", None, 6.0),
]
cur = s
for name, url, eb, title, body, ring, L in SEQ:
    br = browser(cur, cur + L, url=url)
    br.show(name, cur + 0.2, cur + L, rings=[(ring[0], ring[1], ring[2], False)] if ring else ())
    beat(1360, 300, 520, eb, title, body, cur + 0.6, cur + L - 0.3, cls="h2")
    cur += L
marks.append((s, cur)); t = cur

# ---- outro (no wipe)
o = t + 0.2
add(p.box(0, 120, 1920, 0, f'<div class="h1" style="text-align:center;font-size:84px">The right offer, the second after you pay.</div>',
          anim=p.anim(o, o + 9.8, "rise", 0.7, 0.6)))
aud = [("Retailers", "Earn a revenue share, and keep control of their checkout."),
       ("Advertisers", "Pay only for accepted offers, and reach someone ready to buy."),
       ("Shoppers", "See one useful thing instead of generic ads.")]
for i, (h, b) in enumerate(aud):
    add(p.box(150 + i * 580, 340, 520, 0,
              f'<div class="h2" style="color:{PURPLE}">{h}</div><div class="body" style="margin-top:16px;font-size:32px">{b}</div>', "card",
              "padding:34px 36px", p.anim(o + 1.2 + i * 0.8, o + 9.8, "rise", 0.6, 0.6)))
add(p.box(150, 720, 1620, 0,
          f'<div style="background:{INK};border-radius:24px;padding:34px 44px;font:600 40px/1.5 ui-monospace,Menlo,monospace;color:#f3eaff">'
          f'<span style="color:#b98ae6">$</span> make setup data train<br><span style="color:#b98ae6">$</span> make serve<br><span style="color:#b98ae6">$</span> make web</div>',
          anim=p.anim(o + 4.0, o + 9.8, "rise", 0.6, 0.6)))
add(p.box(0, 1010, 1920, 0, f'<div style="text-align:center;font:600 26px \'Inter V\';color:{MUTED}">Results shown come from a simulated shopper crowd.</div>',
          anim=p.anim(o + 5.0, o + 9.8, "fade", 0.6, 0.6)))
END = o + 9.8

# overlays
add(p.box(48, 26, 0, 0,
          '<svg width="34" height="34" viewBox="0 0 32 32" style="vertical-align:middle"><rect width="32" height="32" rx="8" fill="#8f27d4"/><circle cx="16" cy="16" r="7" fill="none" stroke="#fff" stroke-width="3"/><circle cx="16" cy="16" r="2.5" fill="#fff"/></svg>'
          f'<span style="margin-left:12px;font:800 26px \'Jakarta V\';letter-spacing:-.02em;vertical-align:middle">Transaction<span style="color:{PURPLE}"> Moment</span></span>',
          style="z-index:10", anim=p.anim(LOGO_FROM, o, "fade", 0.6, 0.6)))
progress(marks)
(WALK / "scenes.html").write_text(p.render(END, FONTS, CSS))
print("total seconds", round(END, 1), "chapters", [(round(a, 1), round(b, 1)) for a, b in marks])
