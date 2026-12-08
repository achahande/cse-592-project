"""Draw two blocky toy-figure characters with lightsabers as an SVG."""
import math, sys

YELLOW = "#f6cd2c"; YELLOW_D = "#d9ad12"; INK = "#1d1d1d"

HILT_DEFS = ('<linearGradient id="hm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f4f4"/>'
             '<stop offset=".45" stop-color="#b0b0b0"/><stop offset="1" stop-color="#4a4a4a"/></linearGradient>'
             '<linearGradient id="hd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6a6a6a"/>'
             '<stop offset="1" stop-color="#151515"/></linearGradient>')

def hilt(p0, p1):
    """Detailed saber hilt (same design as the title's), pommel at p0, emitter at p1."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy); ang = math.degrees(math.atan2(dy, dx)); k = length / 140
    ridges = "".join(f'<rect x="{x}" y="12" width="5" height="40" rx="1.5" fill="#161616"/>' for x in range(22, 72, 9))
    return (f'<g transform="translate({p0[0]},{p0[1]}) rotate({ang:.2f}) scale({k:.4f}) translate(0,-32)">'
            '<rect x="1" y="9" width="16" height="46" rx="6" fill="url(#hd)"/>'
            '<rect x="13" y="15" width="96" height="34" fill="url(#hm)"/>' + ridges +
            '<rect x="76" y="7" width="22" height="9" rx="2" fill="#2a2a2a"/><circle cx="87" cy="11.5" r="3.4" fill="#e81c1c"/>'
            '<rect x="80" y="22" width="3" height="20" fill="#3a3a3a"/><rect x="88" y="22" width="3" height="20" fill="#3a3a3a"/>'
            '<rect x="102" y="10" width="8" height="44" rx="2" fill="url(#hd)"/>'
            '<path d="M110,15 L139,4 L139,60 L110,49 Z" fill="url(#hm)"/>'
            '<path d="M118,19 L132,15 M118,45 L132,49" stroke="#2a2a2a" stroke-width="3"/></g>')

def figure(cx, *, hair, hair_long, scar, beard, cloak, tunic, tabard, belt, pants, boots, saber, saber_side, brow_angle):
    s = []
    # cloak behind the body
    s.append(f'<path d="M{cx-82},222 C{cx-120},300 {cx-128},470 {cx-118},585 L{cx+118},585 C{cx+128},470 {cx+120},300 {cx+82},222 Z" fill="{cloak}"/>')
    # legs, hips, feet
    s.append(f'<rect x="{cx-98}" y="392" width="92" height="176" rx="10" fill="{pants}"/>')
    s.append(f'<rect x="{cx+6}" y="392" width="92" height="176" rx="10" fill="{pants}"/>')
    s.append(f'<rect x="{cx-102}" y="548" width="100" height="36" rx="8" fill="{boots}"/>')
    s.append(f'<rect x="{cx+2}" y="548" width="100" height="36" rx="8" fill="{boots}"/>')
    s.append(f'<rect x="{cx-102}" y="372" width="204" height="34" rx="8" fill="{pants}" stroke="#00000022" stroke-width="2"/>')
    # torso (trapezoid) + tabard crossing + belt
    s.append(f'<path d="M{cx-74},214 L{cx+74},214 L{cx+100},380 L{cx-100},380 Z" fill="{tunic}"/>')
    s.append(f'<path d="M{cx-60},214 L{cx},300 L{cx+60},214 L{cx+34},214 L{cx},262 L{cx-34},214 Z" fill="{tabard}"/>')
    s.append(f'<path d="M{cx-22},300 L{cx-30},380 L{cx+30},380 L{cx+22},300 Z" fill="{tabard}"/>')
    s.append(f'<rect x="{cx-96}" y="318" width="192" height="26" rx="4" fill="{belt}"/>')
    s.append(f'<rect x="{cx-14}" y="320" width="28" height="22" rx="3" fill="#b9b9b9"/>')
    # arms: saber arm reaches out to the side, other arm hangs
    sx = -1 if saber_side == "left" else 1
    hand_s = (cx + sx*128, 330); hand_o = (cx - sx*112, 352)
    for (hx, hy), shx in ((hand_s, cx + sx*70), (hand_o, cx - sx*70)):
        s.append(f'<line x1="{shx}" y1="236" x2="{hx}" y2="{hy-26}" stroke="{tunic}" stroke-width="46" stroke-linecap="round"/>')
        s.append(f'<line x1="{shx}" y1="236" x2="{hx}" y2="{hy-26}" stroke="#00000018" stroke-width="46" stroke-linecap="round"/>')
    # lightsaber in the saber hand: glow, core, hilt
    hx, hy = hand_s
    tip = (hx + sx*46, hy - 300)
    base = (hx + sx*5, hy - 80)  # blade starts where the hilt ends
    blade = f'x1="{base[0]}" y1="{base[1]}" x2="{tip[0]}" y2="{tip[1]}"'
    s.append(f'<line {blade} stroke="{saber}" stroke-width="40" stroke-linecap="butt" opacity="0.35" filter="url(#glow)"/>')
    s.append(f'<line {blade} stroke="{saber}" stroke-width="22" stroke-linecap="butt"/>')
    s.append(f'<circle cx="{tip[0]}" cy="{tip[1]}" r="11" fill="{saber}"/>')
    s.append(f'<line {blade} stroke="#ffffff" stroke-width="8" stroke-linecap="butt" opacity="0.9"/>')
    s.append(f'<circle cx="{tip[0]}" cy="{tip[1]}" r="4" fill="#ffffff" opacity="0.9"/>')
    ux, uy = tip[0] - base[0], tip[1] - base[1]; n = math.hypot(ux, uy)
    s.append(hilt((base[0] - 128*ux/n, base[1] - 128*uy/n), base))  # in line with the blade
    # hands (C-shaped toy hands)
    for (x, y) in (hand_s, hand_o):
        s.append(f'<circle cx="{x}" cy="{y}" r="22" fill="{YELLOW}" stroke="{YELLOW_D}" stroke-width="3"/>')
        s.append(f'<circle cx="{x}" cy="{y+4}" r="9" fill="{YELLOW_D}"/>')
    # neck, head, stud
    s.append(f'<rect x="{cx-30}" y="196" width="60" height="22" fill="{YELLOW_D}"/>')
    s.append(f'<rect x="{cx-62}" y="74" width="124" height="128" rx="26" fill="{YELLOW}" stroke="{YELLOW_D}" stroke-width="3"/>')
    # hair
    if hair_long is True:  # loose waves to the jaw, side-swept fringe
        s.append(f'<path d="M{cx-68},140 C{cx-74},70 {cx-30},48 {cx+4},48 C{cx+40},48 {cx+76},70 {cx+68},140 Z" fill="{hair}"/>')
        for m in (-1, 1):  # side locks with a wavy outer edge and scalloped ends
            x0 = cx + m*50
            s.append(f'<path d="M{x0},96 L{x0},176 Q{x0+m*2},204 {x0+m*14},200 Q{x0+m*20},214 {x0+m*30},204 '
                     f'Q{x0+m*42},208 {x0+m*36},186 Q{x0+m*44},164 {x0+m*30},146 Q{x0+m*40},124 {x0+m*24},100 Z" fill="{hair}"/>')
            s.append(f'<path d="M{x0+m*14},120 Q{x0+m*24},140 {x0+m*14},162 Q{x0+m*6},180 {x0+m*16},196" stroke="#5a3a24" stroke-width="4" fill="none" stroke-linecap="round"/>')
        # fringe swept to one side
        s.append(f'<path d="M{cx-62},112 C{cx-40},84 {cx+10},78 {cx+60},96 C{cx+30},94 {cx},100 {cx-20},118 C{cx-30},104 {cx-46},106 {cx-62},112 Z" fill="{hair}"/>')
        s.append(f'<path d="M{cx-30},72 Q{cx+10},62 {cx+44},78" stroke="#5a3a24" stroke-width="4" fill="none" stroke-linecap="round"/>')
    elif hair_long == "shaggy":  # side part on the viewer's left, fringe swept right, layered locks to the jaw
        s.append(f'<path d="M{cx-66},186 L{cx-72},166 L{cx-80},150 L{cx-74},128 L{cx-82},106 C{cx-82},62 {cx-40},36 {cx+4},38 '
                 f'C{cx+50},38 {cx+86},62 {cx+82},104 L{cx+88},126 L{cx+78},146 L{cx+84},168 L{cx+68},188 '
                 f'L{cx+60},170 L{cx+56},150 L{cx+56},118 '
                 f'L{cx+42},114 L{cx+32},102 L{cx+16},110 L{cx+6},98 L{cx-10},104 L{cx-28},88 '
                 f'L{cx-52},98 L{cx-56},150 L{cx-60},172 Z" fill="{hair}"/>')
        hl = "#6a4430"
        for d in (f'M{cx-24},52 Q{cx+16},50 {cx+54},76', f'M{cx-30},66 Q{cx+10},66 {cx+44},96',
                  f'M{cx-6},46 Q{cx+40},44 {cx+70},84', f'M{cx-70},110 Q{cx-66},140 {cx-70},162',
                  f'M{cx+72},110 Q{cx+68},140 {cx+74},160', f'M{cx-34},60 Q{cx-56},70 {cx-64},96'):
            s.append(f'<path d="{d}" stroke="{hl}" stroke-width="4" fill="none" stroke-linecap="round"/>')
    else:
        s.append(f'<path d="M{cx-70},150 C{cx-74},70 {cx-30},52 {cx},52 C{cx+30},52 {cx+74},70 {cx+70},150 '
                 f'L{cx+70},140 C{cx+66},148 {cx+52},148 {cx+50},140 L{cx+52},110 C{cx+20},98 {cx-20},106 {cx-52},116 '
                 f'L{cx-50},140 C{cx-52},148 {cx-66},148 {cx-70},140 Z" fill="{hair}"/>')
    # face
    s.append(f'<ellipse cx="{cx-22}" cy="142" rx="7" ry="9" fill="{INK}"/><ellipse cx="{cx+22}" cy="142" rx="7" ry="9" fill="{INK}"/>')
    s.append(f'<circle cx="{cx-20}" cy="139" r="2.4" fill="#fff"/><circle cx="{cx+24}" cy="139" r="2.4" fill="#fff"/>')
    s.append(f'<line x1="{cx-34}" y1="{126-brow_angle}" x2="{cx-12}" y2="{126+brow_angle}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    s.append(f'<line x1="{cx+12}" y1="{126+brow_angle}" x2="{cx+34}" y2="{126-brow_angle}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>')
    if scar:
        s.append(f'<path d="M{cx-36},112 L{cx-34},170" stroke="#b8643a" stroke-width="3.5" stroke-linecap="round"/>')
    if beard:
        s.append(f'<path d="M{cx-52},150 C{cx-50},196 {cx-24},214 {cx},214 C{cx+24},214 {cx+50},196 {cx+52},150 '
                 f'C{cx+40},168 {cx+24},166 {cx},166 C{cx-24},166 {cx-40},168 {cx-52},150 Z" fill="{hair}"/>')
        s.append(f'<path d="M{cx-16},178 Q{cx},190 {cx+16},178" stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round"/>')
    else:
        s.append(f'<path d="M{cx-16},176 Q{cx},170 {cx+16},176" stroke="{INK}" stroke-width="4" fill="none" stroke-linecap="round"/>')
    return "\n".join(s)

SUB = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] == "dark" else None
def label(cx, title, sub, color):
    return (f'<text x="{cx}" y="650" text-anchor="middle" font-size="40" font-weight="800" fill="{color}">{title}</text>'
            f'<text x="{cx}" y="694" text-anchor="middle" font-size="30" fill="{'#e8edf3' if SUB else '#3a3a3a'}">{sub}</text>')

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 720" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">
<title>Neural AI (red saber) and Symbolic AI (blue saber)</title>
<defs><filter id="glow" filterUnits="userSpaceOnUse" x="0" y="0" width="1000" height="720"><feGaussianBlur stdDeviation="9"/></filter>{HILT_DEFS}</defs>
<ellipse cx="300" cy="590" rx="150" ry="16" fill="#00000018"/>
<ellipse cx="700" cy="590" rx="150" ry="16" fill="#00000018"/>
{figure(300, hair="#3a2416", hair_long="shaggy", scar=True, beard=False, cloak="#1c1512", tunic="#4a3628", tabard="#2a1e16",
        belt="#141010", pants="#3a302a", boots="#0f0c0a", saber="#ff2a2a", saber_side="left", brow_angle=5)}
{figure(700, hair="#a8582a", hair_long=False, scar=False, beard=True, cloak="#a67c52", tunic="#efe3c6", tabard="#d8c59c",
        belt="#7a5230", pants="#e3d4b0", boots="#5a3c22", saber="#2a8cff", saber_side="right", brow_angle=-1)}
{label(300, "Neural AI", "(reasoning LLMs)", "#ff7a7a" if SUB else "#c81e1e")}
{label(700, "Symbolic AI", "(SAT / SMT solvers)", "#7cc0ff" if SUB else "#1660c8")}
</svg>
'''
open(sys.argv[1], "w").write(svg)
