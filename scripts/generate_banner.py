#!/usr/bin/env python3
"""
Generate the animated profile banner
(assets/banner-light.svg & assets/banner-dark.svg) from config.json and a
portrait image, which is turned into ASCII art.

Usage (from the repo root):
    pip install -r scripts/requirements.txt
    python scripts/generate_banner.py

Everything (fonts included) is embedded in the SVG, so it renders exactly the
same on GitHub. Animations use CSS + SMIL, both of which run inside <img>.
"""
from __future__ import annotations

import base64
import glob
import io
import json
import os
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")
BOLD = os.path.join(FONTS, "Inter-ExtraBold.ttf")
SEMI = os.path.join(FONTS, "Inter-SemiBold.ttf")
SANS = os.path.join(FONTS, "Inter-Regular.ttf")
MONO = os.path.join(FONTS, "JetBrainsMono-Regular.ttf")

# ------------------------------------------------------------------ layout --
W, H = 960, 540
FRAME = (40, 76, 330, 330)          # portrait frame x, y, w, h
RIGHT_X = 412                       # left edge of the text column
RIGHT_W = 508                       # width of the text column
MONO_ADVANCE = 0.6                  # JetBrains Mono advance = 0.6 em
LINE_HEIGHT = 1.12
CHAR_ASPECT = LINE_HEIGHT / MONO_ADVANCE


# ------------------------------------------------------------------- fonts --
def font_face(path: str, family: str, text: str) -> str:
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    font = subset.load_font(path, opts)
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(set(text + " "))))
    sub.subset(font)
    buf = io.BytesIO()
    subset.save_font(font, buf, opts)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{b64}) format('woff2');}}"


_fonts: dict[str, TTFont] = {}


def text_width(path: str, text: str, size: float, tracking: float = 0) -> float:
    font = _fonts.setdefault(path, TTFont(path))
    cmap, hmtx, upm = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
    total = sum(hmtx[cmap[ord(c)]][0] if ord(c) in cmap else upm * 0.5 for c in text)
    return total * size / upm + tracking * len(text)


def wrap(text: str, path: str, size: float, max_w: float) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and text_width(path, trial, size) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------------- ascii --
def find_photo(cfg: dict) -> str | None:
    p = cfg.get("photo")
    if p and os.path.exists(os.path.join(ROOT, p)):
        return os.path.join(ROOT, p)
    for ext in ("png", "jpg", "jpeg", "webp"):
        hits = glob.glob(os.path.join(ROOT, "assets", f"photo.{ext}"))
        if hits:
            return hits[0]
    return None


