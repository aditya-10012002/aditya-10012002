#!/usr/bin/env python3
"""Builds the SVG artwork in assets/ for the Aditya Line profile README.

Every SVG is self-contained: the fonts are subset and embedded, and the photos
are embedded, so GitHub shows them without loading anything from elsewhere.

    python3 tools/build.py --src ../Portfolio-Train --fonts /tmp/fonts

--src   a checkout of aditya-10012002/Portfolio-Train (screenshots and photos)
--old   a folder with hero.png and work.png, screenshots of the old Netlify portfolio
--fonts a folder with ZenKakuGothicNew-{Black,Bold,Medium}.ttf,
        DotGothic16-Regular.ttf and Caveat[wght].ttf (Google Fonts, OFL)
Needs: fonttools, brotli, ImageMagick (convert).
"""
import argparse, base64, html, io, math, os, random, subprocess, sys

from fontTools.ttLib import TTFont
from fontTools import subset as ftsubset
from fontTools.varLib import instancer

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--fonts", required=True)
ap.add_argument("--old", help="folder with hero.png and work.png screenshots of the old portfolio")
ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "assets"))
A = ap.parse_args()
OUT = os.path.abspath(A.out)
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- palette
CREAM, PAPER, PAPER2 = "#fbf8f0", "#f2ead8", "#e9dfc8"
INK, MUTE = "#1c1a17", "#5b554b"
GREEN, RED, BLUE, LED = "#1f7a4a", "#cf3f28", "#2b4f8e", "#ff9b30"

# ---------------------------------------------------------------- fonts
FONT_FILES = {
    "zk9": "ZenKakuGothicNew-Black.ttf",
    "zk7": "ZenKakuGothicNew-Bold.ttf",
    "zk5": "ZenKakuGothicNew-Medium.ttf",
    "dot": "DotGothic16-Regular.ttf",
    "hand": "Caveat[wght].ttf",
}
_fonts = {}


def font(key):
    if key not in _fonts:
        f = TTFont(os.path.join(A.fonts, FONT_FILES[key]))
        if "fvar" in f:
            f = instancer.instantiateVariableFont(f, {"wght": 600})
        _fonts[key] = f
    return _fonts[key]


def text_width(s, key, size):
    f = font(key)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = 0
    for ch in s:
        g = cmap.get(ord(ch))
        if g is None:
            g = cmap.get(32)
        w += hmtx[g][0]
    return w * size / upm


def wrap(s, key, size, maxw):
    lines, cur = [], ""
    for word in s.split():
        t = (cur + " " + word).strip()
        if text_width(t, key, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def font_face(key, chars):
    f = font(key)
    buf = io.BytesIO()
    f.save(buf)
    buf.seek(0)
    sub = TTFont(buf)
    opts = ftsubset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "palt"]
    opts.name_IDs = []
    opts.notdef_outline = True
    s = ftsubset.Subsetter(opts)
    s.populate(text="".join(sorted(chars)) + " ")
    s.subset(sub)
    out = io.BytesIO()
    sub.flavor = "woff2"
    sub.save(out)
    b = base64.b64encode(out.getvalue()).decode()
    return "@font-face{font-family:%s;src:url(data:font/woff2;base64,%s) format('woff2')}" % (key, b)


# ---------------------------------------------------------------- images
def img_data(path, w, h, q=74, gravity="center"):
    """Crop-to-fill and embed as a JPEG data URI (2x for sharp screens)."""
    if path.endswith(".svg"):
        return "data:image/svg+xml;base64," + base64.b64encode(open(path, "rb").read()).decode()
    W, H = int(w * 2), int(h * 2)
    jpg = subprocess.run(
        ["convert", path, "-auto-orient", "-strip", "-resize", f"{W}x{H}^", "-gravity", gravity,
         "-extent", f"{W}x{H}", "-quality", str(q), "-interlace", "Plane", "jpg:-"],
        check=True, capture_output=True).stdout
    return "data:image/jpeg;base64," + base64.b64encode(jpg).decode()


# ---------------------------------------------------------------- svg builder
def esc(s):
    return html.escape(str(s), quote=True)


class Svg:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.parts, self.defs, self.css = [], [], []
        self.chars = {}

    def add(self, s):
        self.parts.append(s)

    def t(self, x, y, s, key="zk5", size=16, fill=INK, anchor="start", extra=""):
        self.chars.setdefault(key, set()).update(s)
        a = "" if anchor == "start" else f' text-anchor="{anchor}"'
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{key}" font-size="{size}" fill="{fill}"{a} {extra}>{esc(s)}</text>')

    def use_chars(self, key, s):
        self.chars.setdefault(key, set()).update(s)

    def save(self, name):
        faces = "".join(font_face(k, v) for k, v in self.chars.items() if v)
        css = faces + "text{font-kerning:normal}" + "".join(self.css)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img">'
               f'<title>{esc(self.title)}</title><style>{css}</style><defs>{"".join(self.defs)}</defs>'
               + "".join(self.parts) + "</svg>")
        p = os.path.join(OUT, name)
        open(p, "w", encoding="utf-8").write(svg)
        print(f"{name:28s} {len(svg)/1024:7.1f} KB")


REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
SHADOW = ('<filter id="sh" x="-10%" y="-10%" width="120%" height="140%">'
          '<feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#000" flood-opacity=".28"/></filter>')
INKF = ('<filter id="ink" x="-20%" y="-20%" width="140%" height="140%">'
        '<feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7" result="n"/>'
        '<feDisplacementMap in="SourceGraphic" in2="n" scale="2.2"/>'
        '<feComponentTransfer><feFuncA type="table" tableValues="0 .9"/></feComponentTransfer></filter>')

SRC = os.path.abspath(A.src)
IMG = os.path.join(SRC, "img")


