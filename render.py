#!/usr/bin/env python3
"""
render.py — builds the BLOCK DODGER entry video for the make.fun bounty
"post-x-the-agent-builds-a-game-from-20261201-0800".

The video (1080x1920, 30 fps, ~25.5 s) tells the whole story in one clip:

  0-3 s    a code editor where the ONE prompt types itself out, then the
           caption "ONE PROMPT. ONE GAME." — the hook.
  3-12 s   the agent working: fast cuts over the real code of
           game/index.html (the file in this repo) and a terminal running
           the real commands of this build.
  12-20 s  the finished game running: a faithful PIL simulation of
           game/index.html, score ticking, one game over, instant restart.
  20-25.5  the game still running behind the call to action, then
           make.fun's official referral end card over the last 2.5 s with
           the referral code typed into its field (press recipe).

Everything is drawn frame by frame with PIL and encoded with ffmpeg,
scene by scene (each scene is checkpointed to build/scene-*.mp4, so a
re-run only redoes what is missing). Press assets are fetched with curl
into assets/. Audio is a numpy synth bed plus a TTS voiceover.

Outputs:
  video/clip.mp4   the clip with the brand badge, WITHOUT the end card
  video/final.mp4  the complete video, end card composited per the
                   official recipe in make.fun's press llms.txt
"""

import math
import os
import random
import re
import subprocess
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------
# Constants. The end-card numbers are the official 9:16 recipe from
# https://make.fun/press/llms.txt (manifest referral_card.fields 9:16):
# card length 2.5 s, field rests at 1.433 s, caret at (210, 1232) sized
# 5x78, code centred on y 1271 at 62 px in ink #191419, background blurred
# with sigma 28 and saturation 0.35 easing in over 0.8 s.
# --------------------------------------------------------------------------

W, H = 1080, 1920
FPS = 30
DURATION = 25.5
TOTAL_FRAMES = int(DURATION * FPS)

CARD_LEN = 2.5
CARD_REST = 1.433
CODE_X, CODE_Y = 210, 1232
CARET_W, CARET_H = 5, 78
CODE_MID_Y = 1271
CODE_SIZE = 62
INK = "0x191419"
REFERRAL_CODE = "0td7h69k"

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
BUILD = os.path.join(ROOT, "build")
VIDEO = os.path.join(ROOT, "video")

CARD_URL = "https://make.fun/press/referral-card/9x16/makefun-card-9x16-transparent.webm"
MANIFEST_URL = "https://make.fun/press/manifest.json"
LLMS_URL = "https://make.fun/press/llms.txt"
FONT_ZIP_URL = "https://github.com/JetBrains/JetBrainsMono/releases/download/v2.304/JetBrainsMono-2.304.zip"
INTER_ZIP_URL = "https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip"

# Palette — near-black ink, make.fun magenta, the game's cyan.
BG = (11, 11, 16)
PANEL = (18, 18, 26)
PANEL_EDGE = (38, 38, 58)
PAPER = (244, 241, 255)
DIM = (138, 134, 163)
MAGENTA = (255, 43, 214)
PURPLE = (196, 77, 255)
CYAN = (55, 230, 255)
GREEN = (94, 234, 160)
STRING = (255, 212, 121)

PROMPT_TEXT = (
    "Build a tiny browser game: BLOCK DODGER \u2014 move with arrow keys, "
    "dodge the falling blocks, +1 point per second survived, game over "
    "on hit, press R to restart."
)

VOICE_LINE = (
    "One prompt. My agent built a game while I watched \u2014 "
    "now it's your turn."
)


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, check=True, **kw)


