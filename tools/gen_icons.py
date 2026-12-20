#!/usr/bin/env python3
"""wiip icon generator: SVG(procedural) -> PNG (rsvg-convert) -> ICO (hand-packed PNG entries).

Usage: python3 tools/gen_icons.py   (run from the repo root)
Outputs:
  assets/icons/<name>.png        1024x1024 transparent
  assets/icons/tray-black.png / tray-white.png   256x256
  assets/icons/ico/<name>.ico    16/20/24/32/48/64/128/256
  assets/icons/src/<name>.svg    (+ <name>.small.svg used for <=48px)
"""
import math, os, random, struct, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "icons"
C = 512
ICO_SIZES = [16, 20, 24, 32, 48, 64, 128, 256]
SMALL_MAX = 48  # sizes <= this use the simplified "small" artwork


def pt(r, a):
    return C + r * math.sin(math.radians(a)), C - r * math.cos(math.radians(a))


def arc(r, a0, a1):
    x0, y0 = pt(r, a0)
    x1, y1 = pt(r, a1)
    large = 1 if (a1 - a0) % 360 > 180 else 0
    return f"M{x0:.2f} {y0:.2f}A{r} {r} 0 {large} 1 {x1:.2f} {y1:.2f}"


def squircle(a=464, n=5.0, steps=240):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        pts.append(f"{C + a * math.copysign(abs(c) ** (2 / n), c):.1f},{C + a * math.copysign(abs(s) ** (2 / n), s):.1f}")
    return "M" + "L".join(pts) + "Z"


def seg(r, w, gap, cap, k):
    capdeg = math.degrees((w / 2) / r) if cap == "round" else 0
    half = max(22.5 - gap / 2 - capdeg, 1.5)
    return arc(r, k * 45 - half, k * 45 + half)


LIT = 1  # upper-right segment (45deg clockwise from top)


def ring_svg(s, small):
    """s: ring spec dict. Returns svg for 8 segments with one lit."""
    r, uw, lw, gap, cap = s["r"], s["uw"], s["lw"], s["gap"], s.get("cap", "round")
    if small:
        r = s.get("r_small", r)
        uw, lw = min(uw * 1.5, 96), min(lw * 1.45, 104)
        gap = max(gap, 17)
        if s.get("solid_small"):
            return f'<circle cx="512" cy="512" r="{r}" fill="none" stroke="{s["unlit"]}" stroke-width="{uw}" opacity="{s.get("unlit_op", 1)}"/>'
    o = []
    uop = s.get("unlit_op", 1)
    if s.get("outline"):
        for k in range(8):
            o.append(f'<path d="{seg(r, uw + 18, gap, cap, k)}" fill="none" stroke="{s["outline"]}" stroke-opacity=".55" stroke-width="{uw + 18}" stroke-linecap="{cap}"/>')
    if s.get("unlit_glow") and not small:
        g = "".join(f'<path d="{seg(r, uw, gap, cap, k)}"/>' for k in range(8) if k != LIT)
        o.append(f'<g fill="none" stroke="{s["unlit_glow"]}" stroke-width="{uw * 1.3:.0f}" stroke-linecap="{cap}" opacity=".35" filter="url(#glow)">{g}</g>')
    for k in range(8):
        if k == LIT:
            continue
        d = seg(r, uw, gap, cap, k)
        if s.get("emboss"):
            o.append(f'<path d="{d}" transform="translate(0,6)" fill="none" stroke="#4A5468" stroke-opacity=".45" stroke-width="{uw}" stroke-linecap="{cap}"/>')
            o.append(f'<path d="{d}" transform="translate(0,-5)" fill="none" stroke="#FFFFFF" stroke-opacity=".95" stroke-width="{uw}" stroke-linecap="{cap}"/>')
        o.append(f'<path d="{d}" fill="none" stroke="{s["unlit"]}" stroke-opacity="{uop}" stroke-width="{uw}" stroke-linecap="{cap}"/>')
    d = seg(r, lw, gap, cap, LIT)
    if s.get("glow") and not small:
        o.append(f'<path d="{d}" fill="none" stroke="{s["glow"]}" stroke-width="{lw * 1.9:.0f}" stroke-linecap="{cap}" opacity=".95" filter="url(#glow)"/>')
    elif s.get("glow"):
        o.append(f'<path d="{d}" fill="none" stroke="{s["glow"]}" stroke-width="{lw * 1.5:.0f}" stroke-linecap="{cap}" opacity=".6" filter="url(#glow)"/>')
    o.append(f'<path d="{d}" fill="none" stroke="{s["lit"]}" stroke-width="{lw}" stroke-linecap="{cap}"/>')
    if s.get("core") and not small:
        o.append(f'<path d="{d}" fill="none" stroke="{s["core"]}" stroke-opacity=".9" stroke-width="{lw * 0.34:.0f}" stroke-linecap="round"/>')
    return "".join(o)


