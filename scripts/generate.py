#!/usr/bin/env python3
"""Generate the SVG images used by the profile README.

Every image lives in assets/ inside this repo, so nothing depends on a
third-party image service that can go down or hit a rate limit.

Usage (from the repo root):
    python3 scripts/generate.py            # fetch fresh GitHub stats
    python3 scripts/generate.py --offline  # reuse assets/stats.json

The GitHub token is read from $GITHUB_TOKEN, or from `gh auth token`.
"""

import datetime as dt
import html
import json
import os
import re
import subprocess
import sys
import textwrap
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = Path(__file__).resolve().parent / "icons"
USER = "christelle-dehoumon"

FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# ── Palette ────────────────────────────────────────────────────────────────
PLUM, MAUVE, ROSE, DEEP = "#7D4D76", "#9F6496", "#C08FB5", "#4A2C46"

THEMES = {
    "light": {
        "bg": "#FFFFFF", "border": "#EADCE6", "text": "#2B1E29",
        "muted": "#6E5A69", "track": "#F4EAF1", "tile": "#FBF6FA",
        "accent": PLUM, "accent2": MAUVE,
        "series": [PLUM, MAUVE, ROSE, "#5E3A59", "#B57AAA", "#DDBFD6"],
        "heat": ["#F1E6EE", "#DDBFD6", "#C08FB5", "#9F6496", "#7D4D76"],
    },
    "dark": {
        "bg": "#161B22", "border": "#30363D", "text": "#F0E6EE",
        "muted": "#A897A4", "track": "#262030", "tile": "#1C1A24",
        "accent": "#D7A6CC", "accent2": "#B57AAA",
        "series": ["#D7A6CC", "#B57AAA", "#9F6496", "#E9CDE2", "#7D4D76", "#5E3A59"],
        "heat": ["#221D2A", "#4A2C46", "#7D4D76", "#B57AAA", "#E3B8D8"],
    },
}

# ── Content ────────────────────────────────────────────────────────────────
STACK = [
    ("Mobile & Frontend", [("flutter", "Flutter"), ("dart", "Dart"), ("react", "React"),
                           ("nextdotjs", "Next.js"), ("typescript", "TypeScript")]),
    ("Backend & Data", [("nodedotjs", "Node.js"), ("express", "Express"),
                        ("mongodb", "MongoDB"), ("firebase", "Firebase")]),
    ("Languages & Tools", [("php", "PHP"), ("c", "C"), ("git", "Git"), ("figma", "Figma")]),
]

SKILLS = [("HTML", 70), ("CSS", 55), ("Python", 40), ("JavaScript", 35), ("PHP", 25), ("C", 10)]

PROJECTS = [
    ("scanme", "ScanMe", "In progress",
     "QR-based contact sharing with mobile money, my own product.",
     ["Flutter", "Riverpod", "Firebase"]),
    ("fasohabitat", "Fasohabitat", "Live demo",
     "Full real estate platform: search, favorites, messaging and moderation.",
     ["Node.js", "Next.js", "Flutter"]),
    ("piano", "Piano", "Side project",
     "A small piano I built to unwind and play around with code.",
     ["JavaScript", "HTML", "CSS"]),
    ("quiz", "Quiz Game", "Python",
     "Quiz game with topic and difficulty selection.",
     ["Python"]),
]

# Languages that only come from framework boilerplate (Flutter platform
# folders, build files) and would distort the "code I write" picture.
IGNORED_LANGUAGES = {"C++", "CMake", "Swift", "Kotlin", "Objective-C", "Dockerfile", "Shell"}


# ── Helpers ────────────────────────────────────────────────────────────────
def esc(s):
    return html.escape(str(s), quote=True)


def icon_path(slug):
    svg = (ICONS / f"{slug}.svg").read_text()
    return re.search(r'<path d="([^"]+)"', svg).group(1)


def svg_doc(w, h, body, title, style=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">\n'
        f"<title>{esc(title)}</title>\n"
        f"<style>text{{font-family:{FONT}}}{style}"
        "@media (prefers-reduced-motion: reduce){*{animation:none!important}}</style>\n"
        f"{body}\n</svg>\n"
    )


def card(w, h, t):
    return (f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" '
            f'fill="{t["bg"]}" stroke="{t["border"]}"/>')


def heading(x, y, title, sub, t):
    out = f'<text x="{x}" y="{y}" font-size="18" font-weight="700" fill="{t["text"]}">{esc(title)}</text>'
    if sub:
        out += f'<text x="{x}" y="{y + 20}" font-size="12.5" fill="{t["muted"]}">{esc(sub)}</text>'
    return out