def photo_to_ascii(path: str, cfg: dict) -> tuple[list[str], list[list[str | None]]]:
    """Return ASCII rows and, per character, its colour from the photo (hex)."""
    cols = int(cfg.get("ascii_columns", 72))
    ramp = cfg.get("ascii_ramp", "@%#*+=-:. ")
    src = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    alpha = src.getchannel("A")
    bg = Image.new("RGBA", src.size, (255, 255, 255, 255))
    rgb = Image.alpha_composite(bg, src).convert("RGB")
    gray = rgb.convert("L")
    bbox = ImageOps.invert(gray).point(lambda v: 255 if v > 20 else 0).getbbox()
    if bbox:
        rgb, gray, alpha = rgb.crop(bbox), gray.crop(bbox), alpha.crop(bbox)

    rows = max(1, round(rgb.height / rgb.width * cols / CHAR_ASPECT))
    # Thicken dark outlines before shrinking so eyes, nose and mouth survive.
    k = max(3, (rgb.width // cols) // 2 * 2 + 1)
    lines_img = gray.filter(ImageFilter.MinFilter(k))
    lum = Image.blend(gray, lines_img, float(cfg.get("ascii_line_boost", 0.6)))
    lum = ImageOps.autocontrast(lum, cutoff=1)
    lum = ImageEnhance.Brightness(lum).enhance(float(cfg.get("ascii_brightness", 1.0)))
    lum = ImageEnhance.Contrast(lum).enhance(float(cfg.get("ascii_contrast", 1.4)))
    lum = lum.resize((cols, rows), Image.LANCZOS)
    a = alpha.resize((cols, rows), Image.BOX)

    sat = float(cfg.get("ascii_saturation", 1.25))
    col = ImageEnhance.Color(rgb).enhance(sat).resize((cols, rows), Image.BOX)
    col = col.quantize(colors=int(cfg.get("ascii_palette_size", 20)), method=Image.Quantize.MEDIANCUT).convert("RGB")
    # make the lines in the colour image as dark as in the luminance image
    cutoff = int(cfg.get("ascii_background_cutoff", 240))
    lp, ap, cp = lum.load(), a.load(), col.load()
    lines, colors = [], []
    for y in range(rows):
        row, crow = [], []
        for x in range(cols):
            v = lp[x, y]
            if ap[x, y] < 60 or v >= cutoff and not cfg.get("ascii_color", True):
                row.append(" "); crow.append(None); continue
            if cfg.get("ascii_color", True):
                # colour carries the picture, so only use solid glyphs
                cramp = cfg.get("ascii_color_ramp", "@%#*+=")
                ch = cramp[min(len(cramp) - 1, v * len(cramp) // 256)]
            else:
                ch = ramp[min(len(ramp) - 1, v * len(ramp) // 256)]
            r, g, b = cp[x, y]
            if v < 60 and r + g + b < 330:  # outlines / hair: deep ink colour
                r, g, b = (min(r, 35), min(g, 35), min(b, 45))
            dk = float(cfg.get("ascii_color_darken", 0.85))  # contrast on the light frame
            r, g, b = int(r * dk), int(g * dk), int(b * dk)
            row.append(ch); crow.append(f"#{r:02x}{g:02x}{b:02x}")
        lines.append("".join(row)); colors.append(crow)
    # trim empty rows
    keep = [i for i, l in enumerate(lines) if l.strip()]
    if keep:
        lines, colors = lines[keep[0]:keep[-1] + 1], colors[keep[0]:keep[-1] + 1]
    return lines, colors


def load_ascii(cfg: dict) -> tuple[list[str], list[list[str | None]] | None]:
    txt = cfg.get("ascii_text_file")
    if txt and os.path.exists(os.path.join(ROOT, txt)):
        with open(os.path.join(ROOT, txt), encoding="utf-8") as f:
            return [l.rstrip() for l in f], None
    photo = find_photo(cfg)
    if not photo:
        print("! No photo found in assets/ — the portrait frame will be empty.")
        return [], None
    lines, colors = photo_to_ascii(photo, cfg)
    with open(os.path.join(ROOT, "assets", "ascii.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(l.rstrip() for l in lines) + "\n")
    return lines, (colors if cfg.get("ascii_color", True) else None)


TILE_OPACITY = 0.0  # set from config in main()


def ascii_svg(lines: list[str], colors: list[list[str | None]] | None) -> str:
    """Portrait rows that 'print' in one by one, plus a looping scan line."""
    if not lines:
        return ""
    fx, fy, fw, fh = FRAME
    pad = 14
    bx, by, bw, bh = fx + pad, fy + pad, fw - 2 * pad, fh - 2 * pad
    cols, rows = max(len(l.rstrip()) for l in lines), len(lines)
    size = min(bw / (cols * MONO_ADVANCE), bh / (rows * LINE_HEIGHT))
    lh = size * LINE_HEIGHT
    cw = size * MONO_ADVANCE
    x0 = bx + (bw - cols * cw) / 2
    y0 = by + (bh - rows * lh) / 2 + size * 0.8
    out = [f'<g class="ascii" style="font-size:{size:.3f}px">']
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        delay = f"animation-delay:{0.25 + i * 0.035:.3f}s"
        if colors is None:
            body = line.rstrip()
            lead = len(body) - len(body.lstrip(" "))
            body = body[lead:]
            out.append(f'<text class="row" style="{delay}" x="{x0 + lead * cw:.2f}" y="{y0 + i * lh:.2f}" '
                       f'textLength="{len(body) * cw:.2f}" lengthAdjust="spacing">'
                       f'{escape(body).replace(" ", chr(0xA0))}</text>')
            continue
        # colour mode: one <text> per run of same-coloured characters
        parts, x = [], 0
        crow = colors[i]
        while x < len(line):
            c = crow[x] if x < len(crow) else None
            if c is None:
                x += 1; continue
            start = x
            while x < len(line) and x < len(crow) and crow[x] == c:
                x += 1
            seg = line[start:x]
            if TILE_OPACITY > 0:
                parts.append(f'<rect x="{x0 + start * cw:.2f}" y="{-size * 0.86:.2f}" width="{len(seg) * cw:.2f}" '
                             f'height="{lh + 0.3:.2f}" fill="{c}" opacity="{TILE_OPACITY}"/>')
            parts.append(f'<text x="{x0 + start * cw:.2f}" textLength="{len(seg) * cw:.2f}" '
                         f'lengthAdjust="spacing" fill="{c}">{escape(seg)}</text>')
        out.append(f'<g class="row" style="{delay}" transform="translate(0 {y0 + i * lh:.2f})">{"".join(parts)}</g>')
    out.append("</g>")
    return "\n".join(out)


# ------------------------------------------------------------- animations --
def typing_svg(roles: list[str], x: float, y: float, size: float) -> tuple[str, str]:
    """Typewriter that cycles through `roles` (SMIL, discrete steps)."""
    cw = size * MONO_ADVANCE
    type_dt, erase_dt, hold, gap = 0.055, 0.025, 2.2, 0.35
    slots = []
    for r in roles:
        n = len(r)
        slots.append(n * type_dt + hold + n * erase_dt + gap)
    total = sum(slots)

    def timeline(active: int | None) -> tuple[list[float], list[float]]:
        """(times, widths in chars) for a role; active=None means the cursor."""
        times, vals, t = [0.0], [0.0], 0.0
        for i, r in enumerate(roles):
            n = len(r)
            mine = active is None or active == i
            for k in range(1, n + 1):                       # typing
                times.append(t + k * type_dt)
                vals.append(k if mine else vals[-1] if active is None else 0)
            t_hold_end = t + n * type_dt + hold
            for k in range(n - 1, -1, -1):                  # erasing
                times.append(t_hold_end + (n - k) * erase_dt)
                vals.append(k if mine else 0)
            t += slots[i]
        return times, vals

    def anim(attr: str, times: list[float], vals: list[float], scale: float, offset: float) -> str:
        kt = ";".join(f"{min(1, tt / total):.5f}" for tt in times)
        vs = ";".join(f"{offset + v * scale:.2f}" for v in vals)
        return (f'<animate attributeName="{attr}" dur="{total:.2f}s" repeatCount="indefinite" '
                f'calcMode="discrete" keyTimes="{kt}" values="{vs}"/>')

    defs, body = [], []
    for i, r in enumerate(roles):
        times, vals = timeline(i)
        defs.append(f'<clipPath id="role{i}"><rect x="{x}" y="{y - size}" width="0" height="{size * 1.5}">'
                    f'{anim("width", times, vals, cw, 0)}</rect></clipPath>')
        body.append(f'<text class="role" x="{x}" y="{y}" clip-path="url(#role{i})">{escape(r)}</text>')
    times, vals = timeline(None)
    body.append(f'<rect class="caret" x="{x}" y="{y - size * 0.82:.1f}" width="{size * 0.55:.1f}" '
                f'height="{size * 1.02:.1f}">{anim("x", times, vals, cw, x + 2)}</rect>')
    return "\n".join(defs), "\n".join(body)


def sparkle(cx: float, cy: float, r: float, color: str, delay: float) -> str:
    k = r * 0.28
    d = (f"M{cx} {cy - r} Q{cx + k} {cy - k} {cx + r} {cy} Q{cx + k} {cy + k} {cx} {cy + r} "
         f"Q{cx - k} {cy + k} {cx - r} {cy} Q{cx - k} {cy - k} {cx} {cy - r}Z")
    return (f'<path d="{d}" fill="{color}" style="transform-origin:{cx}px {cy}px;'
            f'animation:twinkle 2.8s ease-in-out {delay}s infinite"/>')


_ICONS: dict | None = None


def tech_icons() -> dict:
    global _ICONS
    if _ICONS is None:
        path = os.path.join(ROOT, "assets", "icons", "tech-icons.json")
        _ICONS = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    return _ICONS


def icon_color(hex_color: str, theme: dict) -> str:
    """Brand colour, unless it would vanish on the pill background."""
    if hex_color == "primary":
        return theme["primary"]
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    dark_theme = theme["pill"].lower() not in ("#ffffff", "#fff")
    if dark_theme and lum < 0.22:
        return theme["text"]
    if not dark_theme and lum > 0.7:
        return theme["text"]
    return hex_color


def marquee_row(items: list, y: float, theme: dict, speed: float, reverse: bool) -> tuple[str, str, dict]:
    """items: "Name" or {"name": "Laravel", "icon": "laravel"} (icon = key in tech-icons.json)."""
    size, ph, gap, padx, isz = 12.5, 30, 10, 12, 15
    icons = tech_icons()
    pills, x, used = [], 0.0, {}
    for it in items:
        name = it["name"] if isinstance(it, dict) else it
        icon = it.get("icon") if isinstance(it, dict) else None
        icon = icon if icon in icons else None
        if icon:
            used[icon] = icons[icon]
        w = text_width(MONO, name, size) + padx * 2 + (isz + 8 if icon else 14)
        pills.append((x, w, name, icon))
        x += w + gap
    set_w = x

    def render(offset: float) -> str:
        out = []
        for px, w, name, icon in pills:
            X = px + offset
            out.append(f'<rect x="{X:.1f}" y="{y}" width="{w:.1f}" height="{ph}" rx="{ph / 2}" class="pill"/>')
            if icon:
                col = icon_color(icons[icon]["hex"], theme)
                out.append(f'<use href="#ic-{icon}" x="{X + padx:.1f}" y="{y + (ph - isz) / 2:.1f}" '
                           f'width="{isz}" height="{isz}" fill="{col}"/>')
                tx = X + padx + isz + 8
            else:
                out.append(f'<circle cx="{X + padx + 3:.1f}" cy="{y + ph / 2}" r="3.2" class="pilldot"/>')
                tx = X + padx + 14
            out.append(f'<text x="{tx:.1f}" y="{y + ph / 2 + 4.3:.1f}" class="pilltext">{escape(name)}</text>')
        return "".join(out)
    frm, to = (-set_w, 0) if reverse else (0, -set_w)
    dur = set_w / speed
    g = (f'<g><animateTransform attributeName="transform" type="translate" from="{frm} 0" to="{to} 0" '
         f'dur="{dur:.1f}s" repeatCount="indefinite"/>{render(0)}{render(set_w)}{render(2 * set_w)}</g>')
    names = "".join(p[2] for p in pills)
    return g, names, used


# ---------------------------------------------------------------- the svg --
def build_svg(cfg: dict, t: dict, portrait: str, portrait_chars: str) -> str:
    first, last = cfg["first_name"], cfg["last_name"]
    greeting = cfg.get("greeting", "hello, i'm")
    roles = cfg.get("roles") or ["developer"]
    location = cfg.get("location", "").upper()
    website = cfg.get("website", "")

    # name, auto-fit to the column
    size = 66
    while size > 36 and text_width(BOLD, f"{first} {last}", size, -1.6) > RIGHT_W:
        size -= 1
    first_w = text_width(BOLD, first + " ", size, -1.6)
    last_w = text_width(BOLD, last, size, -1.6)

    y_greet = 118
    y_name = y_greet + 14 + size * 0.78
    y_squig = y_name + 13
    y_role = y_squig + 36
    bio_size, bio_lh = 15, 23.5
    bio = wrap(cfg.get("bio", ""), SANS, bio_size, RIGHT_W)
    y_bio = y_role + 40

    lx = RIGHT_X + first_w
    squig = f"M{lx + 2:.1f} {y_squig:.1f}" + "".join(
        f" Q{lx + i * 14 - 7:.1f} {y_squig + (5 if i % 2 else -5):.1f} {lx + i * 14:.1f} {y_squig:.1f}"
        for i in range(1, int((last_w - 4) // 14) + 1))
    squig_len = last_w * 1.35

    role_defs, role_svg = typing_svg(roles, RIGHT_X + 24, y_role, 17)
    row1, chars1, ic1 = marquee_row(cfg.get("tech_row_1", []), 438, t, 34, False)
    row2, chars2, ic2 = marquee_row(cfg.get("tech_row_2", []), 478, t, 28, True)
    symbols = "".join(f'<symbol id="ic-{k}" viewBox="0 0 24 24"><path d="{v['path']}"/></symbol>'
                      for k, v in {**ic1, **ic2}.items())

    fx, fy, fw, fh = FRAME
    sparkles = "".join([
        sparkle(fx + fw + 2, fy - 4, 13, t["secondary"], 0),
        sparkle(fx - 6, fy + fh - 40, 9, t["primary"], 1.1),
        sparkle(fx + fw - 30, fy + fh + 4, 7, t["secondary"], 1.9),
        sparkle(RIGHT_X + RIGHT_W - 6, 88, 8, t["primary"], 0.6),
    ])
    ww = text_width(MONO, website, 12.5)

    mono_text = greeting + location + website + "".join(roles) + chars1 + chars2 + "$>↗" + portrait_chars
    css = "\n".join([
        font_face(BOLD, "RBold", first + last),
        font_face(SANS, "RSans", " ".join(bio)),
        font_face(MONO, "RMono", mono_text),
        f"""
.mono{{font-family:'RMono',monospace}}
.meta{{font:12.5px 'RMono',monospace;letter-spacing:1.4px;fill:{t['muted']}}}
.greet{{font:15px 'RMono',monospace;fill:{t['muted']}}}
.name{{font-family:'RBold',Inter,Arial,sans-serif;letter-spacing:-1.6px;fill:{t['text']}}}
.last{{fill:{t['primary']}}}
.prompt{{font:17px 'RMono',monospace;fill:{t['secondary']}}}
.role{{font:17px 'RMono',monospace;fill:{t['text']}}}
.caret{{fill:{t['primary']};animation:blink 1s steps(1) infinite}}
.bio{{font:{bio_size}px 'RSans',Inter,Arial,sans-serif;fill:{t['text']};opacity:.86}}
.ascii{{font-family:'RMono',monospace;fill:{t['ascii']};white-space:pre}}
.row{{opacity:0;animation:print .35s ease-out forwards}}
.pill{{fill:{t['pill']};stroke:{t['border']};stroke-width:1.3}}
.pilldot{{fill:{t['primary']}}}
.pilltext{{font:12.5px 'RMono',monospace;fill:{t['text']}}}
.squig{{fill:none;stroke:{t['secondary']};stroke-width:4;stroke-linecap:round;
  stroke-dasharray:{squig_len:.0f};stroke-dashoffset:{squig_len:.0f};animation:draw 1.1s .5s ease-out forwards}}
.fade-up{{opacity:0;animation:up .7s ease-out forwards}}
.pulse{{fill:#22c55e}}
.pulse-ring{{fill:none;stroke:#22c55e;stroke-width:2;transform-origin:center;transform-box:fill-box;
  animation:ring 2s ease-out infinite}}
.scan{{animation:scan 4.5s ease-in-out 2.2s infinite;opacity:0}}
@keyframes print{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:0}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
@keyframes twinkle{{0%,100%{{transform:scale(.55) rotate(0);opacity:.55}}50%{{transform:scale(1) rotate(45deg);opacity:1}}}}
@keyframes ring{{from{{transform:scale(1);opacity:.8}}to{{transform:scale(2.6);opacity:0}}}}
@keyframes scan{{0%{{transform:translateY(0);opacity:0}}10%{{opacity:.55}}90%{{opacity:.55}}100%{{transform:translateY({fh - 36}px);opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.row,.fade-up{{opacity:1}}.squig{{stroke-dashoffset:0}}}}
"""])

    bio_svg = "\n".join(
        f'<text class="bio fade-up" style="animation-delay:{0.9 + i * 0.08:.2f}s" x="{RIGHT_X}" '
        f'y="{y_bio + i * bio_lh:.1f}">{escape(l)}</text>' for i, l in enumerate(bio))

    title = escape(f"{first} {last}")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">
<title>{title}: {escape(roles[0])}</title>
<style>{css}</style>
<defs>
<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="{t['grid']}"/></pattern>
<linearGradient id="edge" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".07" stop-color="#fff"/><stop offset=".93" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="fade"><rect x="0" y="420" width="{W}" height="110" fill="url(#edge)"/></mask>
<linearGradient id="scanG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t['primary']}" stop-opacity="0"/><stop offset="1" stop-color="{t['primary']}" stop-opacity=".35"/></linearGradient>
<clipPath id="card"><rect width="{W}" height="{H}" rx="22"/></clipPath>
<clipPath id="frameClip"><rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="16"/></clipPath>
{role_defs}
{symbols}
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="{t['background']}"/>
<rect width="{W}" height="{H}" fill="url(#dots)"/>

<!-- top bar -->
<circle cx="48" cy="38" r="4.5" class="pulse"/><circle cx="48" cy="38" r="4.5" class="pulse-ring"/>
<text x="62" y="42" class="meta">{escape(location)}</text>
<text x="{W - 64 - ww:.1f}" y="42" class="meta" style="letter-spacing:0">{escape(website)}</text>
<text x="{W - 58:.1f}" y="42" class="meta" style="letter-spacing:0;fill:{t['primary']}">↗</text>

<!-- portrait -->
<rect x="{fx + 9}" y="{fy + 9}" width="{fw}" height="{fh}" rx="16" fill="{t['primary']}"/>
<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="16" fill="{t['frame']}" stroke="{t['border']}" stroke-width="2"/>
<g clip-path="url(#frameClip)">
{portrait}
<rect class="scan" x="{fx}" y="{fy}" width="{fw}" height="36" fill="url(#scanG)"/>
</g>
{sparkles}

<!-- text column -->
<text x="{RIGHT_X}" y="{y_greet}" class="greet fade-up" style="animation-delay:.1s">{escape(greeting)}</text>
<g class="fade-up" style="animation-delay:.25s">
<text x="{RIGHT_X - 2}" y="{y_name:.1f}" class="name" style="font-size:{size}px">{escape(first)} <tspan class="last">{escape(last)}</tspan></text>
</g>
<path class="squig" d="{squig}"/>
<text x="{RIGHT_X}" y="{y_role:.1f}" class="prompt">$</text>
{role_svg}
{bio_svg}

<!-- tech marquee -->
<g mask="url(#fade)">
{row1}
{row2}
</g>
</g>
</svg>
'''


def main() -> None:
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    global TILE_OPACITY
    TILE_OPACITY = float(cfg.get("ascii_tile_opacity", 0.38))
    lines, colors = load_ascii(cfg)
    portrait = ascii_svg(lines, colors)
    chars = "".join(lines) + " "
    for mode in ("light", "dark"):
        svg = build_svg(cfg, cfg[mode], portrait, chars)
        out = os.path.join(ROOT, "assets", f"banner-{mode}.svg")
        with open(out, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"✓ {os.path.relpath(out, ROOT)}  ({len(svg) // 1024} KB)")


if __name__ == "__main__":
    main()
