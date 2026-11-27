#!/usr/bin/env python3
"""Generate the animated SVG images used by the profile README.

Every image lives in assets/ inside this repo, so nothing depends on a
third-party image service that can go down or hit a rate limit.

Usage (from the repo root):
    python3 scripts/generate.py            # fetch fresh GitHub stats
    python3 scripts/generate.py --offline  # reuse assets/stats.json

The GitHub token is read from $GITHUB_TOKEN, or from `gh auth token`.
To change the photo, replace assets/photo.jpg (square works best).
"""

import base64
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
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"

# ── Palette: violet & black ────────────────────────────────────────────────
BG = "#0B0811"        # page-like black
CARD = "#110C18"      # card background
TILE = "#181122"      # inner tiles
BORDER = "#2B2038"
TEXT = "#F4ECFA"
MUTED = "#A795B8"
VIOLET = "#A855F7"
LILAC = "#C084FC"
PINK = "#E879F9"
DEEP = "#6D28D9"
TRACK = "#221830"
SERIES = [LILAC, VIOLET, PINK, DEEP, "#F0ABFC", "#7E5BA8"]

# ── Content ────────────────────────────────────────────────────────────────
NAME = "Christelle Dehoumon"
TYPING = [
    "Computer Science student @ BIT",
    "Flutter & front-end developer",
    "Entrepreneur behind N&C's Miam",
    "VP of the BIT Entrepreneurship Club",
    "Design-minded builder",
]

# Each code line is a list of (text, color). Typed one after the other.
K, V, P, S, PU = VIOLET, TEXT, "#C4B5FD", "#F9A8D4", MUTED
CODE = [
    [("const ", K), ("christelle", V), (" = {", PU)],
    [("  role", P), (": [", PU), ('"Front-End Dev"', S), (", ", PU), ('"Mobile Dev"', S), (", ", PU), ('"Entrepreneur"', S), ("],", PU)],
    [("  school", P), (": ", PU), ('"Burkina Institute of Technology"', S), (",", PU)],
    [("  building", P), (": [", PU), ('"ScanMe"', S), (", ", PU), ('"Fasohabitat"', S), ("],", PU)],
    [("  alsoRunning", P), (": ", PU), ('"N&C\'s Miam, online crêpes"', S), (",", PU)],
    [("  strengths", P), (": [", PU), ('"clean UI"', S), (", ", PU), ('"public speaking"', S), (", ", PU), ('"AI prompting"', S), ("],", PU)],
    [("  openTo", P), (": [", PU), ('"internships"', S), (", ", PU), ('"collaboration"', S), ("],", PU)],
    [("};", PU)],
]

