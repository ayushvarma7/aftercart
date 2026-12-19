"""Tiny timeline engine: builds one HTML page whose every animation is driven by window.seek(t).

Elements are absolutely positioned on a 1920x1080 canvas. Each element gets a generated CSS
keyframe set (fade/slide in, hold, fade out) with absolute start/end seconds, all paused;
seek(t) sets every animation's currentTime, so each frame is deterministic.
"""

from __future__ import annotations

import html as _html

EASE = "cubic-bezier(.2,.7,.2,1)"
INK, PURPLE, ACCENT, MUTED, LINE, SUNK, BG = (
    "#1d1b2e", "#5b0e9e", "#7b2cbf", "#5a5870", "#e6e2f0", "#f1eef8", "#f8f7fb")
STAGE = [("eligibility", "Eligibility", "#7b2cbf"), ("features", "Features", "#0ea5e9"),
         ("scoring", "Scoring", "#10b981"), ("selection", "Selection", "#f59e0b")]

esc = _html.escape


class Page:
    def __init__(self) -> None:
        self.css: list[str] = []
        self.body: list[str] = []
        self.n = 0
        self.counters: list[dict] = []
        self.total = 0.0

    # -- animation helpers -------------------------------------------------
    def kf(self, frames: list[tuple[float, str]], dur: float) -> str:
        """frames: (seconds-from-start, css declarations). Returns the keyframes name."""
        self.n += 1
        name = f"k{self.n}"
        parts = []
        for sec, decl in frames:
            pct = max(0.0, min(100.0, 100.0 * sec / dur))
            parts.append(f"{pct:.4f}%{{{decl};animation-timing-function:{EASE}}}")
        self.css.append(f"@keyframes {name}{{{''.join(parts)}}}")
        return name

    def anim(self, start: float, end: float, effect: str = "rise", t_in: float = 0.55,
             t_out: float = 0.4, extra: str = "") -> str:
        """Style attribute text: invisible before start, visible start..end, gone after."""
        dur = max(end - start, t_in + t_out + 0.01)
        off = {
            "rise": "transform:translateY(30px)",
            "fall": "transform:translateY(-30px)",
            "left": "transform:translateX(-60px)",
            "right": "transform:translateX(60px)",
            "pop": "transform:scale(.92)",
            "fade": "transform:none",
        }[effect]
        hold = "transform:none"
        out = "transform:translateY(-12px)" if effect in ("rise", "pop") else "transform:none"
        name = self.kf(
            [(0, f"opacity:0;{off}"), (t_in, f"opacity:1;{hold}"), (dur - t_out, f"opacity:1;{hold}"),
             (dur, f"opacity:0;{out}")], dur)
        self.total = max(self.total, end)
        return (f"animation:{name} {dur:.3f}s {start:.3f}s both paused;{extra}")

    def custom(self, start: float, dur: float, frames: list[tuple[float, str]]) -> str:
        name = self.kf(frames, dur)
        return f"animation:{name} {dur:.3f}s {start:.3f}s both paused;"

    # -- element helpers -----------------------------------------------------
    def add(self, h: str) -> None:
        self.body.append(h)

    def box(self, x, y, w, h, inner="", cls="", style="", anim="") -> str:
        s = f"left:{x}px;top:{y}px;" + (f"width:{w}px;" if w else "") + (f"height:{h}px;" if h else "")
        return f'<div class="abs {cls}" style="{s}{style};{anim}">{inner}</div>'

    def counter(self, start: float, dur: float, v0: float, v1: float, dec: int, suffix: str = "") -> str:
        self.n += 1
        cid = f"c{self.n}"
        self.counters.append(dict(id=cid, t0=start, t1=start + dur, v0=v0, v1=v1, dec=dec, suf=suffix))
        return f'<span id="{cid}" class="tnum">{v0:.{dec}f}{suffix}</span>'

    def render(self, total: float, fonts: str, extra_css: str = "") -> str:
        import json
        self.total = total
        return f"""<!doctype html><html><head><meta charset="utf-8"><style>
{fonts}
{extra_css}
{''.join(self.css)}
</style></head><body><div id="stage">{''.join(self.body)}</div>
<script>
window.TOTAL={total};
const C={json.dumps(self.counters)};
const clamp=(x)=>Math.max(0,Math.min(1,x));
const ease=(x)=>1-Math.pow(1-x,3);
window.seek=function(t){{
  document.getAnimations().forEach(a=>{{a.pause();a.currentTime=t*1000;}});
  for(const c of C){{
    const p=ease(clamp((t-c.t0)/(c.t1-c.t0)));
    document.getElementById(c.id).textContent=(c.v0+(c.v1-c.v0)*p).toFixed(c.dec)+c.suf;
  }}
}};
window.seek(0);
</script></body></html>"""