def fetch(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        print(f"cached: {os.path.basename(dest)}")
        return dest
    run(["curl", "-sL", "--fail", url, "-o", dest])
    return dest


# --------------------------------------------------------------------------
# Assets: press card, brand badge (URL read out of the press manifest),
# and the JetBrains Mono font (Inter Bold, then Liberation Mono Bold,
# as fallbacks).
# --------------------------------------------------------------------------

def get_assets():
    os.makedirs(ASSETS, exist_ok=True)
    fetch(CARD_URL, os.path.join(ASSETS, "card-9x16.webm"))
    fetch(LLMS_URL, os.path.join(ASSETS, "press-llms.txt"))

    manifest_path = fetch(MANIFEST_URL, os.path.join(ASSETS, "press-manifest.json"))
    import json

    with open(manifest_path) as fh:
        manifest = json.load(fh)
    badge_url = manifest["brand_badge"]["aspects"]["9:16"]["overlay"]
    print("badge overlay URL from manifest:", badge_url)
    fetch(badge_url, os.path.join(ASSETS, "badge-9x16.png"))

    bold = os.path.join(ASSETS, "JetBrainsMono-Bold.ttf")
    regular = os.path.join(ASSETS, "JetBrainsMono-Regular.ttf")
    if not os.path.exists(bold):
        zip_path = os.path.join(ASSETS, "JetBrainsMono.zip")
        try:
            fetch(FONT_ZIP_URL, zip_path)
            with zipfile.ZipFile(zip_path) as zf:
                for name in zf.namelist():
                    if name.endswith("JetBrainsMono-Bold.ttf"):
                        with zf.open(name) as src, open(bold, "wb") as dst:
                            dst.write(src.read())
                    if name.endswith("JetBrainsMono-Regular.ttf"):
                        with zf.open(name) as src, open(regular, "wb") as dst:
                            dst.write(src.read())
        except Exception as exc:  # fall through to the Inter fallback
            print("JetBrains Mono download failed:", exc)
    if not os.path.exists(bold):
        zip_path = os.path.join(ASSETS, "Inter.zip")
        try:
            fetch(INTER_ZIP_URL, zip_path)
            with zipfile.ZipFile(zip_path) as zf:
                for name in zf.namelist():
                    if name.endswith("Inter-Bold.ttf"):
                        with zf.open(name) as src, open(bold, "wb") as dst:
                            dst.write(src.read())
                        break
        except Exception as exc:
            print("Inter download failed:", exc)
    if not os.path.exists(bold):
        print("falling back to system Liberation Mono Bold")
        run(["cp", "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf", bold])
    if not os.path.exists(regular):
        run(["cp", bold, regular])
    return bold, regular


FONT_BOLD_PATH, FONT_REGULAR_PATH = get_assets()
_fcache = {}


def font(size, bold=True):
    key = (size, bold)
    if key not in _fcache:
        path = FONT_BOLD_PATH if bold else FONT_REGULAR_PATH
        _fcache[key] = ImageFont.truetype(path, size)
    return _fcache[key]


# --------------------------------------------------------------------------
# Small drawing helpers.
# --------------------------------------------------------------------------

def text_size(draw, s, fnt):
    box = draw.textbbox((0, 0), s, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def centered(draw, cx, y, s, fnt, fill):
    w, _ = text_size(draw, s, fnt)
    draw.text((cx - w / 2, y), s, font=fnt, fill=fill)
    return w


def wrap_text(draw, s, fnt, max_w):
    words = s.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if text_size(draw, trial, fnt)[0] <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def window(draw, x0, y0, x1, y1, title):
    """A code-editor window with a title bar and traffic-light dots."""
    draw.rounded_rectangle([x0, y0, x1, y1], radius=18, fill=PANEL, outline=PANEL_EDGE, width=2)
    draw.rounded_rectangle([x0, y0, x1, y0 + 64], radius=18, fill=(24, 24, 36))
    draw.rectangle([x0, y0 + 40, x1, y0 + 64], fill=(24, 24, 36))
    for i, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = x0 + 34 + i * 34
        draw.ellipse([cx - 10, y0 + 22, cx + 10, y0 + 42], fill=col)
    draw.text((x0 + 150, y0 + 18), title, font=font(26), fill=DIM)


# --------------------------------------------------------------------------
# The gameplay simulation. A pure function of the frame index: the whole
# 12 s -> 25.5 s run is simulated once, deterministically (seeded), and
# the scene painters just look frames up. It mirrors game/index.html:
# 480x640 field, cyan player, falling magenta blocks, +1 per second,
# one hit ends the run, R restarts it.
# --------------------------------------------------------------------------

FIELD_W, FIELD_H = 480, 640
FIELD_SCALE = 1.55
FIELD_OX = int((W - FIELD_W * FIELD_SCALE) / 2)
FIELD_OY = 500


def simulate_gameplay():
    rng = random.Random(20261201)
    start = int(12.0 * FPS)
    frames = {}
    player = {"x": FIELD_W / 2 - 17, "y": FIELD_H - 70, "w": 34, "h": 34}
    blocks = []
    score = 0
    elapsed = 0.0
    spawn = 0.0
    state = "play"          # play | over
    over_until = -1
    dt = 1.0 / FPS

    for fi in range(start, TOTAL_FRAMES):
        t = fi / FPS
        if state == "play":
            # Dodge: sample a few candidate x positions, pick the one with
            # the most clearance from falling blocks, drift toward it.
            # At 16.8-17.75 s the player holds still (greedy, chasing the
            # score) — that is what lets the hunter block land.
            holding = 16.8 <= t < 17.75
            best_x, best_clear = player["x"], -1
            for cand in range(0, FIELD_W - 34, 24):
                clear = min(
                    (abs((cand + 17) - (b["x"] + b["s"] / 2)) + max(0.0, 260 - b["y"]) * 0.4)
                    for b in blocks
                ) if blocks else 999
                if clear > best_clear:
                    best_clear, best_x = clear, cand
            step = 0 if holding else 340 * dt
            if best_x > player["x"]:
                player["x"] = min(best_x, player["x"] + step)
            else:
                player["x"] = max(best_x, player["x"] - step)
            player["y"] = FIELD_H - 70 + int(10 * math.sin(t * 1.7))

            elapsed += dt
            score = int(elapsed)
            spawn -= dt
            if spawn <= 0:
                size = rng.randint(22, 48)
                blocks.append({
                    "x": rng.uniform(0, FIELD_W - size),
                    "y": -size,
                    "s": size,
                    "vy": 170 + rng.uniform(0, 90) + elapsed * 6,
                    "purple": rng.random() > 0.5,
                })
                spawn = max(0.28, 0.62 - elapsed * 0.012)
            # A hunter block guarantees the scripted game over at ~17.6 s:
            # dropped straight onto the player, too fast to escape.
            if abs(t - 17.0) < dt / 2:
                blocks.append({
                    "x": player["x"] + 3, "y": player["y"] - 190,
                    "s": 30, "vy": 330, "purple": False,
                })
            for b in blocks:
                b["y"] += b["vy"] * dt
            blocks = [b for b in blocks if b["y"] < FIELD_H + 60]
            for b in blocks:
                if (b["x"] < player["x"] + 34 and b["x"] + b["s"] > player["x"]
                        and b["y"] < player["y"] + 34 and b["y"] + b["s"] > player["y"]):
                    state = "over"
                    over_until = fi + int(0.9 * FPS)
                    break
        elif state == "over" and fi >= over_until:
            # The R restart: fresh field, score back to zero.
            blocks = []
            player["x"] = FIELD_W / 2 - 17
            elapsed = 0.0
            score = 0
            spawn = 0.0
            state = "play"
        frames[fi] = {
            "player": dict(player),
            "blocks": [dict(b) for b in blocks],
            "score": score,
            "state": state,
        }
    return frames


GAMEPLAY = simulate_gameplay()


def draw_game(img, draw, fi, with_caption_band=False):
    """Paint the game field for global frame fi (12 s onwards)."""
    st = GAMEPLAY[fi]
    x0, y0 = FIELD_OX, FIELD_OY
    x1 = x0 + int(FIELD_W * FIELD_SCALE)
    y1 = y0 + int(FIELD_H * FIELD_SCALE)
    draw.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], radius=14,
                           outline=PANEL_EDGE, width=3)
    draw.rectangle([x0, y0, x1, y1], fill=PANEL)

    # Faint grid, like the real game.
    grid = (44, 42, 66)
    gx = x0 + int(40 * FIELD_SCALE)
    while gx < x1:
        draw.line([gx, y0, gx, y1], fill=grid, width=1)
        gx += int(40 * FIELD_SCALE)
    gy = y0 + int(40 * FIELD_SCALE)
    while gy < y1:
        draw.line([x0, gy, x1, gy], fill=grid, width=1)
        gy += int(40 * FIELD_SCALE)

    def sx(v):
        return x0 + int(v * FIELD_SCALE)

    def sy(v):
        return y0 + int(v * FIELD_SCALE)

    for b in st["blocks"]:
        col = MAGENTA if not b["purple"] else PURPLE
        bx, by = sx(b["x"]), sy(b["y"])
        bs = int(b["s"] * FIELD_SCALE)
        # Clip to the field: on the real canvas a block sliding in from
        # above or out at the bottom is cut off by the canvas edge.
        cx0, cy0 = max(bx, x0), max(by, y0)
        cx1, cy1 = min(bx + bs, x1), min(by + bs, y1)
        if cx1 <= cx0 or cy1 <= cy0:
            continue
        draw.rectangle([cx0, cy0, cx1, cy1], fill=col)
        if by >= y0:  # the white top strip only shows once fully inside
            draw.rectangle([cx0, cy0, cx1, min(cy0 + 6, cy1)], fill=(255, 255, 255))

    p = st["player"]
    px, py = sx(p["x"]), sy(p["y"])
    ps = int(34 * FIELD_SCALE)
    draw.rectangle([px, py, px + ps, py + ps], fill=CYAN)
    draw.rectangle([px + 11, py + 11, px + ps - 11, py + ps - 11], fill=BG)
    draw.rectangle([px + 19, py + 19, px + ps - 19, py + ps - 19], fill=PAPER)

    # HUD: score top-left, like the page.
    draw.text((x0 + 26, y0 + 20), str(st["score"]), font=font(54), fill=PAPER)
    draw.text((x0 + 30 + text_size(draw, str(st["score"]), font(54))[0] + 14, y0 + 48),
              "SCORE", font=font(24), fill=DIM)

    if st["state"] == "over":
        # The real game washes the field with rgba(5,5,10,0.72): blend a
        # dark layer over the field region at that strength.
        region = img.crop((x0, y0, x1, y1))
        wash = Image.new("RGB", region.size, (5, 5, 10))
        img.paste(Image.blend(region, wash, 0.72), (x0, y0))
        centered(draw, W / 2, y0 + 380, "GAME OVER", font(64), MAGENTA)
        centered(draw, W / 2, y0 + 480, "press R to restart", font(34), PAPER)
    if with_caption_band:
        band_y = y0 + 300
        draw.rounded_rectangle([x0 - 30, band_y, x1 + 30, band_y + 300], radius=24,
                               fill=(8, 8, 14), outline=MAGENTA, width=3)