def arrow_svg(paint, scale, width_px, small, emboss=False, glow=None, op=1.0):
    if small:
        scale, width_px = scale * 1.12, width_px * 1.45
    lw = width_px / scale
    d = "M-62 62L70-70M-2-70H70V2"
    body = f'fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="{lw:.1f}"'
    o = [f'<g transform="translate(512 512) scale({scale})">']
    if glow and not small:
        o.append(f'<path d="{d}" {body} stroke="{glow}" opacity=".8" filter="url(#glow2)"/>')
    if emboss:
        o.append(f'<path d="{d}" {body} stroke="#4A5468" stroke-opacity=".45" transform="translate(0 6)"/>')
        o.append(f'<path d="{d}" {body} stroke="#FFFFFF" stroke-opacity=".95" transform="translate(0 -5)"/>')
    o.append(f'<path d="{d}" {body} stroke="{paint}" stroke-opacity="{op}"/></g>')
    return "".join(o)


def star(x, y, s, fill):
    return (f'<path transform="translate({x} {y})" fill="{fill}" d="M0 {-s}Q0 0 {s} 0Q0 0 0 {s}Q0 0 {-s} 0Q0 0 0 {-s}Z"/>')


# ----------------------------------------------------------------------------- backgrounds
def bg_synthwave(small):
    bars = "".join(f'<rect x="200" y="{y}" width="624" height="{h}" fill="#000"/>' for y, h in [(560, 8), (592, 12), (626, 17), (662, 23), (700, 30)])
    sun = (f'<defs><linearGradient id="sun" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFC24D"/><stop offset=".55" stop-color="#FF5C8A"/><stop offset="1" stop-color="#C21FA8"/></linearGradient>'
           f'<mask id="sunm"><rect width="1024" height="1024" fill="#fff"/>{bars}</mask>'
           f'<linearGradient id="gnd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3A0F5E"/><stop offset="1" stop-color="#12062B"/></linearGradient></defs>')
    o = [sun, '<circle cx="512" cy="560" r="235" fill="url(#sun)" opacity=".62" mask="url(#sunm)"/>',
         '<rect x="0" y="740" width="1024" height="300" fill="url(#gnd)"/>',
         '<rect x="0" y="738" width="1024" height="5" fill="#FF4FC3" opacity=".9"/>']
    if not small:
        for yy in (762, 790, 826, 872, 932, 1010):
            o.append(f'<rect x="0" y="{yy}" width="1024" height="3.5" fill="#FF4FC3" opacity=".4"/>')
        for i in range(-9, 10):
            o.append(f'<line x1="512" y1="740" x2="{512 + i * 150}" y2="1060" stroke="#FF4FC3" stroke-opacity=".38" stroke-width="3.5"/>')
    return "".join(o)


def bg_blackhole(small):
    rnd = random.Random(7)
    o = ['<defs><radialGradient id="halo"><stop offset=".55" stop-color="#FF8A2A" stop-opacity=".0"/><stop offset=".8" stop-color="#FF8A2A" stop-opacity=".28"/><stop offset="1" stop-color="#FF8A2A" stop-opacity="0"/></radialGradient></defs>',
         '<circle cx="512" cy="512" r="400" fill="url(#halo)"/>']
    if not small:
        for _ in range(70):
            x, y = rnd.uniform(70, 954), rnd.uniform(70, 954)
            if math.hypot(x - 512, y - 512) < 355:
                continue
            o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice([1.6, 2.2, 3, 4]):.1f}" fill="#fff" opacity="{rnd.uniform(.3, .9):.2f}"/>')
    o.append('<circle cx="512" cy="512" r="218" fill="#000"/>')
    o.append(f'<circle cx="512" cy="512" r="224" fill="none" stroke="#FFB066" stroke-opacity=".7" stroke-width="{10 if small else 5}"/>')
    return "".join(o)


def bg_summer(small):
    return ('<defs><radialGradient id="sunglow"><stop offset="0" stop-color="#FFD25E" stop-opacity=".75"/><stop offset="1" stop-color="#FFD25E" stop-opacity="0"/></radialGradient></defs>'
            '<circle cx="790" cy="240" r="330" fill="url(#sunglow)"/>')