# Taken from the code in my repositories (ScanMe, Fasohabitat, habit-tracker-api,
# viela...). Remove anything you don't want to show.
STACK = [
    ("Mobile & Frontend", [("flutter", "Flutter"), ("dart", "Dart"), ("react", "React"),
                           ("nextdotjs", "Next.js"), ("tailwindcss", "Tailwind CSS"), ("figma", "Figma")]),
    ("Backend & Data", [("nodedotjs", "Node.js"), ("express", "Express"), ("fastapi", "FastAPI"),
                        ("mongodb", "MongoDB"), ("postgresql", "PostgreSQL"), ("firebase", "Firebase")]),
    ("Languages", [("typescript", "TypeScript"), ("javascript", "JavaScript"), ("python", "Python"),
                   ("php", "PHP"), ("c", "C"), ("html5", "HTML"), ("css3", "CSS")]),
    ("DevOps & Tools", [("docker", "Docker"), ("githubactions", "GitHub Actions"), ("git", "Git"),
                        ("linux", "Linux"), ("prometheus", "Prometheus"), ("grafana", "Grafana")]),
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


REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


def svg_doc(w, h, body, title, style=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">\n'
        f"<title>{esc(title)}</title>\n"
        f"<style>text{{font-family:{FONT}}} .mono{{font-family:{MONO}}}{style}{REDUCED}</style>\n"
        f"{body}\n</svg>\n"
    )


def card(w, h, glow=True):
    out = (f'<defs><radialGradient id="glow" cx=".85" cy="0" r=".9">'
           f'<stop offset="0" stop-color="{VIOLET}" stop-opacity=".16"/>'
           f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient></defs>'
           f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" fill="{CARD}" stroke="{BORDER}"/>')
    if glow:
        out += f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" fill="url(#glow)"/>'
    return out


def title(x, y, text, sub=None):
    out = f'<text x="{x}" y="{y}" font-size="18" font-weight="700" fill="{TEXT}">{esc(text)}</text>'
    if sub:
        out += f'<text x="{x}" y="{y + 20}" font-size="12.5" fill="{MUTED}">{esc(sub)}</text>'
    return out


def fade_in(delay, extra=""):
    return f'class="in" style="animation-delay:{delay:.2f}s{extra}"'


FADE_CSS = ("@keyframes in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}"
            ".in{animation:in .7s ease-out both}")


def write(name, content):
    (ASSETS / name).write_text(content)
    print(f"  assets/{name}  ({len(content) // 1024} KB)")


def typed_text(x, y, segments, size, start, char_time, uid, cursor=None):
    """Text that appears one character at a time, then stays.

    Uses SMIL (works inside <img> on GitHub). textLength pins the text width
    so the reveal matches the characters whatever monospace font is used.
    """
    cw = size * 0.6
    n = sum(len(t) for t, _ in segments)
    width = n * cw
    dur = max(n * char_time, 0.01)
    values = ";".join(f"{k * cw:.1f}" for k in range(n + 1))
    times = ";".join(f"{k / n:.4f}" for k in range(n)) + ";1" if n else "0;1"
    spans = "".join(f'<tspan fill="{c}">{esc(t)}</tspan>' for t, c in segments)
    out = (f'<clipPath id="{uid}"><rect x="{x}" y="{y - size}" width="0" height="{size * 1.5}">'
           f'<animate attributeName="width" values="{values}" keyTimes="{times}" calcMode="discrete" '
           f'begin="{start:.2f}s" dur="{dur:.2f}s" fill="freeze"/></rect></clipPath>'
           f'<text class="mono" x="{x}" y="{y}" font-size="{size}" textLength="{width:.1f}" '
           f'lengthAdjust="spacing" clip-path="url(#{uid})" xml:space="preserve">{spans}</text>')
    if cursor is not None:
        xs = ";".join(f"{x + k * cw:.1f}" for k in range(n + 1))
        out += (f'<set xlink:href="#{cursor}" attributeName="y" to="{y - size * 0.85:.1f}" begin="{start:.2f}s" fill="freeze"/>'
                f'<animate xlink:href="#{cursor}" attributeName="x" values="{xs}" keyTimes="{times}" '
                f'calcMode="discrete" begin="{start:.2f}s" dur="{dur:.2f}s" fill="freeze"/>')
    return out, start + dur


# ── Hero: photo + name + looping typewriter ────────────────────────────────
def hero():
    w, h = 1000, 300
    photo = base64.b64encode((ASSETS / "photo.jpg").read_bytes()).decode()
    cx, cy, r = 160, 150, 92

    # Typewriter loop: type, hold, delete, next line.
    size, cw = 22, 22 * 0.6
    tx, ty = 330, 186
    t_type, hold, t_del, gap = 0.075, 1.8, 0.035, 0.35
    slots, t = [], 0.0
    for line in TYPING:
        n = len(line)
        slots.append((t, n))
        t += n * t_type + hold + n * t_del + gap
    total = t
    lines_svg, cursor_frames = [], []
    for i, (line, (start, n)) in enumerate(zip(TYPING, slots)):
        frames = [(0.0, 0)]
        for k in range(1, n + 1):
            frames.append((start + k * t_type, k))
        hold_end = start + n * t_type + hold
        for k in range(1, n + 1):
            frames.append((hold_end + k * t_del, n - k))
        cursor_frames.extend(frames[1:])
        frames = sorted(set(frames))
        values = ";".join(f"{k * cw:.1f}" for _, k in frames)
        times = ";".join(f"{ft / total:.5f}" for ft, _ in frames)
        lines_svg.append(
            f'<clipPath id="ty{i}"><rect x="{tx}" y="{ty - 26}" width="0" height="36">'
            f'<animate attributeName="width" values="{values}" keyTimes="{times}" calcMode="discrete" '
            f'dur="{total:.2f}s" repeatCount="indefinite"/></rect></clipPath>'
            f'<text class="mono" x="{tx}" y="{ty}" font-size="{size}" fill="{LILAC}" '
            f'textLength="{n * cw:.1f}" lengthAdjust="spacing" clip-path="url(#ty{i})">{esc(line)}</text>')
    cursor_frames = sorted([(0.0, 0)] + cursor_frames)
    cvals = ";".join(f"{tx + k * cw + 2:.1f}" for _, k in cursor_frames)
    ctimes = ";".join(f"{ft / total:.5f}" for ft, _ in cursor_frames)

    stars = "".join(
        f'<circle cx="{x}" cy="{y}" r="{rr}" fill="#FFFFFF" class="tw" style="animation-delay:{d}s"/>'
        for x, y, rr, d in [(620, 40, 1.4, 0), (720, 70, 1, 1.2), (860, 34, 1.6, .6), (940, 96, 1.1, 2),
                            (560, 250, 1, 1.6), (900, 240, 1.3, .3), (780, 270, 1, 2.4), (980, 180, 1.2, 1)]
    )
    style = (FADE_CSS +
             "@keyframes spin{to{transform:rotate(360deg)}}"
             ".ring{transform-origin:160px 150px;animation:spin 8s linear infinite}"
             "@keyframes tw{0%,100%{opacity:.15}50%{opacity:.9}}.tw{animation:tw 3s ease-in-out infinite}"
             "@keyframes blink{50%{opacity:0}}.cur{animation:blink 1s steps(1) infinite}"
             "@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}"
             ".fl{animation:float 5s ease-in-out infinite}")
    body = f"""<defs>
  <linearGradient id="bgg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#140A22"/><stop offset=".6" stop-color="{BG}"/><stop offset="1" stop-color="#1A0B2B"/>
  </linearGradient>
  <radialGradient id="halo" cx=".5" cy=".5" r=".5">
    <stop offset=".6" stop-color="{VIOLET}" stop-opacity=".45"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="blob" cx=".5" cy=".5" r=".5">
    <stop offset="0" stop-color="{DEEP}" stop-opacity=".55"/><stop offset="1" stop-color="{DEEP}" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="ringg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{PINK}"/><stop offset=".5" stop-color="{VIOLET}"/><stop offset="1" stop-color="{DEEP}" stop-opacity=".2"/>
  </linearGradient>
  <linearGradient id="nameg" x1="0" x2="1">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="{LILAC}"/>
  </linearGradient>
  <clipPath id="clip"><rect width="{w}" height="{h}" rx="20"/></clipPath>
  <clipPath id="avatar"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{w}" height="{h}" fill="url(#bgg)"/>
  <circle cx="880" cy="40" r="220" fill="url(#blob)" class="fl"/>
  <circle cx="420" cy="320" r="160" fill="url(#blob)" opacity=".6"/>
  {stars}
</g>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20" fill="none" stroke="{BORDER}"/>
<circle cx="{cx}" cy="{cy}" r="{r + 26}" fill="url(#halo)"/>
<circle class="ring" cx="{cx}" cy="{cy}" r="{r + 8}" fill="none" stroke="url(#ringg)" stroke-width="5" stroke-linecap="round" stroke-dasharray="380 260"/>
<image href="data:image/jpeg;base64,{photo}" x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" preserveAspectRatio="xMidYMid slice" clip-path="url(#avatar)"/>
<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{CARD}" stroke-width="3"/>
<g {fade_in(0.1)}><text x="328" y="104" font-size="20" fill="{MUTED}">Hi there, I'm</text></g>
<g {fade_in(0.3)}><text x="326" y="150" font-size="46" font-weight="800" fill="url(#nameg)" letter-spacing="-0.5">{esc(NAME)}</text></g>
<text x="{tx - 22}" y="{ty}" class="mono" font-size="{size}" fill="{PINK}">&gt;</text>
{''.join(lines_svg)}
<rect class="cur" x="{tx}" y="{ty - 20}" width="3" height="25" rx="1" fill="{PINK}">
  <animate attributeName="x" values="{cvals}" keyTimes="{ctimes}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite"/>
</rect>
<g {fade_in(0.6)}>
  <rect x="328" y="222" width="230" height="34" rx="17" fill="{TILE}" stroke="{BORDER}"/>
  <circle cx="348" cy="239" r="4" fill="{LILAC}"/>
  <text x="362" y="244" font-size="14.5" fill="{TEXT}">Ouagadougou, Burkina Faso</text>
  <rect x="570" y="222" width="196" height="34" rx="17" fill="{TILE}" stroke="{BORDER}"/>
  <circle cx="590" cy="239" r="4" fill="{PINK}"><animate attributeName="opacity" values="1;.3;1" dur="2s" repeatCount="indefinite"/></circle>
  <text x="604" y="244" font-size="14.5" fill="{TEXT}">Open to internships</text>
</g>"""
    write("hero.svg", svg_doc(w, h, body, f"{NAME}: " + ", ".join(TYPING), style))


# ── About: original animated desk scene + code typing itself ───────────────
def about():
    w, h = 1000, 380
    skin, skin_d, hair, shirt, shirt_d, pants = "#8B5A3C", "#74472D", "#E2672B", "#9D5CE6", "#6D28D9", "#2A1D40"
    wood = "#3A2950"

    style = (
        "@keyframes sway{0%,100%{transform:rotate(-4deg)}50%{transform:rotate(4deg)}}"
        ".plant{transform-origin:70px 0;animation:sway 6s ease-in-out infinite}"
        "@keyframes type1{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}"
        ".hand1{animation:type1 .32s ease-in-out infinite}.hand2{animation:type1 .32s .16s ease-in-out infinite}"
        "@keyframes lamp{0%,100%{opacity:.55}50%{opacity:.85}}.beam{animation:lamp 4s ease-in-out infinite}"
        "@keyframes screen{0%,100%{opacity:.18}40%{opacity:.32}70%{opacity:.22}}.glowl{animation:screen 3s ease-in-out infinite}"
        "@keyframes steam{0%{opacity:0;transform:translateY(6px)}40%{opacity:.7}100%{opacity:0;transform:translateY(-14px)}}"
        ".st{animation:steam 2.6s ease-out infinite}"
        "@keyframes tw{0%,100%{opacity:.2}50%{opacity:1}}.tw{animation:tw 2.8s ease-in-out infinite}"
        "@keyframes nod{0%,100%{transform:rotate(0)}50%{transform:rotate(3deg)}}"
        ".head{transform-origin:156px 182px;animation:nod 4s ease-in-out infinite}"
        "@keyframes blink{50%{opacity:0}}.cur{animation:blink 1s steps(1) infinite}"
        "@keyframes keys{0%,100%{fill:" + DEEP + "}50%{fill:" + PINK + "}}.key{animation:keys .64s steps(1) infinite}"
    )

    scene = f"""
<g clip-path="url(#sc)">
  <!-- window with moon -->
  <circle cx="330" cy="88" r="50" fill="#160E24" stroke="{BORDER}" stroke-width="6"/>
  <circle cx="342" cy="78" r="19" fill="#F5D0FE"/><circle cx="352" cy="71" r="17" fill="#160E24"/>
  <circle class="tw" cx="306" cy="70" r="1.6" fill="#fff"/><circle class="tw" style="animation-delay:1s" cx="318" cy="112" r="1.2" fill="#fff"/>
  <circle class="tw" style="animation-delay:1.8s" cx="356" cy="114" r="1.4" fill="#fff"/>
  <!-- hanging plant -->
  <g class="plant">
    <line x1="70" y1="0" x2="70" y2="58" stroke="{MUTED}" stroke-width="2"/>
    <path d="M52 58 h36 l-5 20 h-26 z" fill="{DEEP}"/>
    <path d="M60 64 q-22 6 -26 34" stroke="{LILAC}" stroke-width="5" fill="none" stroke-linecap="round"/>
    <path d="M80 64 q24 8 24 38" stroke="{VIOLET}" stroke-width="5" fill="none" stroke-linecap="round"/>
    <path d="M70 62 q-4 22 -2 44" stroke="#7E5BA8" stroke-width="5" fill="none" stroke-linecap="round"/>
  </g>
  <!-- floor -->
  <line x1="20" y1="342" x2="420" y2="342" stroke="{BORDER}" stroke-width="3" stroke-linecap="round"/>
  <!-- lamp light -->
  <polygon class="beam" points="338,132 352,134 312,232 226,232" fill="url(#beam)"/>
  <!-- desk -->
  <g stroke="{wood}" stroke-width="6" stroke-linecap="round">
    <line x1="215" y1="240" x2="200" y2="340"/><line x1="215" y1="240" x2="232" y2="340"/>
    <line x1="392" y1="240" x2="376" y2="340"/><line x1="392" y1="240" x2="408" y2="340"/>
  </g>
  <rect x="188" y="230" width="232" height="10" rx="4" fill="{wood}"/>
  <!-- lamp -->
  <ellipse cx="404" cy="229" rx="12" ry="3" fill="{LILAC}"/>
  <path d="M404 228 L392 168 L352 132" stroke="{LILAC}" stroke-width="3.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M332 122 l26 -6 l6 20 z" fill="{VIOLET}"/>
  <!-- monitor (seen from behind, glowing toward her) -->
  <polygon class="glowl" points="300,160 300,220 196,236 196,136" fill="url(#scr)"/>
  <rect x="300" y="156" width="70" height="66" rx="7" fill="#1F1630" stroke="{BORDER}" stroke-width="2"/>
  <circle cx="335" cy="189" r="7" fill="{VIOLET}" opacity=".7"/>
  <rect x="330" y="222" width="10" height="8" fill="{BORDER}"/>
  <!-- mug -->
  <rect x="378" y="214" width="14" height="16" rx="3" fill="{PINK}"/>
  <path d="M392 218 q6 0 6 5 q0 5 -6 5" stroke="{PINK}" stroke-width="2.5" fill="none"/>
  <path class="st" d="M383 210 q-4 -6 0 -12" stroke="{MUTED}" stroke-width="2" fill="none" stroke-linecap="round"/>
  <path class="st" style="animation-delay:1.3s" d="M389 210 q4 -6 0 -12" stroke="{MUTED}" stroke-width="2" fill="none" stroke-linecap="round"/>
  <!-- keyboard -->
  <rect x="232" y="225" width="56" height="5" rx="2" class="key"/>
  <!-- chair -->
  <rect x="100" y="182" width="11" height="90" rx="5" fill="#2B2040"/>
  <rect x="104" y="262" width="86" height="9" rx="4" fill="#2B2040"/>
  <rect x="142" y="271" width="8" height="46" fill="#2B2040"/>
  <path d="M112 322 h70" stroke="#2B2040" stroke-width="6" stroke-linecap="round"/>
  <circle cx="114" cy="330" r="5" fill="#2B2040"/><circle cx="180" cy="330" r="5" fill="#2B2040"/>
  <!-- her: legs -->
  <path d="M136 256 L228 258" stroke="{pants}" stroke-width="24" stroke-linecap="round"/>
  <path d="M228 258 L236 330" stroke="{pants}" stroke-width="19" stroke-linecap="round"/>
  <ellipse cx="248" cy="335" rx="17" ry="7" fill="{LILAC}"/>
  <!-- far arm (behind body) -->
  <g class="hand2">
    <path d="M168 200 L200 226 L250 223" stroke="{shirt_d}" stroke-width="11" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="252" cy="223" r="5.5" fill="{skin_d}"/>
  </g>
  <!-- braids behind -->
  <g stroke="{hair}" stroke-width="7" stroke-linecap="round" fill="none">
    <path d="M140 160 q-10 26 -4 54 q2 10 -2 20"/>
    <path d="M147 164 q-6 24 0 50 q2 8 0 16"/>
    <path d="M134 152 q-14 26 -12 52"/>
  </g>
  <!-- torso -->
  <path d="M122 262 Q114 204 142 190 L170 190 Q186 200 180 262 Z" fill="{shirt}"/>
  <path d="M150 190 l8 12 l8 -12" fill="none" stroke="{shirt_d}" stroke-width="2"/>
  <!-- head -->
  <g class="head">
    <rect x="149" y="176" width="13" height="16" fill="{skin_d}"/>
    <circle cx="157" cy="160" r="23" fill="{skin}"/>
    <path d="M134 162 Q130 134 156 134 Q176 134 179 150 Q166 146 156 150 Q150 156 148 168 Z" fill="{hair}"/>
    <path d="M137 150 Q154 130 178 145" stroke="#F7F1FB" stroke-width="7" fill="none" stroke-linecap="round"/>
    <circle cx="150" cy="166" r="4.5" fill="{skin_d}"/><circle cx="150" cy="173" r="2" fill="#F5C34B"/>
    <circle cx="170" cy="161" r="2.3" fill="#1B1020"/>
    <path d="M168 172 q5 4 10 -1" stroke="#1B1020" stroke-width="2" fill="none" stroke-linecap="round"/>
  </g>
  <!-- near arm -->
  <g class="hand1">
    <path d="M160 200 L194 230 L244 228" stroke="{shirt}" stroke-width="12" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M206 229 L244 228" stroke="{skin}" stroke-width="10" fill="none" stroke-linecap="round"/>
    <circle cx="246" cy="228" r="6" fill="{skin}"/>
  </g>
</g>"""

    # Terminal with code that types itself
    x0, y0, tw, th = 440, 28, 532, 324
    term = [f'<rect x="{x0}" y="{y0}" width="{tw}" height="{th}" rx="12" fill="#0D0913" stroke="{BORDER}"/>',
            f'<path d="M{x0 + 12} {y0} h{tw - 24} a12 12 0 0 1 12 12 v22 h-{tw} v-22 a12 12 0 0 1 12 -12z" fill="{TILE}"/>',
            *[f'<circle cx="{x0 + 20 + i * 18}" cy="{y0 + 17}" r="5.5" fill="{c}"/>' for i, c in enumerate([PINK, LILAC, DEEP])],
            f'<text x="{x0 + tw / 2}" y="{y0 + 22}" font-size="12.5" text-anchor="middle" fill="{MUTED}" class="mono">about-me.ts</text>',
            f'<rect id="tc" class="cur" x="{x0 + 24}" y="{y0 + 54}" width="8" height="16" fill="{PINK}" opacity=".9"/>']
    t = 0.8
    size = 13.5
    for i, segs in enumerate(CODE):
        y = y0 + 68 + i * 32
        term.append(f'<text x="{x0 + 8}" y="{y}" font-size="11" text-anchor="start" class="mono" fill="{BORDER}">{i + 1:>2}</text>')
        svg, t = typed_text(x0 + 32, y, segs, size, t, 0.028, f"cl{i}", cursor="tc")
        term.append(svg)
        t += 0.15

    defs = f"""<defs>
  <clipPath id="sc"><rect x="1" y="1" width="430" height="{h - 2}" rx="16"/></clipPath>
  <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#F5D0FE" stop-opacity=".55"/><stop offset="1" stop-color="{LILAC}" stop-opacity=".05"/>
  </linearGradient>
  <linearGradient id="scr" x1="1" y1="0" x2="0" y2="0">
    <stop offset="0" stop-color="{LILAC}" stop-opacity="1"/><stop offset="1" stop-color="{LILAC}" stop-opacity="0"/>
  </linearGradient>
</defs>"""
    body = card(w, h) + defs + scene + "\n".join(term)
    alt = "Illustration of me coding at my desk at night, next to an about-me.ts file: " \
          "Front-End & Mobile developer and entrepreneur at Burkina Institute of Technology, building ScanMe and Fasohabitat."
    write("about.svg", svg_doc(w, h, body, alt, style))


BRING = [
    "An eye for design and color harmony: clean, intentional interfaces",
    "Effective AI prompting: I know how to get real results from AI tools",
    "Git & GitHub workflows",
]
CURRENTLY = [
    "Building ScanMe, my own product",
    "Vice President of the BIT Entrepreneurship Club",
    "Running N&C's Miam, an online crêpe business",
    "Sharpening public speaking and pitching skills",
]
SECTIONS = ["About me", "Tech stack", "GitHub stats", "Languages", "Featured projects"]
QUOTE = "Crafted with purpose, built to empower."


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def section(text):
    """A section heading, so even titles stay violet on black."""
    w, h = 1000, 64
    style = (FADE_CSS + "@keyframes line{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
             ".ln{transform-box:fill-box;transform-origin:left;animation:line 1.2s .2s cubic-bezier(.2,.7,.2,1) both}"
             "@keyframes pulse{0%,100%{opacity:.5}50%{opacity:1}}.pl{animation:pulse 2.4s ease-in-out infinite}")
    body = (f'<defs><linearGradient id="hl" x1="0" x2="1"><stop offset="0" stop-color="{VIOLET}"/>'
            f'<stop offset=".4" stop-color="{DEEP}" stop-opacity=".6"/><stop offset="1" stop-color="{DEEP}" stop-opacity="0"/></linearGradient></defs>'
            f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{CARD}" stroke="{BORDER}"/>'
            f'<rect class="pl" x="20" y="18" width="5" height="28" rx="2.5" fill="{PINK}"/>'
            f'<g {fade_in(0)}><text x="40" y="41" font-size="23" font-weight="800" fill="{TEXT}" letter-spacing="-0.3">{esc(text)}</text></g>'
            f'<rect class="ln" x="40" y="51" width="{w - 70}" height="2" rx="1" fill="url(#hl)"/>')
    write(f"section-{slug(text)}.svg", svg_doc(w, h, body, text, style))


def list_card(name, heading, items):
    w, h, pad = 490, 240, 28
    style = FADE_CSS
    parts = [card(w, h), title(pad, pad + 14, heading)]
    y = 86
    for i, item in enumerate(items):
        lines = textwrap.wrap(item, 56)
        parts.append(f'<g {fade_in(0.2 + i * 0.18)}><circle cx="{pad + 5}" cy="{y - 5}" r="4" fill="{SERIES[i % 3]}"/>')
        for j, line in enumerate(lines):
            parts.append(f'<text x="{pad + 20}" y="{y + j * 20}" font-size="14.5" fill="{TEXT}">{esc(line)}</text>')
        parts.append("</g>")
        y += 20 * len(lines) + 22
    write(f"{name}.svg", svg_doc(w, h, "\n".join(parts), f"{heading}: " + "; ".join(items), style))


def footer():
    w, h = 1000, 120
    style = (FADE_CSS + "@keyframes tw{0%,100%{opacity:.2}50%{opacity:1}}.tw{animation:tw 2.6s ease-in-out infinite}")
    stars = "".join(f'<circle class="tw" style="animation-delay:{d}s" cx="{x}" cy="{y}" r="{r}" fill="#fff"/>'
                    for x, y, r, d in [(80, 30, 1.4, 0), (190, 88, 1, 1.1), (820, 26, 1.5, .5), (930, 84, 1.1, 1.7), (520, 104, 1, 2.2)])
    body = (card(w, h) + stars +
            f'<g {fade_in(0.1)}><text x="{w / 2}" y="58" font-size="40" text-anchor="middle" fill="{VIOLET}" opacity=".6">&#8220;</text>'
            f'<text x="{w / 2}" y="76" font-size="21" font-style="italic" font-weight="600" text-anchor="middle" fill="{TEXT}">{esc(QUOTE)}</text>'
            f'<text x="{w / 2}" y="100" font-size="13" text-anchor="middle" fill="{MUTED}">— Christelle</text></g>')
    write("footer.svg", svg_doc(w, h, body, QUOTE, style))


def social(slug, label, width):
    h = 40
    body = (f'<rect x=".5" y=".5" width="{width - 1}" height="{h - 1}" rx="10" fill="{CARD}" stroke="{VIOLET}"/>'
            f'<g transform="translate(16 10) scale(0.8333)"><path d="{icon_path(slug)}" fill="{LILAC}"/></g>'
            f'<text x="46" y="25.5" font-size="14" font-weight="600" fill="{TEXT}">{esc(label)}</text>')
    write(f"btn-{slug}.svg", svg_doc(width, h, body, label))


def stack():
    w, pad, label_w, th, gap = 1000, 28, 160, 92, 10
    most = max(len(items) for _, items in STACK)
    tw = (w - 2 * pad - label_w - (most - 1) * gap) / most
    h = pad * 2 + len(STACK) * th + (len(STACK) - 1) * 14
    style = ("@keyframes pop{from{opacity:0;transform:translateY(8px) scale(.96)}to{opacity:1;transform:none}}"
             ".tile{animation:pop .6s ease-out both}"
             "@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}"
             ".ic{animation:bob 3s ease-in-out infinite}")
    parts = [card(w, h)]
    y, n = pad, 0
    for group, items in STACK:
        parts.append(f'<text x="{pad}" y="{y + th / 2 + 5}" font-size="14" font-weight="600" fill="{MUTED}">{esc(group)}</text>')
        for i, (slug, name) in enumerate(items):
            x = pad + label_w + i * (tw + gap)
            parts.append(
                f'<g class="tile" style="animation-delay:{n * 0.06:.2f}s">'
                f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="12" fill="{TILE}" stroke="{BORDER}"/>'
                f'<g class="ic" style="animation-delay:{n * 0.23:.2f}s">'
                f'<g transform="translate({x + tw / 2 - 16} {y + 16}) scale(1.3333)">'
                f'<path d="{icon_path(slug)}" fill="{SERIES[n % 3]}"/></g></g>'
                f'<text x="{x + tw / 2}" y="{y + 74}" font-size="13.5" font-weight="600" '
                f'text-anchor="middle" fill="{TEXT}">{esc(name)}</text></g>')
            n += 1
        y += th + 14
    write("stack.svg", svg_doc(w, h, "\n".join(parts), "Tech stack: " + ", ".join(
        nm for _, items in STACK for _, nm in items), style))


def skills():
    w, h, pad = 490, 300, 28
    x0, bw, row = 124, 266, 33
    style = (FADE_CSS + "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
             ".bar{transform-box:fill-box;transform-origin:left;animation:grow 1.2s cubic-bezier(.2,.7,.2,1) both}")
    parts = [card(w, h), title(pad, pad + 14, "Language proficiency", "Self-assessed"),
             f'<defs><linearGradient id="sb" x1="0" x2="1"><stop offset="0" stop-color="{DEEP}"/>'
             f'<stop offset=".6" stop-color="{VIOLET}"/><stop offset="1" stop-color="{PINK}"/></linearGradient></defs>']
    for i, (name, pct) in enumerate(SKILLS):
        y = 96 + i * row
        d = 0.3 + i * 0.12
        parts.append(
            f'<g {fade_in(d)}><text x="{pad}" y="{y + 5}" font-size="14" fill="{TEXT}">{esc(name)}</text>'
            f'<rect x="{x0}" y="{y - 5}" width="{bw}" height="10" rx="5" fill="{TRACK}"/>'
            f'<rect class="bar" style="animation-delay:{d:.2f}s" x="{x0}" y="{y - 5}" '
            f'width="{bw * pct / 100:.1f}" height="10" rx="5" fill="url(#sb)"/>'
            f'<text x="{w - pad}" y="{y + 5}" font-size="13" class="mono" text-anchor="end" fill="{LILAC}">{pct}%</text></g>')
    write("skills.svg", svg_doc(w, h, "\n".join(parts), "Language proficiency: " + ", ".join(
        f"{n} {p}%" for n, p in SKILLS), style))


def project_card(key, name, status, desc, tags):
    w, h, pad = 490, 160, 24
    lines = textwrap.wrap(desc, 62)[:2]
    sw = 18 + len(status) * 7.2
    parts = [card(w, h),
             f'<rect x="{pad}" y="{pad}" width="4" height="26" rx="2" fill="{VIOLET}"/>',
             f'<text x="{pad + 14}" y="{pad + 20}" font-size="19" font-weight="700" fill="{TEXT}">{esc(name)}</text>',
             f'<rect x="{w - pad - sw}" y="{pad + 2}" width="{sw}" height="22" rx="11" fill="{TRACK}" stroke="{BORDER}"/>',
             f'<text x="{w - pad - sw / 2}" y="{pad + 17}" font-size="11.5" font-weight="600" '
             f'text-anchor="middle" fill="{LILAC}">{esc(status)}</text>']
    for i, line in enumerate(lines):
        parts.append(f'<text x="{pad}" y="{pad + 54 + i * 20}" font-size="14" fill="{MUTED}">{esc(line)}</text>')
    x = pad
    for tag in tags:
        tw = 16 + len(tag) * 7
        parts.append(f'<rect x="{x}" y="{h - pad - 24}" width="{tw}" height="24" rx="6" fill="{TILE}" stroke="{BORDER}"/>'
                     f'<text x="{x + tw / 2}" y="{h - pad - 8}" font-size="12" class="mono" '
                     f'text-anchor="middle" fill="{TEXT}">{esc(tag)}</text>')
        x += tw + 8
    write(f"project-{key}.svg", svg_doc(w, h, "\n".join(parts), f"{name}: {desc}"))


# ── GitHub data ────────────────────────────────────────────────────────────
QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) { totalCount }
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
        "issues": u["issues"]["totalCount"],
        "contributed_to": u["repositoriesContributedTo"]["totalCount"],
        "commits": u["contributionsCollection"]["totalCommitContributions"],
        "contributions": cal["totalContributions"],
        "days": [[d["date"], d["contributionCount"]] for w in cal["weeks"] for d in w["contributionDays"]],
        "languages": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


def streaks(days):
    """Current and longest daily streak, with their date ranges."""
    longest, best, run, start = 0, (None, None), 0, None
    for date, count in days:
        if count:
            run, start = run + 1, start if run else date
            if run > longest:
                longest, best = run, (start, date)
        else:
            run = 0
    # Today may not have a contribution yet: don't break the streak for it.
    cur, i = 0, len(days) - 1
    if i >= 0 and days[i][1] == 0:
        i -= 1
    cur_end = days[i][0] if i >= 0 else None
    while i >= 0 and days[i][1]:
        cur, i = cur + 1, i - 1
    cur_start = days[i + 1][0] if cur else None
    return cur, (cur_start, cur_end), longest, best


def fmt(date, year=False):
    if not date:
        return "—"
    d = dt.date.fromisoformat(date)
    return f"{d:%b} {d.day}, {d.year}" if year else f"{d:%b} {d.day}"


# ── Dynamic images ─────────────────────────────────────────────────────────
def stats_card(s):
    w, h, pad = 490, 300, 28
    active = sum(1 for _, c in s["days"] if c)
    rows = [("Total stars earned", s["stars"]), ("Commits (last year)", s["commits"]),
            ("Pull requests", s["prs"]), ("Issues", s["issues"]),
            ("Contributed to", s["contributed_to"]), ("Public repositories", s["repos"])]
    rr, cx, cy = 58, 384, 168
    circ = 2 * 3.14159 * rr
    frac = min(active / 365, 1)
    style = (FADE_CSS + f"@keyframes draw{{from{{stroke-dashoffset:{circ:.1f}}}}}"
             ".arc{animation:draw 1.6s .4s cubic-bezier(.3,.7,.2,1) both}")
    parts = [card(w, h), title(pad, pad + 14, "Christelle's GitHub stats"),
             f'<defs><linearGradient id="rg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PINK}"/>'
             f'<stop offset="1" stop-color="{DEEP}"/></linearGradient></defs>']
    for i, (label, val) in enumerate(rows):
        y = 84 + i * 33
        parts.append(f'<g {fade_in(0.15 + i * 0.1)}>'
                     f'<circle cx="{pad + 5}" cy="{y - 5}" r="4" fill="{SERIES[i % 3]}"/>'
                     f'<text x="{pad + 20}" y="{y}" font-size="14" fill="{MUTED}">{esc(label)}</text>'
                     f'<text x="{pad + 230}" y="{y}" font-size="15" font-weight="700" text-anchor="end" fill="{TEXT}">{val}</text></g>')
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{rr}" fill="none" stroke="{TRACK}" stroke-width="10"/>'
        f'<circle class="arc" cx="{cx}" cy="{cy}" r="{rr}" fill="none" stroke="url(#rg)" stroke-width="10" '
        f'stroke-linecap="round" stroke-dasharray="{circ * frac:.1f} {circ:.1f}" transform="rotate(-90 {cx} {cy})"/>'
        f'<g {fade_in(1.0)}><text x="{cx}" y="{cy + 4}" font-size="30" font-weight="800" text-anchor="middle" fill="{TEXT}">{active}</text>'
        f'<text x="{cx}" y="{cy + 24}" font-size="11.5" text-anchor="middle" fill="{MUTED}">active days</text></g>')
    write("stats.svg", svg_doc(w, h, "\n".join(parts), "GitHub stats: " + ", ".join(f"{l} {v}" for l, v in rows), style))


def languages(s):
    w, h, pad = 490, 300, 28
    top = s["languages"][:6]
    total = sum(v for _, v in top) or 1
    style = (FADE_CSS + "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
             ".seg{transform-box:fill-box;transform-origin:left;animation:grow .5s ease-out both}")
    parts = [card(w, h), title(pad, pad + 14, "Most used languages", "Measured from my repositories"),
             f'<clipPath id="lb"><rect x="{pad}" y="88" width="{w - 2 * pad}" height="12" rx="6"/></clipPath>',
             f'<rect x="{pad}" y="88" width="{w - 2 * pad}" height="12" rx="6" fill="{TRACK}"/>',
             '<g clip-path="url(#lb)">']
    x = pad
    for i, (_, v) in enumerate(top):
        seg = (w - 2 * pad) * v / total
        parts.append(f'<rect class="seg" style="animation-delay:{0.2 + i * 0.35:.2f}s" x="{x:.1f}" y="88" '
                     f'width="{seg + 0.5:.1f}" height="12" fill="{SERIES[i]}"/>')
        x += seg
    parts.append("</g>")
    for i, (name, v) in enumerate(top):
        col, r = i % 2, i // 2
        cx, cy = pad + col * 218, 140 + r * 46
        parts.append(
            f'<g {fade_in(0.3 + i * 0.12)}><circle cx="{cx + 6}" cy="{cy - 5}" r="6" fill="{SERIES[i]}"/>'
            f'<text x="{cx + 20}" y="{cy}" font-size="14" font-weight="600" fill="{TEXT}">{esc(name)}</text>'
            f'<text x="{cx + 196}" y="{cy}" font-size="13" class="mono" text-anchor="end" '
            f'fill="{MUTED}">{100 * v / total:.1f}%</text></g>')
    write("languages.svg", svg_doc(w, h, "\n".join(parts), "Most used languages: " + ", ".join(
        f"{n} {100 * v / total:.0f}%" for n, v in top), style))


def streak_card(s):
    w, h, pad = 490, 300, 28
    cur, (cs, ce), longest, (ls, le) = streaks(s["days"])
    first = s["days"][0][0] if s["days"] else None
    third = w / 3
    cx, cy, r = w / 2, 138, 44
    circ = 2 * 3.14159 * r
    style = (FADE_CSS +
             "@keyframes flame{0%,100%{transform:scale(1)}50%{transform:scale(1.14) translateY(-1px)}}"
             f".flame{{transform-origin:{cx}px {cy - r}px;animation:flame 1.4s ease-in-out infinite}}"
             f"@keyframes draw{{from{{stroke-dashoffset:{circ:.1f}}}}}.arc{{animation:draw 1.4s .3s ease-out both}}")

    def column(x, value, label, sub, delay):
        return (f'<g {fade_in(delay)}><text x="{x:.1f}" y="{cy + 12}" font-size="32" font-weight="800" text-anchor="middle" fill="{TEXT}">{value}</text>'
                f'<text x="{x:.1f}" y="222" font-size="13" font-weight="600" text-anchor="middle" fill="{LILAC}">{esc(label)}</text>'
                f'<text x="{x:.1f}" y="242" font-size="11.5" text-anchor="middle" fill="{MUTED}">{esc(sub)}</text></g>')

    parts = [card(w, h), title(pad, pad + 14, "Streaks", "Days in a row with at least one contribution"),
             f'<defs><linearGradient id="fg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{DEEP}"/>'
             f'<stop offset="1" stop-color="{PINK}"/></linearGradient></defs>',
             f'<line x1="{third:.1f}" y1="100" x2="{third:.1f}" y2="250" stroke="{BORDER}"/>',
             f'<line x1="{2 * third:.1f}" y1="100" x2="{2 * third:.1f}" y2="250" stroke="{BORDER}"/>',
             column(third / 2, s["contributions"], "Contributions", f"Since {fmt(first, True)}", 0.1),
             f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{TRACK}" stroke-width="6"/>',
             f'<circle class="arc" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#fg)" stroke-width="6" '
             f'stroke-dasharray="{circ:.1f}" stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>',
             f'<g class="flame"><path d="M{cx} {cy - r - 14} c8 9 12 15 12 22 a12 12 0 0 1 -24 0 c0 -6 4 -10 6 -13 '
             f'c1 4 3 6 5 6 c0 -5 -1 -10 1 -15z" fill="url(#fg)" stroke="{CARD}" stroke-width="3"/></g>',
             column(cx, cur, "Current streak", f"{fmt(cs)} – {fmt(ce)}" if cur else "Start one today", 0.5),
             column(2.5 * third, longest, "Longest streak", f"{fmt(ls)} – {fmt(le)}" if longest else "—", 0.8)]
    write("streak.svg", svg_doc(w, h, "\n".join(parts),
                                f"{s['contributions']} contributions, current streak {cur} days, longest streak {longest} days", style))


def smooth_path(pts, floor):
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(p1[1] + (p2[1] - p0[1]) / 6, floor))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(p2[1] - (p3[1] - p1[1]) / 6, floor))
        d += f" C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d