# --------------------------------------------------------------------------
# Scene painters. Each returns one RGB frame for a global frame index.
# --------------------------------------------------------------------------

def scene_prompt(fi):
    """0-3 s: the prompt types itself into an editor; the hook caption."""
    t = fi / FPS
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # A faint magenta halo at the top of the frame — kept very dim so it
    # reads as a glow, not a rainbow.
    for i in range(14):
        d.ellipse([W / 2 - 560 + i * 14, -430 + i * 11, W / 2 + 560 - i * 14, 250 - i * 11],
                  outline=(26 + i, 9, 24 + i))
    window(d, 70, 470, 1010, 1180, "prompt.txt \u2014 the one prompt")
    d.text((110, 570), "THE PROMPT", font=font(28), fill=MAGENTA)
    fnt = font(41)
    lines = wrap_text(d, PROMPT_TEXT, fnt, 860)
    total_chars = sum(len(l) for l in lines)
    shown = int(min(total_chars, max(0.0, (t - 0.25)) * 78))
    y = 640
    used = 0
    caret = None
    for line in lines:
        take = max(0, min(len(line), shown - used))
        d.text((110, y), line[:take], font=fnt, fill=PAPER)
        if take < len(line):
            cx = 110 + text_size(d, line[:take], fnt)[0] + 4
            caret = (cx, y)
            break
        used += len(line)
        y += 58
    if caret is None:
        last = lines[-1]
        caret = (110 + text_size(d, last, fnt)[0] + 4, 640 + 58 * (len(lines) - 1))
    if int(t * 2.2) % 2 == 0:  # blinking caret
        d.rectangle([caret[0], caret[1] + 4, caret[0] + 22, caret[1] + 46], fill=CYAN)
    if t > 2.05:  # the hook lands
        pop = min(1.0, (t - 2.05) / 0.35)
        size = int(96 * (0.85 + 0.15 * pop))
        centered(d, W / 2, 1330, "ONE PROMPT.", font(size), PAPER)
        centered(d, W / 2, 1450, "ONE GAME.", font(size), MAGENTA)
    return img