# ================================================================= header
def build_header():
    W, H = 840, 420
    s = Svg(W, H, "Aditya Line. A station sign reads アディティヤ, Aditya Kumar Sharma, while a cream and red train "
                  "runs past at dusk under Mount Fuji and a small black hole.")
    s.defs.append(f'<clipPath id="cl"><rect width="{W}" height="{H}" rx="20"/></clipPath>')
    s.defs.append('<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
                  '<stop offset="0" stop-color="#121a36"/><stop offset=".42" stop-color="#34295a"/>'
                  '<stop offset=".66" stop-color="#8f4a6e"/><stop offset=".8" stop-color="#e57f5c"/>'
                  '<stop offset=".9" stop-color="#f6b871"/></linearGradient>')
    s.defs.append('<radialGradient id="bhg"><stop offset="0" stop-color="#ffb466" stop-opacity=".55"/>'
                  '<stop offset="1" stop-color="#ffb466" stop-opacity="0"/></radialGradient>')
    s.defs.append('<linearGradient id="disk" x1="0" x2="1"><stop offset="0" stop-color="#ff7a2e"/>'
                  '<stop offset=".5" stop-color="#ffe6b0"/><stop offset="1" stop-color="#ff7a2e"/></linearGradient>')
    s.defs.append('<linearGradient id="beam" x1="0" x2="1"><stop offset="0" stop-color="#fff2c2" stop-opacity=".75"/>'
                  '<stop offset="1" stop-color="#fff2c2" stop-opacity="0"/></linearGradient>')
    s.defs.append('<linearGradient id="plat" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfc2a8"/>'
                  '<stop offset="1" stop-color="#a99a7f"/></linearGradient>')
    s.defs.append('<pattern id="dots" width="8" height="8" patternUnits="userSpaceOnUse">'
                  '<circle cx="4" cy="4" r="1.6" fill="#b8901c"/></pattern>')
    s.defs.append(SHADOW)
    s.css.append(
        ".tw{animation:tw 3.2s ease-in-out infinite}@keyframes tw{0%,100%{opacity:.25}50%{opacity:1}}"
        ".train{animation:run 15s linear infinite}@keyframes run{0%{transform:translateX(-760px)}100%{transform:translateX(900px)}}"
        ".mq{animation:mq 26s linear infinite}@keyframes mq{to{transform:translateX(var(--d))}}"
        ".pulse{animation:pl 5s ease-in-out infinite;transform-origin:742px 78px}@keyframes pl{50%{transform:scale(1.18);opacity:.7}}"
        ".lamp{animation:lp 1.6s steps(1) infinite}@keyframes lp{50%{opacity:.25}}"
        ".city{animation:tw 4s ease-in-out infinite}" + REDUCED)
    s.add('<g clip-path="url(#cl)">')
    s.add(f'<rect width="{W}" height="{H}" fill="url(#sky)"/>')
    rnd = random.Random(10012002)
    for i in range(70):
        x, y = rnd.uniform(0, W), rnd.uniform(0, 210)
        r = rnd.choice([.7, .9, 1.1, 1.4])
        s.add(f'<circle class="tw" cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" '
              f'style="animation-delay:-{rnd.uniform(0, 3.2):.2f}s"/>')
    # black hole (Lightbend)
    bx, by = 742, 78
    s.add(f'<circle class="pulse" cx="{bx}" cy="{by}" r="62" fill="url(#bhg)"/>')
    s.add(f'<path d="M{bx-44},{by} A44,11 0 0 1 {bx+44},{by}" fill="none" stroke="url(#disk)" stroke-width="5" opacity=".9"/>')
    s.add(f'<path d="M{bx-24},{by+1} A24,25 0 0 1 {bx+24},{by+1}" fill="none" stroke="url(#disk)" stroke-width="6"/>')
    s.add(f'<path d="M{bx-20},{by+2} A20,14 0 0 0 {bx+20},{by+2}" fill="none" stroke="#ffcf8e" stroke-width="1.6" opacity=".8"/>')
    s.add(f'<circle cx="{bx}" cy="{by}" r="17" fill="#030305"/>')
    s.add(f'<circle cx="{bx}" cy="{by}" r="18.2" fill="none" stroke="#ffe3b0" stroke-width="1" opacity=".9"/>')
    s.add(f'<path d="M{bx-52},{by+1} A52,12 0 0 0 {bx+52},{by+1}" fill="none" stroke="url(#disk)" stroke-width="7"/>')
    # Fuji and hills
    s.add('<path d="M-20,330 L60,286 C110,250 128,214 150,196 L168,196 C190,214 210,250 262,286 L330,330 Z" fill="#4b3966"/>')
    s.add('<path d="M150,196 L168,196 C178,205 186,214 194,226 L184,222 L176,230 L166,221 L156,231 L148,222 L138,227 C143,214 146,205 150,196Z" fill="#f4ece2"/>')
    s.add('<path d="M240,330 C330,288 400,300 470,284 C560,266 640,292 720,282 C780,276 820,286 860,292 L860,330Z" fill="#5d4070"/>')
    s.add('<path d="M-10,332 C120,312 260,322 420,310 C560,300 700,318 860,308 L860,340 L-10,340Z" fill="#3b2b4c"/>')
    for i in range(46):
        x = rnd.uniform(250, 830)
        y = rnd.uniform(300, 322)
        s.add(f'<circle class="city" cx="{x:.1f}" cy="{y:.1f}" r="1.3" fill="#ffd27a" '
              f'style="animation-delay:-{rnd.uniform(0, 4):.2f}s"/>')
    # catenary poles behind train
    for x in range(30, 860, 120):
        s.add(f'<rect x="{x}" y="262" width="3" height="84" fill="#2a2036"/>'
              f'<rect x="{x-10}" y="264" width="24" height="2.5" fill="#2a2036"/>')
    s.add('<path d="M0,272 L860,272" stroke="#2a2036" stroke-width="1"/>')
    # rails
    s.add('<rect x="0" y="342" width="840" height="5" fill="#2b2230"/>')
    # train (moving right)
    tr = ['<g class="train">']
    cars = [(0, False), (212, False), (424, True)]
    for cx, front in cars:
        L = 204
        if front:
            body = (f'M{cx},300 L{cx+150},300 C{cx+182},300 {cx+204},318 {cx+206},334 L{cx+206},340 L{cx},340 Z')
        else:
            body = f'M{cx},300 L{cx+L},300 L{cx+L},340 L{cx},340 Z'
        tr.append(f'<path d="{body}" fill="#f3ead4"/>')
        tr.append(f'<rect x="{cx}" y="295" width="{150 if front else L}" height="6" rx="2" fill="#bfb6a2"/>')
        tr.append(f'<rect x="{cx}" y="327" width="{206 if front else L}" height="6" fill="{RED}"/>')
        tr.append(f'<rect x="{cx}" y="334" width="{206 if front else L}" height="2" fill="#7a2416"/>')
        n = 6 if not front else 5
        for k in range(n):
            wx = cx + 12 + k * 26
            tr.append(f'<rect x="{wx}" y="307" width="18" height="13" rx="2" fill="#ffd98a"/>')
        if front:
            tr.append(f'<path d="M{cx+160},305 L{cx+178},305 C{cx+188},309 {cx+194},315 {cx+197},321 L{cx+160},321Z" fill="#26303a"/>')
            tr.append(f'<circle cx="{cx+201}" cy="330" r="2.6" fill="#fff6d0"/>')
            tr.append(f'<polygon points="{cx+203},326 {cx+330},310 {cx+330},352 {cx+203},334" fill="url(#beam)"/>')
        else:
            tr.append(f'<rect x="{cx+L-3}" y="304" width="9" height="34" fill="#3a3330"/>')
        for wx in (cx + 26, cx + 44, cx + L - 44, cx + L - 26):
            tr.append(f'<circle cx="{wx}" cy="341" r="4.2" fill="#2b2230"/>')
    tr.append('<path d="M300,295 L316,278 L332,295 M310,284 L322,284" stroke="#2a2036" stroke-width="2" fill="none"/>')
    tr.append('</g>')
    s.add("".join(tr))
    # platform
    s.add('<rect x="0" y="352" width="840" height="70" fill="url(#plat)"/>')
    s.add('<rect x="0" y="352" width="840" height="3" fill="#f4efe4"/>')
    s.add('<rect x="0" y="360" width="840" height="12" fill="#e6b62e"/><rect x="0" y="360" width="840" height="12" fill="url(#dots)" opacity=".55"/>')
    # sign posts
    for x in (250, 580):
        s.add(f'<rect x="{x}" y="230" width="7" height="140" fill="#24332d"/>')
    # LED board hanging
    lx, ly, lw, lh = 200, 12, 440, 34
    s.add(f'<rect x="{lx+30}" y="0" width="3" height="{ly}" fill="#24332d"/><rect x="{lx+lw-33}" y="0" width="3" height="{ly}" fill="#24332d"/>')
    s.add(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" rx="5" fill="#0d0f10" stroke="#3b4246" stroke-width="2"/>')
    s.t(lx + 12, ly + 24, "次は", "dot", 17, "#5fd38a")
    s.defs.append(f'<clipPath id="ledc"><rect x="{lx+56}" y="{ly+3}" width="{lw-66}" height="{lh-6}"/></clipPath>')
    msg = "SENIOR SOFTWARE ENGINEER · WELLS FARGO   ◆   BUILDING AGENTIC AI   ◆   BLACK HOLES AFTER HOURS   ◆   日本語、一字ずつ   ◆   "
    mw = text_width(msg, "dot", 18)
    s.use_chars("dot", msg)
    s.add(f'<g clip-path="url(#ledc)"><g class="mq" style="--d:-{mw:.1f}px">')
    for k in range(3):
        s.add(f'<text x="{lx+60+k*mw:.1f}" y="{ly+24}" font-family="dot" font-size="18" fill="{LED}" '
              f'style="filter:drop-shadow(0 0 3px rgba(255,155,48,.8))">{esc(msg)}</text>')
    s.add('</g></g>')
    # station sign
    sx, sy, sw, sh = 170, 58, 500, 176
    s.add(f'<g filter="url(#sh)"><rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="8" fill="{CREAM}"/></g>')
    s.add(f'<rect x="{sx+16}" y="{sy+14}" width="40" height="44" rx="5" fill="{CREAM}" stroke="{GREEN}" stroke-width="3"/>')
    s.t(sx + 36, sy + 32, "AL", "zk9", 13, GREEN, "middle")
    s.t(sx + 36, sy + 51, "00", "zk9", 18, INK, "middle")
    s.t(sx + sw / 2, sy + 30, "あ で ぃ て ぃ や", "zk7", 14, MUTE, "middle")
    s.t(sx + sw / 2, sy + 94, "アディティヤ", "zk9", 56, INK, "middle", 'letter-spacing="1"')
    s.t(sx + sw / 2, sy + 124, "Aditya Kumar Sharma", "zk7", 21, INK, "middle")
    s.add(f'<path d="M{sx},{sy+138} H{sx+sw} V{sy+sh-8} A8,8 0 0 1 {sx+sw-8},{sy+sh} H{sx+8} A8,8 0 0 1 {sx},{sy+sh-8}Z" fill="{GREEN}"/>')
    s.t(sx + 16, sy + 163, "← 過去  yesterday", "zk7", 15, "#fff")
    s.t(sx + sw / 2, sy + 163, "ADITYA LINE", "zk9", 13, "#cfe9d9", "middle", 'letter-spacing="3"')
    s.t(sx + sw - 16, sy + 163, "tomorrow  未来 →", "zk7", 15, "#fff", "end")
    # departure lamp on post
    s.add(f'<circle class="lamp" cx="{sx+sw-24}" cy="{sy+36}" r="6" fill="{RED}"/>')
    s.add('</g>')
    s.add(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="19" fill="none" stroke="#000" stroke-opacity=".25" stroke-width="2"/>')
    s.save("header.svg")


# ================================================================= station signs
STATIONS = [
    ("01", "げんてん", "原点", "Origins"),
    ("02", "ほんぎょう", "本業", "Day job"),
    ("03", "こうぼう", "工房", "Workshop"),
    ("04", "きかんしつ", "機関室", "Engine room"),
    ("05", "しょさい", "書斎", "Writing"),
    ("06", "よりみち", "寄り道", "Detours"),
    ("07", "しゅうてん", "終点", "Terminus"),
]


def build_signs():
    names = ["Departure"] + [st[3] for st in STATIONS]
    for i, (no, kana, kanji, rom) in enumerate(STATIONS):
        W, H = 840, 140
        s = Svg(W, H, f"Station {int(no)}: {kanji}, {rom}")
        s.defs.append(SHADOW)
        s.add(f'<g filter="url(#sh)"><rect x="6" y="4" width="{W-12}" height="{H-14}" rx="10" fill="{CREAM}"/></g>')
        s.add(f'<rect x="26" y="22" width="44" height="48" rx="6" fill="{CREAM}" stroke="{GREEN}" stroke-width="3"/>')
        s.t(48, 41, "AL", "zk9", 13, GREEN, "middle")
        s.t(48, 62, no, "zk9", 20, INK, "middle")
        s.t(W / 2, 30, " ".join(kana), "zk7", 13, MUTE, "middle")
        s.t(W / 2, 76, kanji, "zk9", 46, INK, "middle", 'letter-spacing="6"')
        s.t(W / 2, 98, rom, "zk7", 17, INK, "middle")
        y0 = 106
        s.add(f'<path d="M6,{y0} H{W-6} V{H-20} A10,10 0 0 1 {W-16},{H-10} H16 A10,10 0 0 1 6,{H-20}Z" fill="{GREEN}"/>')
        prev = names[i]
        nxt = names[i + 2] if i + 2 < len(names) else "Departure ↻"
        if i + 2 >= len(names):
            s.use_chars("zk7", "↻")
        s.t(26, y0 + 18, "← " + prev, "zk7", 13.5, "#fff")
        s.t(W / 2, y0 + 18, f"STATION {int(no)}", "zk9", 11, "#cfe9d9", "middle", 'letter-spacing="3"')
        s.t(W - 26, y0 + 18, nxt + (" →" if i + 2 < len(names) else ""), "zk7", 13.5, "#fff", "end")
        # little lamp + clock on the right
        s.add(f'<circle cx="{W-56}" cy="46" r="20" fill="#fff" stroke="{INK}" stroke-width="3"/>'
              f'<path d="M{W-56},46 V33 M{W-56},46 L{W-47},51" stroke="{INK}" stroke-width="2.5" stroke-linecap="round"/>'
              f'<circle cx="{W-56}" cy="46" r="2" fill="{RED}"/>')
        s.save(f"station-{no}.svg")


# ================================================================= facts (Origins)
def build_facts():
    W, H = 840, 150
    facts = [("NIT Warangal", "B.Tech, Computer Science", "2023", GREEN),
             ("JEE 2019", "Main AIR 1621 · 99.87 %ile", "入試", BLUE),
             ("IEEE paper", "NLP on lockdown tweets", "2023", RED),
             ("JLPT ~N4", "and climbing", "日本語", "#7b4b94")]
    s = Svg(W, H, "Four facts: NIT Warangal, B.Tech Computer Science 2023. JEE 2019, Main AIR 1621, 99.87 percentile. "
                  "IEEE paper on NLP of lockdown tweets, 2023. JLPT about N4 and climbing.")
    s.defs.append(SHADOW)
    s.defs.append(INKF)
    cw = (W - 12 - 3 * 14) / 4
    for k, (big, small, tag, col) in enumerate(facts):
        x = 6 + k * (cw + 14)
        s.add(f'<g filter="url(#sh)"><rect x="{x:.1f}" y="6" width="{cw:.1f}" height="{H-20}" rx="8" fill="{PAPER}"/></g>')
        s.add(f'<rect x="{x:.1f}" y="6" width="{cw:.1f}" height="6" rx="3" fill="{col}"/>')
        s.t(x + 16, 52, big, "zk9", 22, INK)
        for j, ln in enumerate(wrap(small, "zk5", 13.5, cw - 30)):
            s.t(x + 16, 76 + j * 18, ln, "zk5", 13.5, MUTE)
        cx, cy = x + cw - 34, H - 42
        s.add(f'<g filter="url(#ink)" transform="rotate(-12 {cx:.1f} {cy})" opacity=".85">'
              f'<circle cx="{cx:.1f}" cy="{cy}" r="20" fill="none" stroke="{col}" stroke-width="2.4"/>'
              f'<circle cx="{cx:.1f}" cy="{cy}" r="16" fill="none" stroke="{col}" stroke-width="1"/>')
        s.t(cx, cy + 5, tag, "zk9", 12 if len(tag) > 2 else 13, col, "middle")
        s.add('</g>')
    s.save("origins-facts.svg")


# ================================================================= timetable (Day job)
def build_timetable():
    W, H = 840, 330
    rows = [("Sep 2026", "Senior Software Engineer", "Agentic AI · architecture", True),
            ("Aug 2024", "Software Engineer", "Java services · agentic AI", False),
            ("Jul 2023", "Program Associate", "Angular · Spring", False),
            ("May 2022", "Summer Intern", "React chat app · NLP models", False)]
    s = Svg(W, H, "Departure board for Wells Fargo, Hyderabad. Sep 2026 Senior Software Engineer, agentic AI and scalable "
                  "architecture, running now. Aug 2024 Software Engineer. Jul 2023 Program Associate. May 2022 Summer Intern.")
    s.css.append(".blink{animation:bl 1.2s steps(1) infinite}@keyframes bl{50%{opacity:.15}}"
                 ".glow{filter:drop-shadow(0 0 2.5px rgba(255,155,48,.75))}" + REDUCED)
    s.add(f'<rect x="2" y="2" width="{W-4}" height="{H-4}" rx="14" fill="#24332d"/>')
    s.add(f'<rect x="14" y="14" width="{W-28}" height="{H-28}" rx="8" fill="#0c0e0f"/>')
    s.t(34, 50, "WELLS FARGO", "zk9", 20, "#f4efe4", extra='letter-spacing="2"')
    s.t(34 + text_width("WELLS FARGO", "zk9", 20) + 24, 50, "HYDERABAD", "dot", 17, "#9aa39d")
    s.t(W - 34, 50, "時刻表  TIMETABLE", "zk7", 15, "#9aa39d", "end")
    s.add(f'<rect x="26" y="64" width="{W-52}" height="30" fill="#1b1f21"/>')
    cols = (40, 160, 440, W - 40)
    for x, lab, a in ((cols[0], "発車 SINCE", "start"), (cols[1], "種別 SERVICE", "start"),
                      (cols[2], "停車駅 STOPS", "start"), (cols[3], "状態", "end")):
        s.t(x, 85, lab, "zk7", 12.5, "#9aa39d", a)
    for k, (when, role, stops, now) in enumerate(rows):
        y = 130 + k * 48
        s.add(f'<path d="M26,{y+18} H{W-26}" stroke="#262b2e" stroke-width="1"/>')
        s.t(cols[0], y, when, "dot", 19, RED if now else LED, extra='class="glow"')
        s.t(cols[1], y, role, "zk7", 19, "#f4efe4")
        s.t(cols[2], y, stops, "dot", 14.5, "#5fd38a")
        if now:
            s.t(cols[3], y, "運行中 NOW", "dot", 15, RED, "end", 'class="blink"')
        else:
            s.t(cols[3], y, "通過", "dot", 15, "#5d6662", "end")
    s.save("dayjob-board.svg")


# ================================================================= tickets (Workshop)
TICKETS = [
    ("0001", "工房 → 宇宙", "Lightbend", "A black hole and the deep sea, computed live from real physics in your browser.",
     "WebGL shaders · Python physics", "lightbend.jpg", "live"),
    ("0002", "工房 → 試験", "UploadSaathi", "Resizes photos, signatures and PDFs to the rules of 139 Indian exams, on your device.",
     "Image and PDF tools · EN / HI", "uploadsaathi.jpg", "live"),
    ("0003", "工房 → 紙", "Loose Leaf", "A scrapbook-style journal for my writing, now opening to other writers.",
     "Cloudflare Workers · editor", "looseleaf.jpg", "live"),
    ("0004", "工房 → 日本語", "Crack JLPT", "Kanji by radicals, with mnemonics and spaced repetition. No ads, 100+ downloads.",
     "Android · Google Play", "crackjlpt.jpg", "live"),
    ("0005", "工房 → 友達", "SocialBook", "A full social network with sign-up, follows, profiles and a live timeline.",
     "MongoDB · Express · React · Node", "socialbook.jpg", "live"),
    ("0006", "工房 → 審査", "PR Review AI Agent", "A GitHub App that reviews code by itself when a pull request opens.",
     "Python · GitHub Apps · LLMs", "pr-agent.svg", "shipped"),
    ("0007", "工房 → 新聞", "NewsGenie", "Personalised, summarised news with trending topics and a daily refresh.",
     "FastAPI · Next.js · Gemini", "newsgenie.svg", "shipped"),
    ("0008", "工房 → 図書", "PDF chatbot", "Ask questions of your PDFs, images included, with retrieval-augmented answers.",
     "LangChain · ChromaDB · Gemini", "pdf-chat.svg", "shipped"),
    ("0009", "工房 → 細胞", "Nuclei segmentation", "Segments cell nuclei with StarDist, then tracks them and corrects for drift.",
     "Deep learning · imaging", "nuclei.svg", "shipped"),
    ("0010", "工房 → 写真", "Hikari", "My own photo editor for my travel photos: RAW, masks and presets you try on first.",
     "Windows · Android · free download", "hikari.jpg", "live"),
    ("0011", "工房 → 本", "Obi", "A Japanese story reader with 70 books, from N5 to N1. Tap a word or open a sentence for its meaning.",
     "Windows · Android · free download", "obi.jpg", "live"),
    ("NEXT", "工房 → ロボット", "Robotics, in public", "Building on a real robot from day one with ROS 2, and filming the ride for YouTube.",
     "ROS 2 · hardware", "robotics.svg", "soon"),
]


def build_tickets():
    W, H = 400, 236
    for no, route, name, desc, fare, img, state in TICKETS:
        slug = name.lower().replace(" ", "-").replace(",", "")
        stamp = {"live": ("運行中", "LIVE", RED), "shipped": ("運行中", "SHIPPED", RED), "soon": ("建設中", "SOON", BLUE)}[state]
        s = Svg(W, H, f"Ticket {no}: {name}. {desc} {fare}. Stamp: {stamp[1].lower()}.")
        s.defs.append(f'<mask id="m"><rect width="{W}" height="{H}" rx="10" fill="#fff"/>'
                      f'<circle cx="0" cy="168" r="11" fill="#000"/><circle cx="{W}" cy="168" r="11" fill="#000"/></mask>')
        s.defs.append(INKF)
        s.defs.append('<filter id="ps" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="2" stdDeviation="2" flood-opacity=".3"/></filter>')
        head = BLUE if state == "soon" else RED
        s.add('<g mask="url(#m)">')
        s.add(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
        s.add(f'<rect width="{W}" height="34" fill="{head}"/>')
        s.t(16, 23, ("No. " + no) if no != "NEXT" else "NEXT SERVICE", "dot", 15, CREAM)
        s.t(W - 16, 23, route, "zk7", 14, CREAM, "end")
        # wavy security pattern
        s.add(f'<path d="M0,40 {" ".join(f"Q{x+10},{36 if (x//20)%2==0 else 44} {x+20},40" for x in range(0, W, 20))}" '
              f'fill="none" stroke="{head}" stroke-opacity=".25" stroke-width="1"/>')
        # photo
        px, py, pw, ph = 16, 52, 152, 96
        data = img_data(os.path.join(IMG, img), pw, ph)
        s.add(f'<g transform="rotate(-2.5 {px+pw/2} {py+ph/2})" filter="url(#ps)">'
              f'<rect x="{px-5}" y="{py-5}" width="{pw+10}" height="{ph+10}" fill="#fff"/>'
              f'<image x="{px}" y="{py}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid slice" href="{data}"/></g>')
        s.add(f'<rect x="{px+pw/2-24}" y="{py-12}" width="48" height="15" fill="#f1d98a" opacity=".75" '
              f'transform="rotate(4 {px+pw/2} {py-4})"/>')
        # text
        tx, tw = 184, W - 184 - 14
        size = 21 if text_width(name, "zk9", 21) <= tw else 18
        s.t(tx, 72, name, "zk9", size, INK)
        for j, ln in enumerate(wrap(desc, "zk5", 13.5, tw)[:4]):
            s.t(tx, 96 + j * 18.5, ln, "zk5", 13.5, "#3d3932")
        s.add(f'<path d="M14,168 H{W-14}" stroke="{MUTE}" stroke-width="1.4" stroke-dasharray="5 5" opacity=".55"/>')
        s.t(18, 192, "運賃 FARE", "zk7", 10.5, MUTE, extra='letter-spacing="1.5"')
        s.t(18, 214, fare, "zk7", 14, INK)
        # stamp
        cx, cy = W - 56, 198
        col = stamp[2]
        s.add(f'<g filter="url(#ink)" transform="rotate(-14 {cx} {cy})" opacity=".88">'
              f'<circle cx="{cx}" cy="{cy}" r="31" fill="none" stroke="{col}" stroke-width="2.8"/>'
              f'<circle cx="{cx}" cy="{cy}" r="25.5" fill="none" stroke="{col}" stroke-width="1.1"/>')
        s.t(cx, cy + 1, stamp[0], "zk9", 14, col, "middle")
        s.t(cx, cy + 16, stamp[1], "dot", 10.5, col, "middle")
        s.add('</g></g>')
        s.add(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="10" fill="none" stroke="#000" stroke-opacity=".14" mask="url(#m)"/>')
        s.save(f"ticket-{slug}.svg")


# ================================================================= postcards (Writing)
POSTCARDS = [
    ("lost-hotel", "How a lost hotel reservation led me to my favourite place in Japan", "kanazawa.jpg", "TRAVEL", "旅"),
    ("fifteen-days", "15 days in Japan: my solo first-timer's itinerary", "kyoto.jpg", "TRAVEL", "旅"),
    ("purpose", "What is your purpose in life?", "japan/valley-sunset.jpg", "LIFE", "生"),
    ("life-precious", "Life is precious: the biggest lie of the modern world", "japan/mountain-evening.jpg", "LIFE", "生"),
]


def build_postcards():
    W, H = 400, 250
    for slug, title, img, cat, kanji in POSTCARDS:
        s = Svg(W, H, f"Postcard: {title}. An article on Medium.")
        s.defs.append(INKF)
        s.add(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="8" fill="{CREAM}" stroke="#000" stroke-opacity=".14"/>')
        data = img_data(os.path.join(IMG, img), 170, 222)
        s.defs.append('<clipPath id="pc"><rect x="12" y="14" width="170" height="222" rx="3"/></clipPath>')
        s.add(f'<image x="12" y="14" width="170" height="222" preserveAspectRatio="xMidYMid slice" clip-path="url(#pc)" href="{data}"/>')
        s.add(f'<path d="M196,22 V228" stroke="{MUTE}" stroke-opacity=".35"/>')
        s.t(208, 34, "POST CARD", "zk9", 11, MUTE, extra='letter-spacing="4"')
        s.t(208, 50, "郵便はがき", "zk7", 10.5, MUTE, extra='letter-spacing="2"')
        # stamp
        sx, sy = W - 62, 14
        perf = "".join(f'<circle cx="{sx+x}" cy="{sy}" r="2.2" fill="{CREAM}"/><circle cx="{sx+x}" cy="{sy+60}" r="2.2" fill="{CREAM}"/>' for x in range(0, 50, 6)) + \
               "".join(f'<circle cx="{sx}" cy="{sy+y}" r="2.2" fill="{CREAM}"/><circle cx="{sx+48}" cy="{sy+y}" r="2.2" fill="{CREAM}"/>' for y in range(0, 62, 6))
        s.add(f'<rect x="{sx}" y="{sy}" width="48" height="60" fill="#efe2c4"/>{perf}')
        s.add(f'<rect x="{sx+5}" y="{sy+5}" width="38" height="50" fill="none" stroke="{RED}" stroke-width="1"/>')
        s.add(f'<circle cx="{sx+24}" cy="{sy+27}" r="11" fill="{RED}"/>')
        s.t(sx + 24, sy + 51, "日本 84", "zk7", 8.5, INK, "middle")
        # postmark
        mx, my = W - 92, 82
        s.add(f'<g filter="url(#ink)" opacity=".7" transform="rotate(-10 {mx} {my})">'
              f'<circle cx="{mx}" cy="{my}" r="24" fill="none" stroke="{INK}" stroke-width="1.6"/>')
        s.t(mx, my - 6, "MEDIUM", "dot", 8.5, INK, "middle")
        s.t(mx, my + 10, kanji, "zk9", 14, INK, "middle")
        s.add("".join(f'<path d="M{mx+28},{my-10+k*7} q8,-4 16,0 t16,0 t16,0" fill="none" stroke="{INK}" stroke-width="1.2"/>' for k in range(4)))
        s.add("</g>")
        # handwritten title on ruled lines
        lines = wrap(title, "hand", 24, W - 208 - 20)
        y0 = 132 if len(lines) <= 3 else 118
        for k in range(4):
            s.add(f'<path d="M208,{y0+8+k*30} H{W-16}" stroke="{MUTE}" stroke-opacity=".3"/>')
        for k, ln in enumerate(lines[:4]):
            s.t(210, y0 + k * 30, ln, "hand", 24, "#22314f")
        s.t(W - 16, H - 16, f"{cat} · read on Medium →", "zk7", 11, RED, "end")
        s.save(f"postcard-{slug}.svg")


# ================================================================= film strip (Detours)
FILM = ["express-arriving.jpg", "arcade-night.jpg", "jizo.jpg", "red-signal.jpg", "temple-2024.jpg",
        "express-seats.jpg", "city-sea.jpg", "stone.jpg", "valley-sunset.jpg", "temple-dusk.jpg", "osaka-fun.jpg", "lookout.jpg"]


def build_film():
    W, H = 840, 292
    fw, fh, gap = 150, 200, 14
    step = fw + gap
    setw = step * len(FILM)
    s = Svg(W, H, "A strip of film sliding past with my photos from Japan: an express arriving, a night arcade, "
                  "jizo statues, a red signal, temples, a city by the sea and mountain sunsets.")
    s.css.append(f".roll{{animation:roll 70s linear infinite}}@keyframes roll{{to{{transform:translateX(-{setw}px)}}}}" + REDUCED)
    s.defs.append(f'<clipPath id="fc"><rect width="{W}" height="{H}" rx="12"/></clipPath>')
    g = ['<g id="set">']
    for k, f in enumerate(FILM):
        x = 8 + k * step
        data = img_data(os.path.join(IMG, "japan", f), fw, fh, q=72)
        g.append(f'<image x="{x}" y="46" width="{fw}" height="{fh}" preserveAspectRatio="xMidYMid slice" href="{data}"/>')
        g.append(f'<text x="{x+4}" y="15" font-family="dot" font-size="10.5" fill="{LED}" opacity=".85">ADITYA 400  寄り道</text>')
        g.append(f'<text x="{x+4}" y="{H-5}" font-family="dot" font-size="11" fill="{LED}">{k+1}A</text>')
        g.append(f'<text x="{x+fw-4}" y="{H-5}" font-family="dot" font-size="11" fill="{LED}" text-anchor="end">▶ {k+2}</text>')
    for x in range(0, setw, 22):
        g.append(f'<rect x="{x+6}" y="22" width="12" height="15" rx="2.5" fill="{PAPER}" opacity=".9"/>'
                 f'<rect x="{x+6}" y="{H-37}" width="12" height="15" rx="2.5" fill="{PAPER}" opacity=".9"/>')
    g.append("</g>")
    s.use_chars("dot", "0123456789A▶ ADITYA 400 寄り道")
    s.defs.append("".join(g))
    s.add('<g clip-path="url(#fc)">')
    s.add(f'<rect width="{W}" height="{H}" fill="#17130f"/>')
    s.add(f'<g class="roll"><use href="#set"/><use href="#set" x="{setw}"/><use href="#set" x="{setw*2}"/></g>')
    s.add('</g>')
    s.add(f'<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="11" fill="none" stroke="#000" stroke-opacity=".3" stroke-width="2"/>')
    s.save("detours-film.svg")


# ================================================================= ink stamps (Detours)
def build_stamps():
    W, H = 840, 206
    items = [("日本", "Japan", "Kanazawa is my favourite", RED,
              '<path d="M-17,-9h34M-13,-3h26M-9,-9v24M9,-9v24M-15,-14q15,6 30,0" />'),
             ("写真", "Photography", "street and travel", BLUE,
              '<rect x="-16" y="-9" width="32" height="22" rx="3"/><circle cx="0" cy="2" r="6.5"/><path d="M-7,-9l3,-5h8l3,5"/>'),
             ("宇宙", "Space", "why Lightbend exists", "#7b4b94",
              '<circle r="7"/><ellipse rx="18" ry="6" transform="rotate(-20)"/>'),
             ("物語", "Webnovels", "very long stories", GREEN,
              '<path d="M-16,-11h12q2,0 2,3v20q0,-2 -2,-2h-12zM16,-11h-12q-2,0 -2,3v20q0,-2 2,-2h12z"/>'),
             ("ピアノ", "Piano", "a happy beginner", "#8a5a2b",
              '<rect x="-16" y="-10" width="32" height="22"/><path d="M-8,-10v22M0,-10v22M8,-10v22M-11,-10v12M-3,-10v12M5,-10v12M13,-10v12"/>'),
             ("問い", "Big questions", "purpose and meaning", INK,
              '<path d="M-6,-6q0,-8 6,-8t6,6q0,5 -6,8v5M0,12v1.5"/>')]
    s = Svg(W, H, "Station ink stamps for my hobbies: Japan, photography, space, webnovels, piano and big questions.")
    s.defs.append(INKF)
    s.defs.append(SHADOW)
    s.add(f'<g filter="url(#sh)"><rect x="6" y="4" width="{W-12}" height="{H-14}" rx="10" fill="{PAPER}"/></g>')
    cw = (W - 12) / len(items)
    rnd = random.Random(7)
    for k, (jp, en, note, col, icon) in enumerate(items):
        cx, cy = 6 + cw * k + cw / 2, 70
        rot = rnd.uniform(-12, 10)
        s.add(f'<g filter="url(#ink)" opacity=".86" transform="rotate({rot:.1f} {cx:.1f} {cy})">'
              f'<circle cx="{cx:.1f}" cy="{cy}" r="46" fill="none" stroke="{col}" stroke-width="3"/>'
              f'<circle cx="{cx:.1f}" cy="{cy}" r="40" fill="none" stroke="{col}" stroke-width="1.2" stroke-dasharray="2 3"/>'
              f'<g transform="translate({cx:.1f} {cy-12})" fill="none" stroke="{col}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{icon}</g>')
        s.t(cx, cy + 28, jp, "zk9", 15, col, "middle")
        s.add("</g>")
        s.t(cx, 146, en, "zk9", 14.5, INK, "middle")
        lines = wrap(note, "zk5", 11.5, cw - 14)
        for j, ln in enumerate(lines[:2]):
            s.t(cx, 163 + j * 14, ln, "zk5", 11.5, MUTE, "middle")
    s.save("detours-stamps.svg")


# ================================================================= contact stubs (Terminus)
STUBS = [("email", "Email", "手紙 · say hello", RED, "@"),
         ("linkedin", "LinkedIn", "名刺 · in/aditya1001", "#0a66c2", "in"),
         ("medium", "Medium", "書斎 · @adityakr1001", INK, "M"),
         ("looseleaf", "Loose Leaf", "日記 · my blog", GREEN, "LL"),
         ("passerby", "Instagram", "写真 · passerby_captures", "#c13584", "◎"),
         ("instagram", "Instagram", "日常 · adi_1.00.1", "#8a5a2b", "◎"),
         ("youtube", "YouTube", "映像 · videos", "#d4231c", "▶"),
         ("x", "X", "呟き · @AdityaK41533650", INK, "X")]


def build_stubs():
    W, H = 200, 70
    for slug, name, sub, col, glyph in STUBS:
        s = Svg(W, H, f"{name}: {sub.split(' · ')[1]}")
        s.defs.append(f'<mask id="m"><rect width="{W}" height="{H}" rx="7" fill="#fff"/>'
                      f'<circle cx="52" cy="0" r="6" fill="#000"/><circle cx="52" cy="{H}" r="6" fill="#000"/></mask>')
        s.add(f'<g mask="url(#m)"><rect width="{W}" height="{H}" fill="{PAPER}"/><rect width="52" height="{H}" fill="{col}"/>')
        s.t(26, 43 if glyph not in ("◎", "▶") else 44, glyph, "zk9", 22 if len(glyph) == 1 else 18, CREAM, "middle")
        s.add(f'<path d="M52,8 V{H-8}" stroke="{CREAM}" stroke-width="1.5" stroke-dasharray="3 3"/>')
        s.t(64, 31, name, "zk9", 17, INK)
        size = 13
        while text_width(sub, "zk5", size) > W - 72 and size > 9.5:
            size -= .5
        s.t(64, 51, sub, "zk5", size, MUTE)
        s.add(f'<rect x=".6" y=".6" width="{W-1.2}" height="{H-1.2}" rx="7" fill="none" stroke="#000" stroke-opacity=".15"/></g>')
        s.save(f"stub-{slug}.svg")


# ================================================================= footer
def build_footer():
    W, H = 840, 170
    s = Svg(W, H, "End of the line. The train pulls out into the night. Thanks for riding the Aditya Line.")
    s.defs.append(f'<clipPath id="cl"><rect width="{W}" height="{H}" rx="18"/></clipPath>')
    s.defs.append('<linearGradient id="n" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f1428"/>'
                  '<stop offset="1" stop-color="#2c2448"/></linearGradient>')
    s.css.append(".tw{animation:tw 3s ease-in-out infinite}@keyframes tw{50%{opacity:.2}}"
                 ".go{animation:go 9s cubic-bezier(.55,0,.85,.4) infinite}@keyframes go{0%,12%{transform:translateX(0)}100%{transform:translateX(980px)}}"
                 + REDUCED)
    s.add('<g clip-path="url(#cl)">')
    s.add(f'<rect width="{W}" height="{H}" fill="url(#n)"/>')
    rnd = random.Random(3)
    for i in range(50):
        s.add(f'<circle class="tw" cx="{rnd.uniform(0,W):.1f}" cy="{rnd.uniform(0,100):.1f}" r="{rnd.choice([.7,1,1.3])}" fill="#fff" style="animation-delay:-{rnd.uniform(0,3):.2f}s"/>')
    s.add('<circle cx="760" cy="40" r="16" fill="#f6ecd0"/><circle cx="752" cy="35" r="15" fill="#0f1428"/>')
    s.add(f'<rect x="0" y="138" width="{W}" height="4" fill="#4a3f5e"/>')
    tr = ['<g class="go">']
    for k in range(3):
        x = 70 + k * 92
        tr.append(f'<rect x="{x}" y="112" width="88" height="24" rx="{8 if k==2 else 3}" fill="#f3ead4"/>'
                  f'<rect x="{x}" y="128" width="88" height="4" fill="{RED}"/>')
        for j in range(4):
            tr.append(f'<rect x="{x+8+j*20}" y="117" width="12" height="7" rx="1.5" fill="#ffd98a"/>')
    tr.append('<circle cx="70" cy="124" r="2.5" fill="#ff4a3a"/>')
    tr.append('</g>')
    s.add("".join(tr))
    s.t(W / 2, 62, "Thanks for riding the Aditya Line", "zk9", 24, "#f4efe4", "middle")
    s.t(W / 2, 92, "終点 · end of the line · the next train leaves when I ship something new", "zk5", 14, "#b9b0cf", "middle")
    s.add('</g>')
    s.save("footer.svg")

# ================================================================= retired line (old portfolio)
def build_oldline():
    if not A.old:
        return
    W, H = 840, 330
    s = Svg(W, H, "Retired service: my pre-AI era portfolio from 2023, built with React, Framer Motion and Sanity CMS, "
                  "still running on Netlify. Two photos show its hero page and its project grid.")
    s.defs.append(INKF)
    s.defs.append('<filter id="ps" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-opacity=".3"/></filter>')
    OLD = "#5f6f86"
    s.add(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="12" fill="{PAPER}" stroke="#000" stroke-opacity=".14"/>')
    s.add(f'<path d="M0,12 A12,12 0 0 1 12,0 H{W-12} A12,12 0 0 1 {W},12 V40 H0Z" fill="{OLD}"/>')
    s.t(20, 27, "旧線  THE OLD LINE", "zk9", 14, CREAM, extra='letter-spacing="2"')
    s.t(W - 20, 27, "RETIRED SERVICE · 2023", "dot", 15, CREAM, "end")
    # two old photos
    hero = img_data(os.path.join(A.old, "hero.png"), 300, 188, q=80, gravity="center")
    work = img_data(os.path.join(A.old, "work.png"), 250, 156, q=80, gravity="north")
    s.add(f'<g transform="rotate(4 330 230)" filter="url(#ps)"><rect x="196" y="146" width="262" height="168" fill="#fff"/>'
          f'<image x="202" y="152" width="250" height="156" preserveAspectRatio="xMidYMid slice" href="{work}"/></g>')
    s.add(f'<g transform="rotate(-3 180 160)" filter="url(#ps)"><rect x="24" y="62" width="312" height="200" fill="#fff"/>'
          f'<image x="30" y="68" width="300" height="188" preserveAspectRatio="xMidYMid slice" href="{hero}"/></g>')
    s.add('<rect x="150" y="52" width="60" height="16" fill="#f1d98a" opacity=".75" transform="rotate(-6 180 60)"/>')
    s.t(40, 300, "as it still runs today", "hand", 18, MUTE)
    # text
    tx = 486
    s.t(tx, 86, "Pre-AI era portfolio", "zk9", 27, INK)
    for j, ln in enumerate(wrap("My first portfolio, built line by line before AI tools wrote code alongside me. "
                               "Projects and skills came from a Sanity CMS.", "zk5", 14.5, W - tx - 24)):
        s.t(tx, 116 + j * 21, ln, "zk5", 14.5, "#3d3932")
    s.add(f'<path d="M{tx},196 H{W-24}" stroke="{MUTE}" stroke-width="1.4" stroke-dasharray="5 5" opacity=".55"/>')
    s.t(tx, 220, "運賃 FARE", "zk7", 10.5, MUTE, extra='letter-spacing="1.5"')
    s.t(tx, 242, "React · Framer Motion · SCSS · Sanity", "zk7", 14, INK)
    s.t(tx, 272, "still running at", "zk5", 12.5, MUTE)
    s.t(tx, 292, "adityakumarsharma.netlify.app", "dot", 15, OLD)
    cx, cy = W - 66, 284
    s.add(f'<g filter="url(#ink)" transform="rotate(-12 {cx} {cy})" opacity=".88">'
          f'<rect x="{cx-40}" y="{cy-28}" width="80" height="56" rx="6" fill="none" stroke="{GREEN}" stroke-width="2.8"/>'
          f'<rect x="{cx-35}" y="{cy-23}" width="70" height="46" rx="4" fill="none" stroke="{GREEN}" stroke-width="1"/>')
    s.t(cx, cy + 2, "保存", "zk9", 18, GREEN, "middle")
    s.t(cx, cy + 17, "PRESERVED", "dot", 10.5, GREEN, "middle")
    s.add("</g>")
    s.save("oldline-portfolio.svg")


# ================================================================= research paper (Writing)
def build_paper():
    W, H = 840, 252
    title = "Sentiment Analysis of Tweets during Covid-19 Lockdown in India"
    s = Svg(W, H, f"Research paper on IEEE Xplore: {title}. ICCCNT 2023, the 14th International Conference on "
                  "Computing Communication and Networking Technologies, Delhi, 6 to 8 July 2023.")
    s.defs.append(INKF)
    NAVY = "#23406e"
    s.add(f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="12" fill="{CREAM}" stroke="#000" stroke-opacity=".14"/>')
    s.add(f'<path d="M0,12 A12,12 0 0 1 12,0 H{W-12} A12,12 0 0 1 {W},12 V40 H0Z" fill="{NAVY}"/>')
    s.t(20, 27, "研究  RESEARCH PAPER", "zk9", 14, CREAM, extra='letter-spacing="2"')
    s.t(W - 20, 27, "IEEE XPLORE · ICCCNT 2023", "dot", 15, CREAM, "end")
    # tweet bubbles illustration
    bx, by = 34, 72
    s.add(f'<rect x="{bx}" y="{by}" width="150" height="130" rx="8" fill="{PAPER}" stroke="{NAVY}" stroke-opacity=".25"/>')
    for k, (yy, w, col) in enumerate(((84, 104, GREEN), (122, 84, MUTE), (160, 118, RED))):
        x0 = bx + 14 + (0 if k % 2 == 0 else 18)
        s.add(f'<rect x="{x0}" y="{yy}" width="{w}" height="24" rx="12" fill="#fff" stroke="{col}" stroke-width="2"/>'
              f'<path d="M{x0+14},{yy+24} l-4,8 l10,-8" fill="#fff" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>')
        s.add(f'<circle cx="{x0+14}" cy="{yy+12}" r="5" fill="{col}"/>')
        s.add(f'<rect x="{x0+26}" y="{yy+9}" width="{w-40}" height="6" rx="3" fill="{col}" opacity=".35"/>')
    tx = 208
    lines = wrap(title, "zk9", 22, W - tx - 150)
    for j, ln in enumerate(lines):
        s.t(tx, 78 + j * 28, ln, "zk9", 22, INK)
    y = 78 + len(lines) * 28 + 4
    s.t(tx, y, "Aditya Kumar Sharma, with Deepanshu Jindal, Yash Kumawat and Manjubala Bisi", "zk5", 13, "#3d3932")
    for j, ln in enumerate(wrap("How Indians felt about the lockdown, read from their tweets with NLP and ensemble models.",
                                "zk5", 13.5, W - tx - 150)):
        s.t(tx, y + 24 + j * 19, ln, "zk5", 13.5, MUTE)
    s.add(f'<path d="M{tx},{H-48} H{W-24}" stroke="{MUTE}" stroke-width="1.4" stroke-dasharray="5 5" opacity=".55"/>')
    s.t(tx, H - 24, "ICCCNT 2023 · Delhi · 6–8 July 2023", "zk7", 13, INK)
    s.t(W - 24, H - 24, "DOI 10.1109/ICCCNT56998.2023.10306581", "dot", 12.5, NAVY, "end")
    cx, cy = W - 78, 98
    s.add(f'<g filter="url(#ink)" transform="rotate(-12 {cx} {cy})" opacity=".88">'
          f'<circle cx="{cx}" cy="{cy}" r="40" fill="none" stroke="{NAVY}" stroke-width="2.8"/>'
          f'<circle cx="{cx}" cy="{cy}" r="34" fill="none" stroke="{NAVY}" stroke-width="1"/>')
    s.t(cx, cy - 2, "掲載", "zk9", 18, NAVY, "middle")
    s.t(cx, cy + 16, "PUBLISHED", "dot", 9.5, NAVY, "middle")
    s.t(cx, cy + 29, "2023", "dot", 10.5, NAVY, "middle")
    s.add("</g>")
    s.save("writing-ieee-paper.svg")


build_header()
build_signs()
build_facts()
build_timetable()
build_tickets()
build_postcards()
build_film()
build_stamps()
build_stubs()
build_footer()
build_oldline()
build_paper()