def graph_card(s):
    """Weekly contributions over the last 26 weeks."""
    w, h, pad = 1000, 320, 28
    weeks = []
    days = s["days"]
    for i in range(0, len(days), 7):
        chunk = days[i:i + 7]
        weeks.append((chunk[0][0], sum(c for _, c in chunk)))
    weeks = weeks[-26:]
    peak = max((c for _, c in weeks), default=0)
    top = max(5, ((peak + 4) // 5) * 5)
    gx0, gx1, gy0, gy1 = 76, w - 40, 76, h - 64
    step = (gx1 - gx0) / max(len(weeks) - 1, 1)
    pts = [(gx0 + i * step, gy1 - (gy1 - gy0) * c / top) for i, (_, c) in enumerate(weeks)]
    line = smooth_path(pts, gy1)
    area = f"{line} L{pts[-1][0]:.1f} {gy1} L{pts[0][0]:.1f} {gy1} Z"
    style = (FADE_CSS +
             "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
             ".ln{stroke-dasharray:1;animation:draw 2.4s .3s ease-in-out both}"
             "@keyframes area{from{opacity:0}to{opacity:1}}.ar{animation:area 1.2s 1.8s ease-out both}"
             "@keyframes dot{from{opacity:0;transform:scale(0)}to{opacity:1;transform:none}}"
             ".dt{transform-box:fill-box;transform-origin:center;animation:dot .35s ease-out both}")
    parts = [card(w, h), title(pad, pad + 14, "Contribution graph", "Contributions per week, last 6 months"),
             f'<defs><linearGradient id="ag" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".45"/>'
             f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="lg" x1="0" x2="1"><stop offset="0" stop-color="{DEEP}"/><stop offset=".5" stop-color="{LILAC}"/>'
             f'<stop offset="1" stop-color="{PINK}"/></linearGradient></defs>']
    for k in range(6):
        v = top * k / 5
        y = gy1 - (gy1 - gy0) * k / 5
        parts.append(f'<line x1="{gx0}" y1="{y:.1f}" x2="{gx1}" y2="{y:.1f}" stroke="{BORDER}" stroke-dasharray="3 5"/>'
                     f'<text x="{gx0 - 14}" y="{y + 4:.1f}" font-size="11" text-anchor="end" class="mono" fill="{MUTED}">{v:g}</text>')
    last_month, last_x = None, -1e9
    for i, (date, _) in enumerate(weeks):
        m = dt.date.fromisoformat(date).strftime("%b")
        if m != last_month and pts[i][0] - last_x > 44:
            parts.append(f'<text x="{pts[i][0]:.1f}" y="{gy1 + 24}" font-size="11.5" text-anchor="middle" fill="{MUTED}">{m}</text>')
            last_month, last_x = m, pts[i][0]
    parts.append(f'<path class="ar" d="{area}" fill="url(#ag)"/>')
    parts.append(f'<path class="ln" pathLength="1" d="{line}" fill="none" stroke="url(#lg)" stroke-width="3" stroke-linecap="round"/>')
    for i, (p, (_, c)) in enumerate(zip(pts, weeks)):
        delay = 0.3 + 2.4 * i / max(len(pts) - 1, 1)
        parts.append(f'<circle class="dt" style="animation-delay:{delay:.2f}s" cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="{4.5 if c else 3}" '
                     f'fill="{TEXT if c else BORDER}" stroke="{VIOLET}" stroke-width="{2 if c else 0}"/>')
    parts.append(f'<text x="{w - pad}" y="{h - 18}" font-size="11.5" text-anchor="end" fill="{MUTED}">Updated {s["generated"]}</text>')
    write("graph.svg", svg_doc(w, h, "\n".join(parts), "Weekly contributions over the last 6 months", style))


def main():
    ASSETS.mkdir(exist_ok=True)
    cache = ASSETS / "stats.json"
    if "--offline" in sys.argv:
        stats = json.loads(cache.read_text())
    else:
        stats = fetch_stats()
        cache.write_text(json.dumps(stats, indent=1) + "\n")
    print("Writing:")
    hero()
    about()
    social("linkedin", "LinkedIn", 132)
    social("bluesky", "Bluesky", 124)
    social("gmail", "Gmail", 112)
    stack()
    skills()
    stats_card(stats)
    languages(stats)
    streak_card(stats)
    graph_card(stats)
    for p in PROJECTS:
        project_card(*p)
    for name in SECTIONS:
        section(name)
    list_card("bring", "What I bring", BRING)
    list_card("currently", "Currently", CURRENTLY)
    footer()


if __name__ == "__main__":
    main()
