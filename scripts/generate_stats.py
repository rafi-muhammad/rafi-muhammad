#!/usr/bin/env python3
"""
GitHub contribution stats card: assets/stats-light.svg & assets/stats-dark.svg

Data (last 12 months) comes from:
  1. GitHub GraphQL API, when GH_TOKEN / GITHUB_TOKEN is set (GitHub Actions), or
  2. the public contribution calendar (github.com/users/<name>/contributions).
The raw daily counts are cached in assets/stats.json, so the card can always be
re-rendered, even offline:   python scripts/generate_stats.py --offline
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from xml.sax.saxutils import escape

from generate_banner import BOLD, MONO, ROOT, SANS, font_face, text_width

CACHE = os.path.join(ROOT, "assets", "stats.json")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# ------------------------------------------------------------------ data ---
def fetch_graphql(user: str, token: str) -> dict[str, int]:
    to = dt.datetime.now(dt.timezone.utc)
    frm = to - dt.timedelta(days=364)
    query = """query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
      contributionsCollection(from:$from,to:$to){contributionCalendar{
        weeks{contributionDays{date contributionCount}}}}}}"""
    body = json.dumps({"query": query, "variables": {
        "login": user, "from": frm.isoformat(), "to": to.isoformat()}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": f"bearer {token}", "Content-Type": "application/json",
        "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise RuntimeError(data["errors"])
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


def fetch_public(user: str) -> dict[str, int]:
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                 headers={"User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    dates = dict(re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*?id="([^"]+)"', html))
    dates = {v: k for k, v in dates.items()}  # id -> date
    if not dates:
        ids = re.findall(r'id="([^"]+)"[^>]*?data-date="(\d{4}-\d{2}-\d{2})"', html)
        dates = dict(ids)
    counts = {}
    for cid, text in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        if cid in dates:
            m = re.match(r"\s*(\d[\d,]*)\s+contribution", text)
            counts[dates[cid]] = int(m.group(1).replace(",", "")) if m else 0
    if not counts:
        raise RuntimeError("could not parse the public contribution calendar")
    return counts


def load_days(cfg: dict, offline: bool) -> tuple[dict[str, int] | None, str | None]:
    user = cfg.get("github_username") or os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not offline and user:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        for name, fn in (("graphql", lambda: fetch_graphql(user, token)) if token else (None, None),
                         ("public calendar", lambda: fetch_public(user))):
            if not fn:
                continue
            try:
                days = fn()
                stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
                with open(CACHE, "w", encoding="utf-8") as f:
                    json.dump({"user": user, "updated": stamp, "source": name, "days": days}, f)
                print(f"[OK] fetched {len(days)} days via {name}")
                return days, stamp
            except Exception as e:  # noqa: BLE001
                print(f"! {name} failed: {e}")
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            c = json.load(f)
        print("[INFO] using cached assets/stats.json")
        return c["days"], c.get("updated")
    return None, None


def compute(days: dict[str, int]) -> dict:
    items = sorted(days.items())
    today = dt.date.fromisoformat(items[-1][0])
    counts = [c for _, c in items]
    # current streak (today may still be empty)
    cur, i = 0, len(counts) - 1
    if counts[i] == 0:
        i -= 1
    while i >= 0 and counts[i] > 0:
        cur += 1; i -= 1
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    busiest_date, busiest = max(items, key=lambda kv: kv[1])
    # last 12 calendar months, ending with the current one
    months = []
    y, m = today.year, today.month
    for _ in range(12):
        months.append((y, m)); m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    per = {k: 0 for k in months}
    for d, c in items:
        k = (int(d[:4]), int(d[5:7]))
        if k in per:
            per[k] += c
    return {
        "total": sum(counts), "current": cur, "longest": longest,
        "active": sum(1 for c in counts if c > 0), "days": len(counts),
        "busiest": busiest, "busiest_date": busiest_date,
        "months": [(MONTHS[mm - 1], per[(yy, mm)]) for yy, mm in months],
    }


# ------------------------------------------------------------------- svg ---
W, H = 960, 410


def fmt(n: int) -> str:
    return f"{n:,}"


def build(s: dict | None, t: dict, updated: str | None) -> str:
    pending = s is None
    if pending:
        s = {"total": 0, "current": 0, "longest": 0, "active": 0, "days": 365, "busiest": 0,
             "busiest_date": "", "months": [(m, 0) for m in MONTHS]}
    total_txt = "syncing…" if pending else fmt(s["total"])
    label = "THE LAST 12 MONTHS ON GITHUB"
    upd = ""
    if updated:
        d = dt.date.fromisoformat(updated)
        upd = f"updated {d.day} {MONTHS[d.month - 1]} {d.year}"

    # --- headline
    big = 58
    num_w = text_width(BOLD, total_txt, big, -1.5)
    word = "contributions"
    while num_w + 16 + text_width(BOLD, word, big, -1.5) > 560 and big > 36:
        big -= 2
        num_w = text_width(BOLD, total_txt, big, -1.5)
    word_x = 48 + num_w + 16

    # --- bars
    bx, by, bh = 48, 352, 150            # left, baseline y, max bar height
    bw, gap = 36, 11
    vals = [v for _, v in s["months"]]
    mx = max(vals) or 1
    peak = vals.index(max(vals)) if max(vals) > 0 else -1
    bars, labels = [], []
    for i, (mname, v) in enumerate(s["months"]):
        x = bx + i * (bw + gap)
        h = max(6, v / mx * bh) if v else 6
        cls = "bar peak" if i == peak else ("bar empty" if v == 0 else "bar")
        if i == len(vals) - 1 and v and i != peak:
            cls += " now"
        bars.append(f'<rect class="{cls}" style="animation-delay:{0.15 + i * 0.06:.2f}s" x="{x}" '
                    f'y="{by - h:.1f}" width="{bw}" height="{h:.1f}" rx="7"/>')
        labels.append(f'<text class="mon" x="{x + bw / 2}" y="{by + 24}" text-anchor="middle">{mname}</text>')
        if i == peak:
            labels.append(f'<text class="peakval" x="{x + bw / 2}" y="{by - h - 10:.1f}" '
                          f'text-anchor="middle" style="animation-delay:{0.9:.2f}s">{fmt(v)}</text>')

    # --- tiles
    bd = s["busiest_date"]
    bd_txt = ""
    if bd:
        d = dt.date.fromisoformat(bd)
        bd_txt = f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    tiles = [
        (f"{s['current']}", " days", f"current streak · longest {s['longest']}", t["primary"]),
        (f"{s['active']}", f" / {s['days']}", "days with a contribution", t["secondary"]),
        (fmt(s["busiest"]), " in a day", f"busiest day · {bd_txt}" if bd_txt else "busiest day", "#22c55e"),
    ]
    if pending:
        tiles = [("—", " days", "current streak", t["primary"]),
                 ("—", " days", "with a contribution", t["secondary"]),
                 ("—", " in a day", "busiest day", "#22c55e")]
    tx, tw, th, ty0, tgap = 640, 272, 86, 46, 22
    tile_svg = []
    for i, (big_n, unit, cap, shadow) in enumerate(tiles):
        y = ty0 + i * (th + tgap)
        nw = text_width(BOLD, big_n, 32, -1)
        tile_svg.append(
            f'<g class="up" style="animation-delay:{0.35 + i * 0.15:.2f}s">'
            f'<rect x="{tx + 7}" y="{y + 7}" width="{tw}" height="{th}" rx="14" fill="{shadow}"/>'
            f'<rect x="{tx}" y="{y}" width="{tw}" height="{th}" rx="14" class="tile"/>'
            f'<text x="{tx + 20}" y="{y + 44}" class="tnum">{escape(big_n)}</text>'
            f'<text x="{tx + 20 + nw + 4:.1f}" y="{y + 44}" class="tunit">{escape(unit)}</text>'
            f'<text x="{tx + 20}" y="{y + 67}" class="tcap">{escape(cap)}</text></g>')

    mono_txt = label + upd + "".join(m for m, _ in s["months"]) + "".join(fmt(v) for v in vals) + \
        "".join(u for _, u, _, _ in tiles) + "0123456789,"
    css = "\n".join([
        font_face(BOLD, "SBold", total_txt + word + "".join(n for n, _, _, _ in tiles)),
        font_face(SANS, "SSans", "".join(c for _, _, c, _ in tiles)),
        font_face(MONO, "SMono", mono_txt),
        f"""