def write(name, content):
    (ASSETS / name).write_text(content)
    print(f"  assets/{name}")


# ── Static images ──────────────────────────────────────────────────────────
def header():
    w, h = 1000, 250
    style = (
        "@keyframes drift{0%,100%{transform:translate(0,0)}50%{transform:translate(-30px,18px)}}"
        "@keyframes drift2{0%,100%{transform:translate(0,0)}50%{transform:translate(26px,-14px)}}"
        "@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}"
        ".b1{animation:drift 14s ease-in-out infinite}.b2{animation:drift2 18s ease-in-out infinite}"
        ".r1{animation:rise .9s ease-out both}.r2{animation:rise .9s .25s ease-out both}"
        ".r3{animation:rise .9s .5s ease-out both}"
    )
    dots = "".join(
        f'<circle cx="{760 + c * 22}" cy="{46 + r * 22}" r="2" fill="#FFFFFF" opacity="{0.10 + 0.04 * ((r + c) % 3)}"/>'
        for r in range(8) for c in range(10)
    )
    body = f"""<defs>
  <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{DEEP}"/><stop offset=".55" stop-color="{PLUM}"/><stop offset="1" stop-color="{MAUVE}"/>
  </linearGradient>
  <clipPath id="c"><rect width="{w}" height="{h}" rx="18"/></clipPath>
</defs>
<g clip-path="url(#c)">
  <rect width="{w}" height="{h}" fill="url(#g)"/>
  <circle class="b1" cx="860" cy="40" r="150" fill="{ROSE}" opacity=".28"/>
  <circle class="b2" cx="700" cy="260" r="120" fill="#FFFFFF" opacity=".07"/>
  {dots}
</g>
<g class="r1"><text x="56" y="108" font-size="50" font-weight="800" fill="#FFFFFF" letter-spacing="-0.5">Christelle Dehoumon</text></g>
<g class="r2"><text x="58" y="146" font-size="20" fill="#F3DDED">Computer Science Student · Entrepreneur · Design-minded Builder</text></g>
<g class="r3">
  <rect x="56" y="172" width="236" height="34" rx="17" fill="#FFFFFF" fill-opacity=".14" stroke="#FFFFFF" stroke-opacity=".3"/>
  <circle cx="76" cy="189" r="4" fill="{ROSE}"/>
  <text x="90" y="194" font-size="14.5" fill="#FFFFFF">Ouagadougou, Burkina Faso</text>
  <rect x="304" y="172" width="210" height="34" rx="17" fill="#FFFFFF" fill-opacity=".14" stroke="#FFFFFF" stroke-opacity=".3"/>
  <circle cx="324" cy="189" r="4" fill="#9BE3B5"/>
  <text x="338" y="194" font-size="14.5" fill="#FFFFFF">Open to internships</text>
</g>"""
    write("header.svg", svg_doc(w, h, body, "Christelle Dehoumon, Computer Science Student, Entrepreneur, Design-minded Builder", style))


def social(slug, label, width):
    h = 40
    body = (f'<rect width="{width}" height="{h}" rx="10" fill="{PLUM}"/>'
            f'<g transform="translate(16 10) scale(0.8333)"><path d="{icon_path(slug)}" fill="#FFFFFF"/></g>'
            f'<text x="46" y="25.5" font-size="14" font-weight="600" fill="#FFFFFF">{esc(label)}</text>')
    write(f"btn-{slug}.svg", svg_doc(width, h, body, label))


def stack(theme):
    t = THEMES[theme]
    w, pad, label_w, tw, th, gap = 1000, 28, 196, 140, 92, 12
    h = pad * 2 + len(STACK) * th + (len(STACK) - 1) * 14
    style = ("@keyframes pop{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}"
             ".tile{animation:pop .6s ease-out both}")
    parts = [card(w, h, t)]
    y = pad
    n = 0
    for group, items in STACK:
        parts.append(f'<text x="{pad}" y="{y + th / 2 + 5}" font-size="14" font-weight="600" '
                     f'fill="{t["muted"]}">{esc(group)}</text>')
        for i, (slug, name) in enumerate(items):
            x = pad + label_w + i * (tw + gap)
            parts.append(
                f'<g class="tile" style="animation-delay:{n * 0.05:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="12" fill="{t["tile"]}" stroke="{t["border"]}"/>'
                f'<g transform="translate({x + tw / 2 - 16} {y + 16}) scale(1.3333)">'
                f'<path d="{icon_path(slug)}" fill="{t["accent"]}"/></g>'
                f'<text x="{x + tw / 2}" y="{y + 74}" font-size="13.5" font-weight="600" '
                f'text-anchor="middle" fill="{t["text"]}">{esc(name)}</text></g>')
            n += 1
        y += th + 14
    write(f"stack-{theme}.svg", svg_doc(w, h, "\n".join(parts), "Tech stack: " + ", ".join(
        n for _, items in STACK for _, n in items), style))