def bg_keycap(small):
    return ('<defs><linearGradient id="kb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F3F5F9"/><stop offset="1" stop-color="#AEB5C4"/></linearGradient>'
            '<radialGradient id="kt" cx=".5" cy=".4" r=".75"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#D5DAE4"/></radialGradient>'
            '<radialGradient id="bleed"><stop offset="0" stop-color="#4DA3FF" stop-opacity=".8"/><stop offset="1" stop-color="#4DA3FF" stop-opacity="0"/></radialGradient></defs>'
            '<rect x="118" y="132" width="788" height="788" rx="176" fill="#6D7586"/>'
            '<rect x="118" y="112" width="788" height="788" rx="176" fill="url(#kb)"/>'
            '<rect x="178" y="166" width="668" height="668" rx="126" fill="url(#kt)" stroke="#9AA2B3" stroke-opacity=".7" stroke-width="5"/>'
            '<rect x="186" y="172" width="652" height="652" rx="120" fill="none" stroke="#fff" stroke-opacity=".8" stroke-width="4"/>'
            '<circle cx="680" cy="344" r="190" fill="url(#bleed)"/>')


def fg_developer(small):
    if small:
        return ""
    x, y = 822, 202
    p = lambda dx: f'M{x + dx - 8} {y - 30}L{x + dx - 34} {y}L{x + dx - 8} {y + 30}'
    q = lambda dx: f'M{x + dx + 8} {y - 30}L{x + dx + 34} {y}L{x + dx + 8} {y + 30}'
    return (f'<g fill="none" stroke="#8CFF9A" stroke-width="14" stroke-linecap="round" stroke-linejoin="round" opacity=".95">'
            f'<path d="{p(-22)}"/><path d="{q(22)}"/></g>')


def fg_master(small):
    gold = "url(#gold)"
    o = [f'<circle cx="512" cy="512" r="{362}" fill="none" stroke="{gold}" stroke-width="{16 if small else 9}"/>']
    if not small:
        o.append(f'<circle cx="512" cy="512" r="238" fill="none" stroke="{gold}" stroke-opacity=".55" stroke-width="5"/>')
        o.append(star(826, 206, 40, "#FFF6D6") + star(886, 290, 18, "#FFE7A3") + star(770, 150, 12, "#FFFFFF"))
    return "".join(o)


EXTRA_DEFS = {
    "holo": ('<linearGradient id="hg" gradientUnits="userSpaceOnUse" x1="200" y1="200" x2="824" y2="824"><stop offset="0" stop-color="#FF6EC7"/><stop offset=".35" stop-color="#6EE7FF"/><stop offset=".7" stop-color="#B58CFF"/><stop offset="1" stop-color="#FF8AD8"/></linearGradient>'
             '<linearGradient id="hedge" gradientUnits="userSpaceOnUse" x1="48" y1="48" x2="976" y2="976"><stop offset="0" stop-color="#FF7AD0"/><stop offset=".3" stop-color="#7BE9FF"/><stop offset=".6" stop-color="#C2A0FF"/><stop offset="1" stop-color="#FFB27A"/></linearGradient>'),
    "blackhole": ('<linearGradient id="disc" gradientUnits="userSpaceOnUse" x1="200" y1="824" x2="824" y2="200"><stop offset="0" stop-color="#7A2A08"/><stop offset=".6" stop-color="#E4631A"/><stop offset="1" stop-color="#FFB066"/></linearGradient>'),
    "master": ('<linearGradient id="gold" gradientUnits="userSpaceOnUse" x1="180" y1="180" x2="844" y2="844"><stop offset="0" stop-color="#FFEBB0"/><stop offset=".45" stop-color="#E2B04C"/><stop offset="1" stop-color="#A8771F"/></linearGradient>'),
}

# ----------------------------------------------------------------------------- themes
def R(**k):
    base = dict(r=300, uw=58, lw=58, gap=10)
    base.update(k)
    return base


