"""Build the first 30 seconds of the launch video from captured footage (video/work).

Run: .venv/bin/python video/build.py   (footage comes from VIDEO=1 npx playwright test e2e/video.spec.ts)
Needs: ffmpeg, macOS `say` for the voiceover, Pillow and numpy.
"""

from __future__ import annotations

import glob
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
W = ROOT / "work"
B = W / "build"
B.mkdir(exist_ok=True)
INK, PURPLE, LAV = (29, 27, 46), (91, 14, 158), (241, 238, 248)
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size, index=1 if bold else 0)


def run(*a: str) -> None:
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def dur(p: Path) -> float:
    o = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(o.stdout)


# ---------- artwork ----------
def background() -> Image.Image:
    im = Image.new("RGB", (1920, 1080), (255, 255, 255))
    blob = Image.new("RGB", (1920, 1080), (255, 255, 255))
    d = ImageDraw.Draw(blob)
    d.ellipse((1100, -300, 2300, 700), fill=(232, 220, 249))
    d.ellipse((-400, 600, 700, 1500), fill=(239, 236, 246))
    return Image.blend(im, blob.filter(ImageFilter.GaussianBlur(160)), 1.0)


def rounded_mask(w: int, h: int, r: int) -> Image.Image:
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


def shadow(im: Image.Image, box: tuple[int, int, int, int], r: int) -> None:
    s = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle(box, r, fill=(40, 20, 80, 70))
    s = s.filter(ImageFilter.GaussianBlur(28))
    im.paste(s, (0, 12), s)


PH_W, PH_H, PH_X, PH_Y = 444, 960, 1196, 60


def phone_bg() -> Path:
    im = background().convert("RGBA")
    box = (PH_X - 16, PH_Y - 16, PH_X + PH_W + 16, PH_Y + PH_H + 16)
    shadow(im, box, 70)
    ImageDraw.Draw(im).rounded_rectangle(box, 70, fill=INK)
    p = B / "phone_bg.png"
    im.convert("RGB").save(p)
    return p


WIN = (190, 36, 1730, 956)
CLIP = (210, 84, 1500, 844)  # x, y, w, h of the footage inside the window


def window_bg() -> Path:
    im = background().convert("RGBA")
    shadow(im, WIN, 28)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(WIN, 28, fill=(255, 255, 255), outline=(228, 224, 240), width=2)
    for i, c in enumerate([(240, 110, 110), (240, 190, 90), (110, 200, 120)]):
        d.ellipse((WIN[0] + 24 + i * 28, WIN[1] + 20, WIN[0] + 40 + i * 28, WIN[1] + 36), fill=c)
    p = B / "window_bg.png"
    im.convert("RGB").save(p)
    return p


def caption_png(name: str, lines: list[str], small: str | None = None, chip: str | None = None) -> Path:
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 330
    if small:
        d.text((160, y - 70), small.upper(), font=font(30), fill=PURPLE)
    for ln in lines:
        d.text((160, y), ln, font=font(84), fill=INK)
        y += 104
    if chip:
        f = font(34, False)
        w = int(d.textlength(chip, font=f)) + 56
        d.rounded_rectangle((160, y + 30, 160 + w, y + 106), 38, fill=PURPLE)
        d.text((188, y + 48), chip, font=f, fill=(255, 255, 255))
    p = B / f"cap_{name}.png"
    im.save(p)
    return p


def pill_png(name: str, text: str) -> Path:
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(46)
    w = int(d.textlength(text, font=f)) + 96
    x = (1920 - w) // 2
    d.rounded_rectangle((x, 976, x + w, 1056), 40, fill=PURPLE)
    d.text((x + 48, 990), text, font=f, fill=(255, 255, 255))
    p = B / f"pill_{name}.png"
    im.save(p)
    return p


def mask_png() -> Path:
    p = B / "phone_mask.png"
    rounded_mask(PH_W, PH_H, 54).save(p)
    return p


# ---------- footage ----------
phone = Path(glob.glob(str(W / "phone" / "*.webm"))[0])
desks = sorted(glob.glob(str(W / "desk" / "*.webm")), key=lambda f: dur(Path(f)))
home = Path(desks[0])  # the shorter desktop clip is the platform home

# S3 gets the early footage sped up so the whole flow fits in 12 s
run("ffmpeg", "-y", "-ss", "1.3", "-t", "8.3", "-i", str(phone), "-vf",
    f"crop=390:844:0:0,setpts=PTS/1.5,scale={PH_W}:{PH_H}:flags=lanczos,fps=30", "-an", str(B / "s3a.mp4"))
run("ffmpeg", "-y", "-ss", "9.6", "-t", "6.47", "-i", str(phone), "-vf",
    f"crop=390:844:0:0,scale={PH_W}:{PH_H}:flags=lanczos,fps=30", "-an", str(B / "s3b.mp4"))