def skills(theme):
    t = THEMES[theme]
    w, h, pad = 490, 300, 28
    x0, bw, row = 124, 266, 33
    style = ("@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
             ".bar{transform-box:fill-box;transform-origin:left;animation:grow 1.1s cubic-bezier(.2,.7,.2,1) both}")
    parts = [card(w, h, t), heading(pad, pad + 14, "Language proficiency", "Self-assessed", t),
             f'<defs><linearGradient id="sb" x1="0" x2="1"><stop offset="0" stop-color="{t["accent2"]}"/>'
             f'<stop offset="1" stop-color="{t["accent"]}"/></linearGradient></defs>']
    for i, (name, pct) in enumerate(SKILLS):
        y = 96 + i * row
        parts.append(
            f'<text x="{pad}" y="{y + 5}" font-size="14" fill="{t["text"]}">{esc(name)}</text>'
            f'<rect x="{x0}" y="{y - 5}" width="{bw}" height="10" rx="5" fill="{t["track"]}"/>'
            f'<rect class="bar" style="animation-delay:{i * 0.08:.2f}s" x="{x0}" y="{y - 5}" '
            f'width="{bw * pct / 100:.1f}" height="10" rx="5" fill="url(#sb)"/>'
            f'<text x="{w - pad}" y="{y + 5}" font-size="13" font-family="{MONO}" '
            f'text-anchor="end" fill="{t["muted"]}">{pct}%</text>')
    write(f"skills-{theme}.svg", svg_doc(w, h, "\n".join(parts), "Language proficiency: " + ", ".join(
        f"{n} {p}%" for n, p in SKILLS), style))


def project_card(theme, key, name, status, desc, tags):
    t = THEMES[theme]
    w, h, pad = 490, 160, 24
    lines = textwrap.wrap(desc, 62)[:2]
    sw = 18 + len(status) * 7.2
    parts = [card(w, h, t),
             f'<rect x="{pad}" y="{pad}" width="4" height="26" rx="2" fill="{t["accent"]}"/>',
             f'<text x="{pad + 14}" y="{pad + 20}" font-size="19" font-weight="700" fill="{t["text"]}">{esc(name)}</text>',
             f'<rect x="{w - pad - sw}" y="{pad + 2}" width="{sw}" height="22" rx="11" fill="{t["track"]}"/>',
             f'<text x="{w - pad - sw / 2}" y="{pad + 17}" font-size="11.5" font-weight="600" '
             f'text-anchor="middle" fill="{t["accent"]}">{esc(status)}</text>']
    for i, line in enumerate(lines):
        parts.append(f'<text x="{pad}" y="{pad + 54 + i * 20}" font-size="14" fill="{t["muted"]}">{esc(line)}</text>')
    x = pad
    for tag in tags:
        tw = 16 + len(tag) * 7
        parts.append(f'<rect x="{x}" y="{h - pad - 24}" width="{tw}" height="24" rx="6" '
                     f'fill="{t["tile"]}" stroke="{t["border"]}"/>'
                     f'<text x="{x + tw / 2}" y="{h - pad - 8}" font-size="12" font-family="{MONO}" '
                     f'text-anchor="middle" fill="{t["text"]}">{esc(tag)}</text>')
        x += tw + 8
    write(f"project-{key}-{theme}.svg", svg_doc(w, h, "\n".join(parts), f"{name}: {desc}"))