THEMES = {
    "sky": dict(tile=("#FFFFFF", "#C4DFFF"), hl=.9, border="#6C8FBF",
                    ring=R(unlit="#6E8DB8", unlit_op=.6, lit="#1F7BFF", lw=64, glow="#3FA0FF", core="#CFE8FF"),
                    arrow=dict(paint="#1F7BFF")),
    "black": dict(gloss=.28, tile=("#3A3C42", "#060607"), hl=.5, border="#FFFFFF", border_op=.12,
                  ring=R(unlit="#FFFFFF", unlit_op=.9, uw=40, lw=62, lit="#21E1FF", glow="#00C8FF", core="#E9FDFF", unlit_glow="#FFFFFF"),
                  arrow=dict(paint="#F2F7FF", glow="#9FD8FF")),
    "white": dict(tile=("#FFFFFF", "#ECEFF4"), hl=1, border="#8A94A6",
                  ring=R(unlit="#B4BAC6", lit="#2F7BFF", lw=62, glow="#6AA6FF"),
                  arrow=dict(paint="#9199A9")),
    "pastel": dict(tile=("#F7F3FF", "#D5F2FF"), hl=.95, border="#8A7FB0", edge=("url(#hedge)", 10, .85),
                 ring=R(unlit="url(#hg)", unlit_op=.55, uw=54, lw=66, lit="url(#hg)", glow="#B07CFF", core="#FFFFFF"),
                 arrow=dict(paint="url(#hg)")),
    "silver": dict(gloss=.28, tile=("#32353D", "#101216"), hl=.35, border="#FFFFFF", border_op=.1, bg=bg_keycap,
                   ring=R(r=240, unlit="#A4ACBE", uw=46, lw=54, lit="#3C9BFF", glow="#4DA3FF", core="#D8ECFF", emboss=True, r_small=250),
                   arrow=dict(paint="#A4ACBE", emboss=True, scale=1.0, width=36)),
    "neon": dict(gloss=.28, tile=("#34125E", "#10052A"), hl=.4, border="#FF4FC3", border_op=.25, bg=bg_synthwave,
                             ring=R(unlit="#FF3CB4", uw=50, lw=60, lit="#FFB020", glow="#FF8A00", core="#FFF3C9", unlit_glow="#FF3CB4", outline="#1A0636"),
                             arrow=dict(paint="#FFD36B", glow="#FF8A00")),
    "dusk": dict(gloss=.28, tile=("#352C4A", "#15121E"), hl=.4, border="#FFFFFF", border_op=.1,
                      ring=R(unlit="#EBBCBA", unlit_op=.78, uw=54, lw=62, lit="#F6C177", glow="#F6C177", core="#FFF1D6"),
                      arrow=dict(paint="#C4A7E7")),
    "citrus": dict(tile=("#FFF7E3", "#F5D49F"), hl=.9, border="#C58A3B", bg=bg_summer,
                   ring=R(unlit="#1FBFC9", unlit_op=.88, lit="#FF5E4D", lw=64, glow="#FFB02E", core="#FFE9B0"),
                   arrow=dict(paint="#FF5E4D")),
    "ember": dict(gloss=.28, tile=("#17171E", "#000000"), hl=.28, border="#FFFFFF", border_op=.1, bg=bg_blackhole,
                       ring=R(r=330, uw=70, lw=76, lit="#FFE9C8", glow="#FF8A2A", core="#FFFFFF", unlit="url(#disc)", unlit_glow="#FF7A1A", gap=8, r_small=330),
                       arrow=dict(paint="#FFD7A8", glow="#FF8A2A", scale=1.2, width=30)),
    "terminal": dict(gloss=.28, tile=("#34393F", "#101316"), hl=.35, border="#FFFFFF", border_op=.1, fg=fg_developer,
                      ring=R(unlit="#2FB457", unlit_op=.9, uw=56, lw=62, cap="butt", gap=8, lit="#8CFF9A", glow="#39D353", core="#E6FFE9"),
                      arrow=dict(paint="#8CFF9A", glow="#39D353")),
    "lavender": dict(tile=("#F1F2FF", "#C3C9FF"), hl=.9, border="#6B6FB5",
                      ring=R(unlit="#5B8CFF", unlit_op=.7, uw=48, lw=60, lit="#7C3AED", glow="#A78BFA", core="#E6DCFF"),
                      rings2=[R(r=148, uw=28, lw=36, gap=12, unlit="#9A7CFF", unlit_op=.75, lit="#2F7BFF", glow="#5AA2FF", core="#D6E8FF", solid_small=True, r_small=140)],
                      arrow=dict(paint="#2F7BFF", scale=.62, width=22)),
    "gold": dict(gloss=.28, tile=("#1B2E5E", "#050A1B"), hl=.45, border="#FFD98A", border_op=.25, fg=fg_master,
                   ring=R(r=290, unlit="url(#gold)", uw=50, lw=60, lit="#FFFFFF", glow="#9EC4FF", core="#FFFFFF", r_small=300),
                   arrow=dict(paint="url(#gold)", glow="#E2B04C")),
}