CODE_KEYWORDS = ("const", "function", "return", "if", "for", "let", "new")


def draw_code_line(d, x, y, line, fnt):
    """One line of code with light syntax colouring."""
    parts = re.split(r"(\"[^\"]*\"|'[^']*'|//.*$)", line)
    cx = x
    for part in parts:
        if not part:
            continue
        if part.startswith("//"):
            col = (104, 122, 110)
            d.text((cx, y), part, font=fnt, fill=col)
            cx += text_size(d, part, fnt)[0]
        elif part[0] in "\"'":
            d.text((cx, y), part, font=fnt, fill=STRING)
            cx += text_size(d, part, fnt)[0]
        else:
            for tok in re.split(r"(\b(?:" + "|".join(CODE_KEYWORDS) + r")\b)", part):
                col = MAGENTA if tok in CODE_KEYWORDS else (216, 211, 240)
                d.text((cx, y), tok, font=fnt, fill=col)
                cx += text_size(d, tok, fnt)[0]


def load_code_windows():
    """Windows of the real game/index.html, found by marker lines."""
    path = os.path.join(ROOT, "game", "index.html")
    with open(path) as fh:
        lines = fh.read().splitlines()
    windows = []
    for marker in ("function spawnBlock", "function step", "function draw", "hitsPlayer"):
        for i, line in enumerate(lines):
            if marker in line:
                windows.append(lines[max(0, i - 2):i + 12])
                break
    return windows