.lbl{{font:12.5px 'SMono',monospace;letter-spacing:1.6px;fill:{t['muted']}}}
.upd{{font:12px 'SMono',monospace;fill:{t['muted']}}}
.big{{font:{big}px 'SBold',Inter,Arial,sans-serif;letter-spacing:-1.5px;fill:{t['text']}}}
.word{{fill:{t['primary']}}}
.bar{{fill:{t['text']};transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .7s cubic-bezier(.2,.8,.2,1) forwards}}
.bar.peak{{fill:{t['primary']}}}
.bar.now{{opacity:.45}}
.bar.empty{{fill:{t['muted']};opacity:.3}}
.mon{{font:12px 'SMono',monospace;fill:{t['muted']}}}
.peakval{{font:13px 'SMono',monospace;fill:{t['primary']};opacity:0;animation:fade .5s ease-out forwards}}
.base{{stroke:{t['text']};stroke-opacity:.15;stroke-width:1.5}}
.tile{{fill:{t['pill']};stroke:{t['border']};stroke-width:2}}
.tnum{{font:32px 'SBold',Inter,Arial,sans-serif;letter-spacing:-1px;fill:{t['text']}}}
.tunit{{font:14px 'SMono',monospace;fill:{t['muted']}}}
.tcap{{font:13.5px 'SSans',Inter,Arial,sans-serif;fill:{t['muted']}}}
.up{{opacity:0;animation:up .6s ease-out forwards}}
.squig{{fill:none;stroke:{t['secondary']};stroke-width:4;stroke-linecap:round;stroke-dasharray:600;stroke-dashoffset:600;animation:draw 1.2s .4s ease-out forwards}}
@keyframes grow{{to{{transform:scaleY(1)}}}}
@keyframes fade{{to{{opacity:1}}}}
@keyframes up{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.bar{{transform:none}}.up,.peakval{{opacity:1}}.squig{{stroke-dashoffset:0}}}}"""])

    y_big = 128
    word_w = text_width(BOLD, word, big, -1.5)
    sq_y = y_big + 14
    squig = f"M{word_x + 2:.1f} {sq_y}" + "".join(
        f" Q{word_x + i * 14 - 7:.1f} {sq_y + (5 if i % 2 else -5)} {word_x + i * 14:.1f} {sq_y}"
        for i in range(1, int((word_w - 4) // 14) + 1))
    upd_w = text_width(MONO, upd, 12)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(total_txt)} GitHub contributions in the last 12 months">
<title>{escape(total_txt)} contributions in the last 12 months</title>
<style>{css}</style>
<defs>
<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="{t['grid']}"/></pattern>
<clipPath id="card"><rect width="{W}" height="{H}" rx="22"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="{t['background']}"/>
<rect width="{W}" height="{H}" fill="url(#dots)"/>
<text x="48" y="60" class="lbl">{label}</text>
<text x="{600 - upd_w:.1f}" y="60" class="upd">{escape(upd)}</text>
<text x="46" y="{y_big}" class="big">{escape(total_txt)} <tspan class="word" x="{word_x:.1f}">{word}</tspan></text>
<path class="squig" d="{squig}"/>
<line x1="{bx}" y1="{by + 0.75}" x2="{bx + 12 * (bw + gap) - gap}" y2="{by + 0.75}" class="base"/>
{''.join(bars)}
{''.join(labels)}
{''.join(tile_svg)}
</g>
</svg>
'''


def main() -> None:
    offline = "--offline" in sys.argv
    with open(os.path.join(ROOT, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    days, updated = load_days(cfg, offline)
    stats = compute(days) if days else None
    for mode in ("light", "dark"):
        with open(os.path.join(ROOT, "assets", f"stats-{mode}.svg"), "w", encoding="utf-8") as f:
            f.write(build(stats, cfg[mode], updated))
    if stats:
        print(f"[OK] stats card: {stats['total']} contributions, streak {stats['current']}")
    else:
        print("[INFO] stats card rendered in 'syncing' state (no data yet)")


if __name__ == "__main__":
    main()