def build(name, small=False):
    t = THEMES[name]
    top, bot = t["tile"]
    tile = squircle(464)
    inner = squircle(459)
    edge = t.get("edge")
    hlw = t.get("hl", .8)
    border_op = t.get("border_op", .22)
    extra = EXTRA_DEFS.get({"pastel": "holo", "ember": "blackhole", "gold": "master"}.get(name, ""), "")
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">',
         '<defs>',
         f'<clipPath id="tc"><path d="{tile}"/></clipPath>',
         f'<linearGradient id="tg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset="1" stop-color="{bot}"/></linearGradient>',
         '<linearGradient id="gl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".42"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>',
         f'<linearGradient id="hl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="{hlw}"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></linearGradient>',
         '<linearGradient id="sh" x1="0" y1="0" x2="0" y2="1"><stop offset=".72" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".14"/></linearGradient>',
         '<filter id="glow" filterUnits="userSpaceOnUse" x="-100" y="-100" width="1224" height="1224"><feGaussianBlur stdDeviation="22"/></filter>',
         '<filter id="glow2" filterUnits="userSpaceOnUse" x="-100" y="-100" width="1224" height="1224"><feGaussianBlur stdDeviation="14"/></filter>',
         '<filter id="soft" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="12"/></filter>',
         extra, '</defs>',
         f'<path d="{tile}" transform="translate(0 10)" fill="#000" opacity=".3" filter="url(#soft)"/>',
         f'<path d="{tile}" fill="url(#tg)"/>',
         '<g clip-path="url(#tc)">']
    if t.get("bg"):
        o.append(t["bg"](small))
    o.append(f'<ellipse cx="512" cy="210" rx="400" ry="190" fill="url(#gl)" opacity="{t.get('gloss', .5)}"/>')
    specs = [t["ring"]] + t.get("rings2", [])
    for s in specs:
        o.append(ring_svg(s, small))
    a = dict(t["arrow"])
    o.append(arrow_svg(a.get("paint"), a.get("scale", 1.45), a.get("width", 46), small, a.get("emboss", False), a.get("glow"), 1.0))
    if t.get("fg"):
        o.append(t["fg"](small))
    o.append('<rect width="1024" height="1024" fill="url(#sh)"/></g>')
    o.append(f'<path d="{tile}" fill="none" stroke="{t["border"]}" stroke-opacity="{border_op}" stroke-width="3"/>')
    if edge:
        o.append(f'<path d="{inner}" fill="none" stroke="{edge[0]}" stroke-opacity="{edge[2]}" stroke-width="{edge[1]}"/>')
    o.append(f'<path d="{inner}" fill="none" stroke="url(#hl)" stroke-width="7"/>')
    o.append('</svg>')
    return "".join(o)


def tray(color):
    r, uw, lw, gap = 400, 66, 150, 12
    parts = []
    for k in range(8):
        if k == LIT:
            continue
        parts.append(f'<path d="{seg(r, uw, gap, "butt", k)}" fill="none" stroke="{color}" stroke-width="{uw}"/>')
    parts.append(f'<path d="{seg(r - 5, lw, gap - 2, "butt", LIT)}" fill="none" stroke="{color}" stroke-width="{lw}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024">{"".join(parts)}</svg>'


def render(svg_text, px, out_png):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg_text)
        tmp = f.name
    try:
        subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-o", str(out_png), tmp], check=True)
    finally:
        os.unlink(tmp)


def write_ico(entries, path):
    """entries: list of (size, png_bytes)."""
    n = len(entries)
    head = struct.pack("<HHH", 0, 1, n)
    off = 6 + 16 * n
    dirs, blobs = b"", b""
    for size, data in entries:
        b = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", b, b, 0, 0, 1, 32, len(data), off + len(blobs))
        blobs += data
    Path(path).write_bytes(head + dirs + blobs)


def make_ico(full_svg, small_svg, path):
    entries = []
    with tempfile.TemporaryDirectory() as td:
        for s in ICO_SIZES:
            p = Path(td) / f"{s}.png"
            render(small_svg if s <= SMALL_MAX else full_svg, s, p)
            entries.append((s, p.read_bytes()))
    write_ico(entries, path)


def main():
    for d in ("src", "ico"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    for name in THEMES:
        full, small = build(name, False), build(name, True)
        (OUT / "src" / f"{name}.svg").write_text(full)
        (OUT / "src" / f"{name}.small.svg").write_text(small)
        render(full, 1024, OUT / f"{name}.png")
        make_ico(full, small, OUT / "ico" / f"{name}.ico")
        print("ok", name)
    for col, hexv in (("black", "#000000"), ("white", "#FFFFFF")):
        svg = tray(hexv)
        (OUT / "src" / f"tray-{col}.svg").write_text(svg)
        render(svg, 256, OUT / f"tray-{col}.png")
        make_ico(svg, svg, OUT / "ico" / f"tray-{col}.ico")
        print("ok tray", col)


if __name__ == "__main__":
    main()