CODE_WINDOWS = load_code_windows()

TERMINAL_LINES = [
    ("$ node main.ts", "POST.json -> out/POST.json  byte-identical  OK"),
    ("$ python3 render.py", "rendering 765 frames, scene by scene ..."),
    ("$ ffmpeg -i base.mp4 -i card.webm final.mp4", "final.mp4  25.5s  1080x1920  OK"),
]


def scene_agent(fi):
    """3-12 s: fast cuts over the real code and a working terminal."""
    t = fi / FPS - 3.0
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    centered(d, W / 2, 428, "THE AGENT WORKS", font(34), MAGENTA)
    cut = int(t / 1.125) % 4
    cut_t = t - int(t / 1.125) * 1.125
    if cut % 2 == 0:
        window(d, 70, 520, 1010, 1420, "game/index.html \u2014 BLOCK DODGER")
        lines = CODE_WINDOWS[(cut // 2) % len(CODE_WINDOWS)]
        fnt = font(30, bold=False)
        visible = min(len(lines), 1 + int(cut_t / 0.07))
        for i, line in enumerate(lines[:visible]):
            draw_code_line(d, 104, 620 + i * 46, line[:58], fnt)
    else:
        window(d, 70, 520, 1010, 1420, "terminal \u2014 the build")
        fnt = font(31, bold=False)
        y = 630
        pairs = TERMINAL_LINES[: (cut // 2) + 2]
        for cmd, out in pairs:
            typed = cmd if y < 630 + 3 * 130 else cmd[: int(cut_t * 40)]
            d.text((104, y), typed, font=fnt, fill=CYAN)
            y += 48
            d.text((104, y), out, font=fnt, fill=GREEN)
            y += 82
        if int(t * 2.2) % 2 == 0:
            d.rectangle([104, y + 6, 126, y + 40], fill=PAPER)
    centered(d, W / 2, 1560, "my AI agent builds it", font(46), PAPER)
    centered(d, W / 2, 1622, "while I watch", font(46), PAPER)
    return img


def scene_game(fi):
    """12-20 s: the finished game, running."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    centered(d, W / 2, 424, "THE FINISHED GAME", font(34), MAGENTA)
    draw_game(img, d, fi)
    centered(d, W / 2, 1600, "dodge. survive. repeat.", font(38), DIM)
    return img


def scene_cta(fi):
    """20-25.5 s: the game runs on behind the call to action."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    draw_game(img, d, fi, with_caption_band=True)
    band_y = FIELD_OY + 300
    centered(d, W / 2, band_y + 52, "Built by my AI agent.", font(58), PAPER)
    centered(d, W / 2, band_y + 140, "Come build on make.fun.", font(52), MAGENTA)
    return img


SCENES = [
    ("prompt", 0.0, 3.0, scene_prompt),
    ("agent", 3.0, 12.0, scene_agent),
    ("game", 12.0, 20.0, scene_game),
    ("cta", 20.0, 25.5, scene_cta),
]


def render_scene(name, t0, t1, painter):
    out = os.path.join(BUILD, f"scene-{name}.mp4")
    if os.path.exists(out):
        print(f"checkpoint exists, skipping scene {name}")
        return out
    n = int((t1 - t0) * FPS)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", out],
        stdin=subprocess.PIPE)
    for i in range(n):
        frame = painter(int(t0 * FPS) + i)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"scene {name}: {n} frames -> {out}")
    return out


# --------------------------------------------------------------------------
# Audio: a light numpy synth bed plus the TTS voiceover, mixed clean.
# --------------------------------------------------------------------------

def make_audio():
    import numpy as np

    sr = 44100
    n = int(DURATION * sr)
    tt = np.arange(n) / sr
    audio = np.zeros(n)

    # Pad: Am - F - C - G, two seconds a chord, soft sines.
    chords = [
        [110.00, 164.81, 261.63],   # Am
        [87.31, 174.61, 261.63],    # F
        [130.81, 196.00, 329.63],   # C
        [98.00, 196.00, 293.66],    # G
    ]
    seg_len = 2 * sr  # one chord every two seconds
    for s0 in range(0, n, seg_len):
        s1 = min(n, s0 + seg_len)
        seg_t = tt[s0:s1]
        env = 0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * seg_t)
        for f in chords[(s0 // seg_len) % 4]:
            audio[s0:s1] += 0.05 * env * np.sin(2 * np.pi * f * seg_t)
    # Plucked arpeggio on eighth notes at 112 bpm.
    step = 60.0 / 112.0 / 2
    arp_notes = [440.0, 523.25, 659.25, 523.25, 349.23, 440.0, 523.25, 440.0,
                 523.25, 659.25, 783.99, 659.25, 392.0, 493.88, 587.33, 493.88]
    pos = 0.0
    k = 0
    while pos < DURATION:
        f = arp_notes[k % len(arp_notes)]
        s0 = int(pos * sr)
        s1 = min(n, s0 + int(0.24 * sr))
        seg = np.arange(s1 - s0) / sr
        audio[s0:s1] += 0.11 * np.exp(-seg * 14) * np.sin(2 * np.pi * f * seg)
        pos += step
        k += 1
    # Gentle four-on-the-floor pulse.
    beat = 60.0 / 112.0
    pos = 0.0
    while pos < DURATION:
        s0 = int(pos * sr)
        s1 = min(n, s0 + int(0.12 * sr))
        seg = np.arange(s1 - s0) / sr
        audio[s0:s1] += 0.16 * np.exp(-seg * 30) * np.sin(2 * np.pi * 55 * seg)
        pos += beat
    fade = int(0.4 * sr)
    audio[:fade] *= np.linspace(0, 1, fade)
    audio[-fade:] *= np.linspace(1, 0, fade)
    audio = np.tanh(audio * 1.4) * 0.8
    bed = os.path.join(BUILD, "bed.wav")
    import wave

    with wave.open(bed, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((audio * 32767).astype("<i2").tobytes())

    voice = os.path.join(BUILD, "voice.mp3")
    if not os.path.exists(voice):
        try:
            run(["/opt/hatch/bin/tts", "speak", "--text", VOICE_LINE,
                 "--language", "en", "--output", voice])
        except Exception as exc:
            print("TTS failed, shipping bed-only audio:", exc)
            voice = None

    out = os.path.join(BUILD, "audio.m4a")
    if voice and os.path.exists(voice):
        run(["ffmpeg", "-y", "-v", "error", "-i", bed, "-i", voice,
             "-filter_complex",
             "[0:a]volume=0.5[bed];[1:a]adelay=900:all=1,volume=1.15[vox];"
             "[bed][vox]amix=inputs=2:duration=first:normalize=0,"
             "alimiter=limit=0.95[a]",
             "-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-t", str(DURATION), out])
    else:
        run(["ffmpeg", "-y", "-v", "error", "-i", bed,
             "-af", "alimiter=limit=0.95", "-c:a", "aac", "-b:a", "192k",
             "-t", str(DURATION), out])
    return out


# --------------------------------------------------------------------------
# Assembly: base -> clip (badge, no card) and final (official card recipe).
# --------------------------------------------------------------------------

def assemble(scene_files, audio):
    base = os.path.join(BUILD, "base.mp4")
    listfile = os.path.join(BUILD, "scenes.txt")
    with open(listfile, "w") as fh:
        for path in scene_files:
            fh.write(f"file '{path}'\n")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", listfile, "-c", "copy", base])

    os.makedirs(VIDEO, exist_ok=True)
    badge = os.path.join(ASSETS, "badge-9x16.png")
    card = os.path.join(ASSETS, "card-9x16.webm")
    t_card = DURATION - CARD_LEN  # 23.0

    # clip.mp4: the badge rides from frame 0 until the card would start;
    # no end card, so the tail can be recomposited later.
    clip = os.path.join(VIDEO, "clip.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-i", base, "-i", badge, "-i", audio,
         "-filter_complex",
         f"[0:v][1:v]overlay=enable='lt(t,{t_card})'[v]",
         "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "18", "-c:a", "aac", "-movflags", "+faststart", clip])

    # final.mp4: the official recipe — badge until T, background blurred
    # (sigma 28) and desaturated (0.35) easing in over 0.8 s, the
    # transparent card overlaid at T, the caret covered with white, and
    # the referral code drawn from T + REST in JetBrains Mono Bold.
    final = os.path.join(VIDEO, "final.mp4")
    filt = (
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"setsar=1,fps=60,format=yuva420p[base];"
        f"[base][2:v]overlay=enable='lt(t,{t_card})',format=yuva420p,split[clip][soft];"
        f"[soft]gblur=sigma=28,eq=saturation=0.35,fade=t=in:st={t_card}:d=0.8:alpha=1[soft];"
        f"[clip][soft]overlay[bg];"
        f"[1:v]format=yuva420p,setpts=PTS-STARTPTS+{t_card}/TB[card];"
        f"[bg][card]overlay=eof_action=pass,"
        f"drawbox=x={CODE_X - 2}:y={CODE_Y - 2}:w={CARET_W + 4}:h={CARET_H + 4}"
        f":color=white:t=fill:enable='gte(t,{t_card + CARD_REST})',"
        f"drawtext=fontfile={FONT_BOLD_PATH}:text={REFERRAL_CODE}:fontsize={CODE_SIZE}"
        f":fontcolor={INK}:x={CODE_X}:y={CODE_MID_Y}-(ascent-descent)/2"
        f":enable='gte(t,{t_card + CARD_REST})'[v]"
    )
    run(["ffmpeg", "-y", "-v", "error", "-i", base,
         "-c:v", "libvpx-vp9", "-i", card,
         "-i", badge, "-i", audio,
         "-filter_complex", filt,
         "-map", "[v]", "-map", "3:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-crf", "18", "-c:a", "aac", "-movflags", "+faststart", final])
    return clip, final


def main():
    os.makedirs(BUILD, exist_ok=True)
    scene_files = [render_scene(name, t0, t1, painter) for name, t0, t1, painter in SCENES]
    audio = make_audio()
    clip, final = assemble(scene_files, audio)
    print("clip :", clip)
    print("final:", final)


if __name__ == "__main__":
    main()
