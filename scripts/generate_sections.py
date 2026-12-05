#!/usr/bin/env python3
"""
Generate the sections below the banner:
  assets/connect/<id>-light.svg / -dark.svg   terminal-style contact buttons
  assets/projects/<id>-light.svg / -dark.svg  project cards (mockup + text)

Everything comes from config.json ("connect" and "projects").
Run from the repo root:  python scripts/generate_sections.py
"""
from __future__ import annotations

import base64
import io
import json
import os
from xml.sax.saxutils import escape

from PIL import Image

from generate_banner import BOLD, MONO, ROOT, SANS, font_face, text_width, wrap

MONO_ADV = 0.6


# --------------------------------------------------------------- helpers ---
def typewriter(clip_id: str, text: str, x: float, y: float, size: float, total: float,
               start: float, hold: float, css_class: str, caret_class: str | None = None) -> tuple[str, str]:
    """Type `text` at `start`, keep it for `hold` s, erase, repeat every `total` s."""
    cw = size * MONO_ADV
    n = len(text)
    t_type, t_erase = 0.065, 0.025
    times, vals = [0.0], [0]
    if start > 0:
        times.append(start); vals.append(0)
    for k in range(1, n + 1):
        times.append(start + k * t_type); vals.append(k)
    end_hold = start + n * t_type + hold
    for k in range(n - 1, -1, -1):
        times.append(end_hold + (n - k) * t_erase); vals.append(k)
    kt = ";".join(f"{min(1.0, t / total):.5f}" for t in times)

    def anim(attr, scale, off):
        vs = ";".join(f"{off + v * scale:.2f}" for v in vals)
        return (f'<animate attributeName="{attr}" dur="{total}s" repeatCount="indefinite" '
                f'calcMode="discrete" keyTimes="{kt}" values="{vs}"/>')

    defs = (f'<clipPath id="{clip_id}"><rect x="{x}" y="{y - size}" width="0" height="{size * 1.5}">'
            f'{anim("width", cw, 0)}</rect></clipPath>')
    body = f'<text x="{x}" y="{y}" class="{css_class}" clip-path="url(#{clip_id})">{escape(text)}</text>'
    if caret_class:
        body += (f'<rect class="{caret_class}" x="{x}" y="{y - size * 0.82:.1f}" width="{size * 0.55:.1f}" '
                 f'height="{size * 1.02:.1f}">{anim("x", cw, x + 1.5)}</rect>')
    return defs, body