(B / "s3.txt").write_text(f"file '{B}/s3a.mp4'\nfile '{B}/s3b.mp4'\n")
run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(B / "s3.txt"), "-c", "copy", str(B / "s3.mp4"))


def phone_scene(name: str, src: Path, ss: float, d: float, cap: Path, cap_in: float, cap_out: float,
                trimmed: bool = False) -> Path:
    out = B / f"{name}.mp4"
    pre = [] if trimmed else ["-ss", str(ss), "-t", str(d)]
    vf = "" if trimmed else f"crop=390:844:0:0,scale={PH_W}:{PH_H}:flags=lanczos,fps=30,"
    flt = (
        f"[1:v]{vf}format=rgba[v];[2:v]format=gray[m];[v][m]alphamerge[vm];"
        f"[0:v][vm]overlay={PH_X}:{PH_Y}:shortest=1[a];"
        f"[3:v]format=rgba,fade=in:st={cap_in}:d=0.4:alpha=1,fade=out:st={cap_out}:d=0.3:alpha=1[c];"
        f"[a][c]overlay=0:0:shortest=1,fade=in:0:6,fade=out:st={d - 0.2}:d=0.2[o]"
    )
    run("ffmpeg", "-y", "-loop", "1", "-i", str(phone_bg()), *pre, "-i", str(src), "-loop", "1",
        "-i", str(mask_png()), "-loop", "1", "-i", str(cap), "-filter_complex", flt, "-map", "[o]",
        "-t", str(d), "-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "16", str(out))
    return out


s1 = phone_scene("s1", phone, 14.5, 3.0, caption_png("s1", ["The second", "after you pay."]), 0.3, 2.7)
s3 = phone_scene("s3_", B / "s3.mp4", 0, 12.0,
                 caption_png("s3", ["Ayush.", "Friday, 8 PM.", "Two arena tickets."], "Meet the shopper"),
                 0.3, 11.6, trimmed=True)
# the offer chip arrives once the confirmation shows (last 4 s)
chip = caption_png("s3chip", ["Ayush.", "Friday, 8 PM.", "Two arena tickets."], "Meet the shopper",
                   "Reserve parking near the venue  |  43.5% likely to accept")
s3b = B / "s3c.mp4"
run("ffmpeg", "-y", "-i", str(s3), "-loop", "1", "-i", str(chip), "-filter_complex",
    "[1:v]format=rgba,fade=in:st=10.6:d=0.4:alpha=1[c];[0:v][c]overlay=0:0:enable='gte(t,10.6)':shortest=1[o]",
    "-map", "[o]", "-t", "12", "-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "16", str(s3b))
s4 = phone_scene("s4", phone, 17.2, 6.0,
                 caption_png("s4", ["Every choice", "explained.", "Every answer", "learned."]), 0.3, 5.6)

# S2: the platform home in a window
s2 = B / "s2.mp4"
run("ffmpeg", "-y", "-loop", "1", "-i", str(window_bg()), "-ss", "0.8", "-t", "5", "-i", str(home),
    "-loop", "1", "-i", str(pill_png("s2", "One offer. Picked in about a millisecond.")),
    "-filter_complex",
    f"[1:v]crop=1440:810:0:0,scale={CLIP[2]}:{CLIP[3]}:flags=lanczos,fps=30[v];[0:v][v]overlay={CLIP[0]}:{CLIP[1]}:shortest=1[a];"
    "[2:v]format=rgba,fade=in:st=0.4:d=0.4:alpha=1[c];[a][c]overlay=0:0:shortest=1,fade=in:0:6,fade=out:st=4.8:d=0.2[o]",
    "-map", "[o]", "-t", "5", "-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "16", str(s2))

# S5: Jessica's four placements, one tile per beat pair
tiles = [("1-cart", "Cart"), ("2-payment", "Payment"), ("3-confirmation", "Confirmation"), ("4-status", "Order status")]
grid = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
d = ImageDraw.Draw(grid)
for i, (f, label) in enumerate(tiles):
    x, y = 100 + (i % 2) * 920, 50 + (i // 2) * 490
    t = Image.open(W / f"jess-{f}.png").convert("RGB").resize((800, 450), Image.Resampling.LANCZOS)
    tile = Image.new("RGBA", (800, 450))
    tile.paste(t, (0, 0), rounded_mask(800, 450, 22))
    tl = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    shadow(tl, (x, y, x + 800, y + 450), 22)
    tl.paste(tile, (x, y), tile)
    ImageDraw.Draw(tl).text((x + 6, y + 460), label, font=font(30), fill=PURPLE)
    tl.save(B / f"tile{i}.png")
s5 = B / "s5.mp4"
ins: list[str] = []
flt = "[0:v]format=rgba[b];"
prev = "b"
for i in range(4):
    ins += ["-loop", "1", "-i", str(B / f"tile{i}.png")]
    flt += (f"[{i + 1}:v]format=rgba,fade=in:st={0.2 + i * 0.9}:d=0.35:alpha=1[t{i}];"
            f"[{prev}][t{i}]overlay=0:0:shortest=1[o{i}];")
    prev = f"o{i}"
flt += f"[{prev}]fade=out:st=3.8:d=0.2,format=yuv420p[o]"
background().save(B / "bg.png")
run("ffmpeg", "-y", "-loop", "1", "-i", str(B / "bg.png"),
    *ins, "-filter_complex", flt, "-map", "[o]", "-t", "4", "-r", "30", "-pix_fmt", "yuv420p",
    "-c:v", "libx264", "-crf", "16", str(s5))

# concat
(B / "all.txt").write_text("".join(f"file '{p}'\n" for p in [s1, s2, s3b, s4, s5]))
silent = B / "silent.mp4"
run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(B / "all.txt"), "-c", "copy", str(silent))

# ---------- sound ----------
SR = 44100
N = SR * 30
t = np.arange(N) / SR
mus = np.zeros(N)
beat = 0.5  # 120 bpm so the cuts at 3, 8, 20 and 26 s land on beats
chords = [[261.6, 329.6, 392.0, 493.9], [220.0, 261.6, 329.6, 392.0], [174.6, 220.0, 261.6, 329.6], [196.0, 246.9, 293.7, 392.0]]
for bar in range(15):
    ch = chords[bar % 4]
    s0, e0 = int(bar * 2 * SR), int((bar * 2 + 2.2) * SR)
    e0 = min(e0, N)
    tt = np.arange(e0 - s0) / SR
    env = np.minimum(tt / 0.4, 1) * np.exp(-tt * 0.5)
    for f in ch:
        mus[s0:e0] += 0.05 * np.sin(2 * np.pi * f * tt) * env + 0.03 * np.sin(2 * np.pi * f * 1.004 * tt) * env
for k in range(int(30 / (beat / 2))):
    f = chords[(k // 4) % 4][k % 4] * 2
    s0 = int(k * beat / 2 * SR)
    e0 = min(s0 + int(0.35 * SR), N)
    tt = np.arange(e0 - s0) / SR
    mus[s0:e0] += 0.05 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 9)
for k in range(int(30 / beat)):
    s0 = int(k * beat * SR)
    e0 = min(s0 + int(0.18 * SR), N)
    tt = np.arange(e0 - s0) / SR
    if k % 2 == 0:
        mus[s0:e0] += 0.22 * np.sin(2 * np.pi * (50 + 80 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 18)
    else:
        mus[s0:e0] += np.random.default_rng(k).normal(0, 0.02, e0 - s0) * np.exp(-tt * 28)
mus *= np.minimum(t / 1.0, 1) * np.minimum((30 - t) / 1.5, 1)
mus = mus / np.abs(mus).max() * 0.55
wav = B / "music.wav"
with wave.open(str(wav), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mus * 32767).astype(np.int16).tobytes())

vo = [
    (0.3, "You just paid. Now what?"),
    (3.1, "This engine picks one extra offer, the one most likely to help, and never slows checkout."),
    (8.3, "Meet Ayush. Friday night, phone in hand, two arena tickets. He spends a little more, and he never misses a show. The engine offers him parking by the venue."),
    (20.3, "Ask it why, and it shows its work. Say yes, and you watch it learn."),
    (26.3, "Four moments, one session."),
]
inputs: list[str] = []
delays = ""
for i, (at, text) in enumerate(vo):
    aif = B / f"vo{i}.aiff"
    run("say", "-v", "Samantha", "-r", "192" if i == 1 else "178", "-o", str(aif), text)
    print(f"vo{i}: {dur(aif):.1f}s from {at}s")
    inputs += ["-i", str(aif)]
    delays += f"[{i + 1}:a]adelay={int(at * 1000)}|{int(at * 1000)},volume=1.6[v{i}];"
mix = delays + "".join(f"[v{i}]" for i in range(len(vo))) + f"amix=inputs={len(vo)}:normalize=0[vo];"
mix += "[0:a]volume=0.55[m];[m][vo]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[a]"
out = ROOT / "tme-first-30s.mp4"
run("ffmpeg", "-y", "-i", str(wav), *inputs, "-i", str(silent), "-filter_complex", mix,
    "-map", f"{len(vo) + 1}:v", "-map", "[a]", "-t", "30", "-c:v", "libx264", "-crf", "17",
    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out))
print(out, f"{dur(out):.2f}s", f"{out.stat().st_size / 1e6:.1f} MB")