# ── GitHub data ────────────────────────────────────────────────────────────
QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date } }
      }
    }
  }
}"""


def token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def fetch_stats():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token()}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        sys.exit(f"GitHub API error: {payload['errors']}")
    u = payload["data"]["user"]
    repos = u["repositories"]
    langs = {}
    for node in repos["nodes"]:
        for e in node["languages"]["edges"]:
            n = e["node"]["name"]
            if n not in IGNORED_LANGUAGES:
                langs[n] = langs.get(n, 0) + e["size"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    return {
        "generated": dt.date.today().isoformat(),
        "repos": repos["totalCount"],
        "stars": sum(n["stargazerCount"] for n in repos["nodes"]),
        "followers": u["followers"]["totalCount"],
        "prs": u["pullRequests"]["totalCount"],
        "commits": u["contributionsCollection"]["totalCommitContributions"],
        "contributions": cal["totalContributions"],
        "weeks": [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]],
        "languages": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


# ── Dynamic images ─────────────────────────────────────────────────────────
def languages(theme, s):
    t = THEMES[theme]
    w, h, pad = 490, 300, 28
    top = s["languages"][:6]
    total = sum(v for _, v in top) or 1
    parts = [card(w, h, t), heading(pad, pad + 14, "Most used languages", "Measured from my repositories", t),
             f'<clipPath id="lb"><rect x="{pad}" y="88" width="{w - 2 * pad}" height="12" rx="6"/></clipPath>',
             '<g clip-path="url(#lb)">']
    x = pad
    for i, (_, v) in enumerate(top):
        seg = (w - 2 * pad) * v / total
        parts.append(f'<rect x="{x:.1f}" y="88" width="{seg + 0.5:.1f}" height="12" fill="{t["series"][i]}"/>')
        x += seg
    parts.append("</g>")
    for i, (name, v) in enumerate(top):
        col, r = i % 2, i // 2
        cx, cy = pad + col * 218, 140 + r * 46
        parts.append(
            f'<circle cx="{cx + 6}" cy="{cy - 5}" r="6" fill="{t["series"][i]}"/>'
            f'<text x="{cx + 20}" y="{cy}" font-size="14" font-weight="600" fill="{t["text"]}">{esc(name)}</text>'
            f'<text x="{cx + 196}" y="{cy}" font-size="13" font-family="{MONO}" text-anchor="end" '
            f'fill="{t["muted"]}">{100 * v / total:.1f}%</text>')
    write(f"languages-{theme}.svg", svg_doc(w, h, "\n".join(parts), "Most used languages: " + ", ".join(
        f"{n} {100 * v / total:.0f}%" for n, v in top)))


def activity(theme, s):
    t = THEMES[theme]
    w, h, pad = 1000, 280, 28
    metrics = [("Repositories", s["repos"]), ("Commits this year", s["commits"]),
               ("Pull requests", s["prs"]), ("Stars earned", s["stars"]), ("Followers", s["followers"])]
    parts = [card(w, h, t),
             f'<text x="{w - pad}" y="{h - 16}" font-size="11.5" text-anchor="end" fill="{t["muted"]}">Updated {s["generated"]}</text>']
    mw = (w - 2 * pad - 4 * 12) / 5
    for i, (label, val) in enumerate(metrics):
        x = pad + i * (mw + 12)
        parts.append(
            f'<rect x="{x:.1f}" y="28" width="{mw:.1f}" height="70" rx="12" fill="{t["tile"]}" stroke="{t["border"]}"/>'
            f'<text x="{x + 16:.1f}" y="62" font-size="26" font-weight="800" fill="{t["accent"]}">{val}</text>'
            f'<text x="{x + 16:.1f}" y="84" font-size="12.5" fill="{t["muted"]}">{esc(label)}</text>')
    weeks = s["weeks"]
    peak = max((c for wk in weeks for c in wk), default=0) or 1
    cell, gap = 12, 3
    gx = (w - len(weeks) * (cell + gap) + gap) / 2
    gy = 146
    parts.append(f'<text x="{pad}" y="134" font-size="13" font-weight="600" fill="{t["text"]}">'
                 f'{s["contributions"]} contributions in the last year</text>')
    for wi, wk in enumerate(weeks):
        offset = 7 - len(wk) if wi == 0 else 0  # first week can start mid-week
        for di, c in enumerate(wk, start=offset):
            lvl = 0 if c == 0 else min(4, 1 + int(3 * c / peak))
            parts.append(f'<rect x="{gx + wi * (cell + gap):.1f}" y="{gy + di * (cell + gap)}" '
                         f'width="{cell}" height="{cell}" rx="3" fill="{t["heat"][lvl]}"/>')
    write(f"activity-{theme}.svg", svg_doc(w, h, "\n".join(parts), "GitHub activity: " + ", ".join(
        f"{v} {k.lower()}" for k, v in metrics)))


def main():
    ASSETS.mkdir(exist_ok=True)
    cache = ASSETS / "stats.json"
    if "--offline" in sys.argv:
        stats = json.loads(cache.read_text())
    else:
        stats = fetch_stats()
        cache.write_text(json.dumps(stats, indent=1) + "\n")
    print("Writing:")
    header()
    social("linkedin", "LinkedIn", 132)
    social("bluesky", "Bluesky", 124)
    for theme in THEMES:
        stack(theme)
        skills(theme)
        languages(theme, stats)
        activity(theme, stats)
        for p in PROJECTS:
            project_card(theme, *p)


if __name__ == "__main__":
    main()