def image_data_uri(path: str, box: tuple[int, int]) -> str:
    """Crop to the panel's aspect ratio (centre), resize 2x for sharpness, embed as JPEG."""
    im = Image.open(os.path.join(ROOT, path)).convert("RGB")
    bw, bh = box
    target = bw / bh
    w, h = im.size
    if w / h > target:
        nw = int(h * target); im = im.crop(((w - nw) // 2, 0, (w + nw) // 2, h))
    else:
        nh = int(w / target); im = im.crop((0, (h - nh) // 2, w, (h + nh) // 2))
    im = im.resize((bw * 2, bh * 2), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# --------------------------------------------------------------- connect ---
CW, CH = 232, 124           # svg size (window + offset shadow)
WIN_W, WIN_H = 222, 114


def connect_svg(item: dict, t: dict, index: int) -> str:
    cmd, out, label = item["command"], item["output"], item["label"]
    accent = item.get("accent", t["primary"])
    term_bg = t.get("terminal", "#17171c")
    total, start = 11.0, 0.6 + index * 0.55
    hold = total - start - len(cmd) * 0.09 - 1.2
    size = 13
    tdefs, tbody = typewriter(f"c{index}", cmd, 34, 66, size, total, start, hold, "cmd", "caret")
    out_start = start + len(cmd) * 0.065 + 0.25
    out_end = start + len(cmd) * 0.065 + hold
    o_kt = f"0;{out_start / total:.4f};{out_end / total:.4f}"
    title = f"~/{label}"
    mono_text = cmd + out + title + "$→"
    out_size = 11.5
    while text_width(MONO, "→ " + out, out_size) > WIN_W - 36 and out_size > 8:
        out_size -= 0.5
    css = font_face(MONO, f"CMono{index}", mono_text) + f"""
.ttl{{font:11px 'CMono{index}',monospace;fill:#8b8f9c}}
.cmd{{font:{size}px 'CMono{index}',monospace;fill:#f4f1ea}}
.ps{{font:{size}px 'CMono{index}',monospace;fill:{t['secondary']}}}
.out{{font:{out_size}px 'CMono{index}',monospace;fill:#9aa0ad}}
.arrow{{fill:{accent}}}
.caret{{fill:{accent};animation:blink 1s steps(1) infinite}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{CW}" height="{CH}" viewBox="0 0 {CW} {CH}" role="img" aria-label="{escape(label)}">
<title>{escape(label)}</title>
<style>{css}</style>
<defs>{tdefs}<clipPath id="win{index}"><rect x="1" y="1" width="{WIN_W}" height="{WIN_H}" rx="12"/></clipPath></defs>
<rect x="9" y="9" width="{WIN_W}" height="{WIN_H}" rx="12" fill="{accent}"/>
<rect x="1" y="1" width="{WIN_W}" height="{WIN_H}" rx="12" fill="{term_bg}" stroke="{t['border']}" stroke-width="2"/>
<g clip-path="url(#win{index})">
<rect x="1" y="1" width="{WIN_W}" height="27" fill="#ffffff" fill-opacity=".06"/>
<line x1="1" y1="28" x2="{WIN_W + 1}" y2="28" stroke="#ffffff" stroke-opacity=".08"/>
</g>
<circle cx="17" cy="15" r="4.2" fill="#ff5f57"/><circle cx="31" cy="15" r="4.2" fill="#febc2e"/><circle cx="45" cy="15" r="4.2" fill="#28c840"/>
<text x="{(WIN_W + 1) / 2 + 22:.1f}" y="19" text-anchor="middle" class="ttl">{escape(title)}</text>
<text x="18" y="66" class="ps">$</text>
{tbody}
<g opacity="0"><animate attributeName="opacity" dur="{total}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{o_kt}" values="0;1;0"/>
<text x="18" y="92" class="out"><tspan class="arrow">→</tspan> {escape(out)}</text></g>
</svg>
'''


# -------------------------------------------------------------- projects ---
PW = 960
PANEL = (32, 32, 452, 300)          # image panel x, y, w, h
TX, TW = 524, 404                   # text column


def project_svg(p: dict, t: dict, index: int, count: int) -> str:
    px, py, pw, ph = PANEL
    title, sub, kind = p["title"], p.get("subtitle", ""), p.get("kind", "")
    desc = wrap(p["description"], SANS, 15.5, TW)
    tags = p.get("tags", [])
    cta = p.get("cta", "open")

    # tags, wrapped onto rows
    tag_rows, row, rw = [], [], 0.0
    for tg in tags:
        w = text_width(MONO, tg, 12.5) + 22
        if row and rw + w > TW:
            tag_rows.append(row); row, rw = [], 0.0
        row.append((tg, w)); rw += w + 8
    if row:
        tag_rows.append(row)

    y_meta = 62
    y_title = y_meta + 50
    y_sub = y_title + 28
    y_desc = y_sub + 34
    lh = 23.5
    y_tags = y_desc + (len(desc) - 1) * lh + 22
    y_cta = y_tags + len(tag_rows) * 36 + 30
    H = int(max(py + ph + 40, y_cta + 32))

    # images (slideshow if more than one)
    imgs = p.get("images", [])
    n = len(imgs)
    cycle = 5.0 * max(n, 1)
    img_svg = []
    for k, path in enumerate(imgs):
        uri = image_data_uri(path, (pw, ph))
        anim = ""
        if n > 1 and k > 0:  # image 0 stays underneath, the others fade in over it
            a, b = k / n, (k + 1) / n
            f = 0.6 / cycle
            kt = f"0;{a - f:.4f};{a:.4f};{b - f:.4f};{b:.4f}" + (";1" if b < 1 else "")
            vs = "0;0;1;1;0" + (";0" if b < 1 else "")
            anim = f'<animate attributeName="opacity" dur="{cycle}s" repeatCount="indefinite" keyTimes="{kt}" values="{vs}"/>'
        img_svg.append(
            f'<g opacity="{1 if k == 0 else 0}">{anim}'
            f'<image class="kb" href="{uri}" x="{px}" y="{py}" width="{pw}" height="{ph}" '
            f'preserveAspectRatio="xMidYMid slice"/></g>')

    kind_w = text_width(MONO, kind, 11, 1.5) + (34 if kind == "LIVE" else 22)
    kx = TX + TW - kind_w
    live_dot = ""
    if kind == "LIVE":
        live_dot = (f'<circle cx="{kx + 13}" cy="{y_meta - 4}" r="3.6" fill="#22c55e"/>'
                    f'<circle cx="{kx + 13}" cy="{y_meta - 4}" r="3.6" class="ring"/>')
    kind_tx = kx + (24 if kind == "LIVE" else 11)

    tag_svg, delay = [], 0.5
    for r_i, r in enumerate(tag_rows):
        x = TX
        for tg, w in r:
            y = y_tags + r_i * 36
            tag_svg.append(
                f'<g class="pop" style="animation-delay:{delay:.2f}s">'
                f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="27" rx="13.5" class="tag"/>'
                f'<text x="{x + 11:.1f}" y="{y + 17.8:.1f}" class="tagt">{escape(tg)}</text></g>')
            x += w + 8
            delay += 0.08

    cdefs, cbody = typewriter(f"p{index}", cta, TX + 20, y_cta, 15, 9.0, 1.0, 5.5, "cta", "caret")
    arrow_x = TX + 20 + text_width(MONO, cta, 15) + 14

    num = f"{index + 1:02d}"
    mono_text = num + f" / {count:02d}" + sub + kind + "".join(tags) + cta + "$↗"
    css = "\n".join([
        font_face(BOLD, f"PBold{index}", title),
        font_face(SANS, f"PSans{index}", " ".join(desc)),
        font_face(MONO, f"PMono{index}", mono_text),
        f"""
.num{{font:13px 'PMono{index}',monospace;fill:{t['primary']};letter-spacing:1px}}
.of{{font:13px 'PMono{index}',monospace;fill:{t['muted']};letter-spacing:1px}}
.kind{{font:11px 'PMono{index}',monospace;fill:{t['text']};letter-spacing:1.5px}}
.kindbox{{fill:{t['pill']};stroke:{t['border']};stroke-width:1.3}}
.title{{font:40px 'PBold{index}',Inter,Arial,sans-serif;fill:{t['text']};letter-spacing:-1.2px}}
.sub{{font:14px 'PMono{index}',monospace;fill:{t['primary']}}}
.desc{{font:15.5px 'PSans{index}',Inter,Arial,sans-serif;fill:{t['text']};opacity:.86}}
.tag{{fill:{t['pill']};stroke:{t['border']};stroke-width:1.2}}
.tagt{{font:12.5px 'PMono{index}',monospace;fill:{t['text']}}}
.ps{{font:15px 'PMono{index}',monospace;fill:{t['secondary']}}}
.cta{{font:15px 'PMono{index}',monospace;fill:{t['primary']}}}
.caret{{fill:{t['primary']};animation:blink 1s steps(1) infinite}}
.ring{{fill:none;stroke:#22c55e;stroke-width:2;transform-box:fill-box;transform-origin:center;animation:ring 2s ease-out infinite}}
.pop{{opacity:0;animation:pop .45s ease-out forwards}}
.kb{{transform-box:fill-box;transform-origin:center;animation:kb 14s ease-in-out infinite alternate}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:0}}}}
@keyframes ring{{from{{transform:scale(1);opacity:.8}}to{{transform:scale(2.6);opacity:0}}}}
@keyframes pop{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
@keyframes kb{{from{{transform:scale(1)}}to{{transform:scale(1.07)}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.pop{{opacity:1}}}}"""])

    desc_svg = "\n".join(f'<text x="{TX}" y="{y_desc + i * lh:.1f}" class="desc">{escape(l)}</text>'
                         for i, l in enumerate(desc))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{PW}" height="{H}" viewBox="0 0 {PW} {H}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}: {escape(sub)}</title>
<style>{css}</style>
<defs>
<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="{t['grid']}"/></pattern>
<clipPath id="card"><rect width="{PW}" height="{H}" rx="22"/></clipPath>
<clipPath id="panel"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="14"/></clipPath>
{cdefs}
</defs>
<g clip-path="url(#card)">
<rect width="{PW}" height="{H}" fill="{t['background']}"/>
<rect width="{PW}" height="{H}" fill="url(#dots)"/>
<rect x="{px + 9}" y="{py + 9}" width="{pw}" height="{ph}" rx="14" fill="{t['primary']}"/>
<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="14" fill="#111"/>
<g clip-path="url(#panel)">{''.join(img_svg)}</g>
<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="14" fill="none" stroke="{t['border']}" stroke-width="2"/>

<text x="{TX}" y="{y_meta}" class="num">{num}<tspan class="of"> / {count:02d}</tspan></text>
<rect x="{kx:.1f}" y="{y_meta - 16}" width="{kind_w:.1f}" height="24" rx="12" class="kindbox"/>
{live_dot}
<text x="{kind_tx:.1f}" y="{y_meta}" class="kind">{escape(kind)}</text>
<text x="{TX - 2}" y="{y_title}" class="title">{escape(title)}</text>
<text x="{TX}" y="{y_sub}" class="sub">{escape(sub)}</text>
{desc_svg}
{''.join(tag_svg)}
<text x="{TX}" y="{y_cta}" class="ps">$</text>
{cbody}
<text x="{arrow_x:.1f}" y="{y_cta}" class="cta">↗</text>
</g>
</svg>
'''


def main() -> None:
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    os.makedirs(os.path.join(ROOT, "assets", "connect"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "assets", "projects"), exist_ok=True)
    for mode in ("light", "dark"):
        t = cfg[mode]
        for i, item in enumerate(cfg.get("connect", [])):
            path = os.path.join(ROOT, "assets", "connect", f"{item['id']}-{mode}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(connect_svg(item, t, i))
        projects = cfg.get("projects", [])
        for i, p in enumerate(projects):
            path = os.path.join(ROOT, "assets", "projects", f"{p['id']}-{mode}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(project_svg(p, t, i, len(projects)))
    print(f"[OK] {len(cfg.get('connect', []))} connect buttons, {len(cfg.get('projects', []))} project cards (light + dark)")


if __name__ == "__main__":
    main()
