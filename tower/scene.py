"""Draws the tower, the wall and the lanterns for the page. Only decoration: no score is worked out here.

Every stone is placed on a round wall and gets its own shade: cold moonlight from the right, warm firelight from the top.
The dice are fixed, so the same tower comes out every time.
"""
import math
import random

MID = 210                       # the middle of the tower, in the drawing's own units
EYE = 700                       # how high the viewer's eye is. Rows of stone far above it curve more
TOP = 250                       # the platform that carries the fire
MOON = math.radians(62)
LEVELS = [292, 330, 370, 410, 450, 490, 530, 570, 610, 650, 690, 730]


COLD, WARM = (0.88, 0.90, 1.10), (1.34, 0.84, 0.50)


def shade(turn, y, tone, near=1.0):
    """The colour of one stone, from where it sits on the round wall. One brightness and one warmth per stone, both in
    steps, so stones differ in light and never in hue."""
    moon = 0.125 * max(0.0, math.cos(turn - MOON)) ** 1.6
    fire = 0.36 * math.exp(-max(0.0, y - TOP) / 74) * (0.30 + 0.70 * math.cos(turn)) * near
    bright = round((0.082 + moon + fire) * tone * 44) / 44
    warm = round(5 * fire / (fire + moon + 0.05)) / 5
    return "#" + "".join(f"{min(255, round(255 * bright * (c + (w - c) * warm))):02x}" for c, w in zip(COLD, WARM))


def ring(turn, y, radius):
    """A point on the round wall, seen from below."""
    lift = 26 * (EYE - y) / EYE
    return MID + radius * math.sin(turn), y - lift * math.cos(turn)


def stones(dice, top, bottom, rows, radius, across, near=1.0):
    """Rows of stone between two heights. Gives back the outlines, sorted by colour so the file stays small."""
    out = {}
    tall = (bottom - top) / rows
    for row in range(rows):
        y1, y2 = top + row * tall, top + (row + 1) * tall
        cuts = [-math.pi / 2]
        while cuts[-1] < math.pi / 2:
            cuts.append(cuts[-1] + math.pi / across * dice.uniform(0.75, 1.3))
        cuts = [c + (row % 2) * 0.09 for c in cuts[:-1]] + [math.pi / 2]
        cuts[0] = -math.pi / 2
        for a, b in zip(cuts, cuts[1:]):
            gap_x, gap_y = 0.011, 0.9
            a2, b2 = a + gap_x, b - gap_x
            if b2 <= a2:
                continue
            corners = [ring(a2, y1 + gap_y, radius(y1)), ring((a2 + b2) / 2, y1 + gap_y, radius(y1)), ring(b2, y1 + gap_y, radius(y1)),
                       ring(b2, y2 - gap_y, radius(y2)), ring((a2 + b2) / 2, y2 - gap_y, radius(y2)), ring(a2, y2 - gap_y, radius(y2))]
            colour = shade((a + b) / 2, (y1 + y2) / 2, dice.uniform(0.84, 1.16), near)
            out.setdefault(colour, []).append("M" + "L".join(f"{x:.0f} {y:.0f}" if tall > 30 else f"{x:.1f} {y:.1f}" for x, y in corners) + "Z")
    return "".join(f'<path fill="{colour}" d="{"".join(shapes)}"/>' for colour, shapes in out.items())


def band(top, bottom, radius_top, radius_bottom, steps=12):
    """The outline of a piece of round wall."""
    turns = [-math.pi / 2 + math.pi * n / steps for n in range(steps + 1)]
    points = [ring(t, top, radius_top) for t in turns] + [ring(t, bottom, radius_bottom) for t in reversed(turns)]
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"


def teeth(dice, y, height, radius, count, back=False):
    """The blocks along the top of the wall. Those at the back show between those in front."""
    out = ""
    for n in range(count):
        middle = -math.pi / 2 + math.pi * (n + 0.5) / count + (math.pi / count / 2 if back else 0)
        half = math.pi / count * 0.31
        a, b = middle - half, min(middle + half, math.pi / 2)
        lift = -1 if back else 1
        low, high = [], []
        for t in (a, (a + b) / 2, b):
            x, yy = ring(t, y, radius)
            yy = yy if lift == 1 else 2 * y - yy - 12
            low.append((x, yy))
            high.append((x, yy - height))
        points = high + low[::-1]
        colour = "#1c171b" if back else shade(middle, TOP - 8, dice.uniform(0.95, 1.12), 1.1)
        out += f'<path fill="{colour}" d="M' + "L".join(f"{x:.1f} {yy:.1f}" for x, yy in points) + 'Z"/>'
        if not back:                                                           # the light along the upper edge
            out += '<path fill="none" stroke="#ffb36b" stroke-opacity=".4" stroke-width="1.3" d="M' + "L".join(f"{x:.1f} {yy:.1f}" for x, yy in high) + '"/>'
    return out


def brackets(dice, top, bottom, inner, outer, count):
    """The stone brackets under the platform."""
    out = f'<path fill="#191317" d="{band(top, bottom, outer, inner)}"/>'
    for n in range(count):
        middle = -math.pi / 2 + math.pi * (n + 0.5) / count
        half = math.pi / count * 0.34
        points = [ring(middle - half, top, outer), ring(middle + half, top, outer), ring(middle + half, (top + bottom) / 2, outer * 0.97), ring(middle + half, bottom, inner), ring(middle - half, bottom, inner), ring(middle - half, (top + bottom) / 2, outer * 0.97)]
        out += f'<path fill="{shade(middle, top + 10, dice.uniform(0.9, 1.1), 0.75)}" d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + 'Z"/>'
    return out


def slit(turn, y, lit):
    x, yy = ring(turn, y, 100)
    wide = 7 * math.cos(turn)
    light = "#ffb14e" if lit else "#08070c"
    return (f'<path fill="#0a090e" d="M{x - wide - 3:.1f} {yy + 34:.1f}V{yy:.1f}Q{x:.1f} {yy - 14:.1f} {x + wide + 3:.1f} {yy:.1f}V{yy + 34:.1f}Z"/>'
            f'<path{" class=window" if lit else ""} fill="{light}" d="M{x - wide:.1f} {yy + 32:.1f}V{yy + 1:.1f}Q{x:.1f} {yy - 9:.1f} {x + wide:.1f} {yy + 1:.1f}V{yy + 32:.1f}Z"/>')


def tower():
    """The whole tower in two layers, so a moving fire fits between them: what is behind the flame, and what is in front.
    The still flame is in the first layer, for when nothing may move."""
    dice = random.Random(25)
    shaft = lambda y: 88 + 36 * (max(0.0, y - 292) / 438) ** 1.7
    body = "M" + "L".join(f"{MID + side * shaft(y):.1f} {y}" for side, some in ((-1, LEVELS), (1, LEVELS[::-1])) for y in some) + "Z"
    parapet = lambda y: 122
    head = '<svg class="{}" viewBox="0 0 420 720" aria-hidden="true" focusable="false">'
    behind = (head.format("tower") + '<defs><linearGradient id="warm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:rgb(var(--glow))" stop-opacity=".34"/><stop offset=".38" style="stop-color:rgb(var(--glow))" stop-opacity=".05"/><stop offset="1" style="stop-color:rgb(var(--glow))" stop-opacity="0"/></linearGradient></defs>'
              f'<path fill="#0b0a0f" d="{body}"/>{stones(dice, 292, 730, 21, shaft, 11)}'
              f'{slit(-0.28, 372, True)}{slit(0.42, 470, False)}{slit(-0.12, 566, True)}'
              f'{brackets(dice, 262, 298, 90, 121, 15)}'
              f'{teeth(dice, 226, 22, 116, 7, back=True)}'
              f'<path fill="#0b0a0f" d="{band(226, 266, 122, 122)}"/>{stones(dice, 227, 265, 2, parapet, 10, 1.15)}'
              f'<path class="firelight" fill="url(#warm)" d="{body}"/>'
              '<g fill="none" stroke="#17141b" stroke-width="5" stroke-linecap="round"><path stroke-width="9" d="M210 212V176"/><path d="M180 138Q184 176 210 178Q236 176 240 138"/></g>'
              '<g class="flame"><path d="M210 40C232 78 246 96 243 126C241 152 226 164 210 164C194 164 179 152 177 126C175 104 190 96 194 76C200 88 206 84 210 40Z"/>'
              '<path d="M211 82C222 104 230 114 228 134C226 150 219 158 210 158C201 158 193 149 193 134C193 120 203 114 211 82Z"/>'
              '<path d="M210 118C216 128 219 134 218 143C217 151 214 155 210 155C206 155 203 151 202 143C201 135 206 130 210 118Z"/></g></svg>')
    front = (head.format("tower front") + '<g fill="none" stroke="#241c20" stroke-width="4.5" stroke-linecap="round"><path d="M176 136H244M182 156Q210 163 238 156M193 138Q196 168 209 178M227 138Q224 168 211 178M210 138V178"/></g>'
             f'{teeth(dice, 228, 27, 122, 6)}</svg>')
    return behind, front


def sky():
    """Stars and two far ridges. The ridges keep their place at the bottom when the page gets wider or narrower."""
    dice = random.Random(4)
    stars = [f'<circle cx="{dice.uniform(0, 1600):.0f}" cy="{dice.uniform(0, 1) ** 1.5 * 400:.0f}" r="{dice.choice([0.6, 0.6, 0.8, 0.8, 1.1, 1.5])}" opacity="{dice.uniform(0.25, 0.8):.2f}"/>' for _ in range(110)]
    stars = "".join(f"<g>{''.join(stars[n::3])}</g>" for n in range(3))                # three groups, so they don't all twinkle together
    ridges = ""
    for colour, base, rough in (("#15151f", 400, 34), ("#0f0f17", 470, 26)):
        points, y = [], base
        for x in range(0, 1601, 50):
            y = min(base + 60, max(base - 70, y + dice.uniform(-rough, rough)))
            points.append(f"{x} {y:.0f}")
        ridges += f'<path fill="{colour}" d="M0 620L{"L".join(points)}L1600 620Z"/>'
    return f'<svg class="sky" viewBox="0 0 1600 600" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false"><g class="stars" fill="#cfd6ee">{stars}</g>{ridges}</svg>'


def picture(wide, tall, inside):
    """A drawing as a picture inside the style sheet."""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}" height="{tall}">{inside}</svg>'
    return "url(\"data:image/svg+xml," + svg.replace("#", "%23").replace('"', "'").replace("<", "%3C").replace(">", "%3E") + "\")"


def battlement():
    """The blocks along the top of the long wall. Repeats without a seam."""
    return picture(120, 30, '<path fill="#15141b" d="M0 0H72V30H0Z"/><path fill="#2a2932" d="M1 2H34V15H1ZM36 2H71V15H36ZM1 17H20V30H1ZM22 17H54V30H22ZM56 17H71V30H56Z"/><path fill="#4a4754" d="M0 0H72V1.500H0Z"/>')


def wall():
    """One piece of plain wall that repeats without a seam, as a picture inside the style sheet."""
    dice = random.Random(7)
    wide, tall, rows = 480, 128, 4
    out = f'<rect width="{wide}" height="{tall}" fill="#15141b"/>'
    for row in range(rows):
        y, edges, x = row * tall // rows, [], (row % 2) * 34
        while x < wide - 40:
            edges.append(x)
            x += dice.choice([56, 64, 72, 84])
        for n, start in enumerate(edges):
            end = edges[n + 1] if n + 1 < len(edges) else edges[0] + wide
            tone = dice.randint(0, 9)
            colour = f"#{34 + tone:02x}{33 + tone:02x}{42 + tone:02x}"
            for shift in ((0, -wide) if end > wide else (0,)):
                out += f'<rect x="{start + shift + 1}" y="{y + 1}" width="{end - start - 2}" height="{tall // rows - 2}" rx="2" fill="{colour}"/>'
    return picture(wide, tall, out)


def arch():
    """The opening in the wall that a lantern hangs in."""
    dice = random.Random(11)
    out, middle, foot = "", 55, 58

    def tone():
        n = dice.randint(0, 14)
        return f"#{58 + n:02x}{56 + n:02x}{67 + n:02x}"

    for n in range(9):
        a, b = math.pi * (1 + n / 9) + 0.022, math.pi * (1 + (n + 1) / 9) - 0.022
        far = 47 if n == 4 else 44
        points = [(middle + r * math.cos(t), foot + r * math.sin(t)) for r, t in ((31, a), (31, b), (far, b), (far, a))]
        out += f'<path fill="{tone()}" d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + 'Z"/>'
    for side in (-1, 1):
        for n in range(3):
            deep = 13 if n % 2 else 17
            x = middle - 31 - deep if side < 0 else middle + 31
            out += f'<rect x="{x}" y="{foot + 1 + n * 23}" width="{deep}" height="21.6" rx="1" fill="{tone()}"/>'
    return out


SYMBOLS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><defs>'
           '<radialGradient id="fade"><stop offset="0" stop-color="#fff" stop-opacity=".62"/><stop offset=".45" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
           '<mask id="soft"><circle cx="55" cy="80" r="52" fill="url(#fade)"/></mask>'
           '<clipPath id="hole"><path d="M24 127V58a31 31 0 0 1 62 0V127Z"/></clipPath></defs>'
           '<symbol id="arch" viewBox="0 0 110 128"><path fill="#09080d" d="M24 127V58a31 31 0 0 1 62 0V127Z"/>'
           '{arch}</symbol>'
           '<symbol id="lantern" viewBox="35 28 40 78"><path fill="none" stroke="#8a8492" stroke-width="1.6" stroke-dasharray="3 1.6" d="M55 28V46"/>'
           '<circle cx="55" cy="49" r="3.2" fill="none" stroke="#8a8492" stroke-width="1.8"/>'
           '<path fill="#8a8492" d="M55 51.500L69 61H41Z"/><path style="fill:var(--glass);stroke:var(--edge);stroke-dasharray:var(--dash,none)" stroke-width="2.2" stroke-linejoin="round" d="M42.500 62.500H67.500L70 97H40Z"/>'
           '<path fill="#8a8492" d="M38.500 98H71.500V102H38.500Z"/></symbol>'
           '{icons}</svg>')
ICONS = {"slipping": '<path d="M55 71V89M47.500 82L55 89.500L62.500 82"/>', "better": '<path d="M55 89.500V71.500M47.500 78.500L55 71L62.500 78.500"/>', "steady": '<path d="M47 80.500L53 87L64 73.500"/>',
         "watch": '<path d="M49.500 75.500A5.600 5.600 0 1 1 55 81.500V84M55 89V89.200"/>', "first": '<path d="M51 74.500L56 71V89.500"/>', "few": '<path d="M47.500 80.500V80.600M55 80.500V80.600M62.500 80.500V80.600"/>'}


PLACE = 'x="35" y="28" width="40" height="78"'


def symbols():
    icons = "".join(f'<symbol id="i-{name}" viewBox="35 28 40 78"><g fill="none" style="stroke:var(--mark)" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round">{shape}</g></symbol>' for name, shape in ICONS.items())
    return SYMBOLS.replace("{arch}", arch()).replace("{icons}", icons)


def lantern(light):
    """The small lamp beside an agent."""
    icon = f'<use href="#i-{light}" {PLACE}/>' if light in ICONS else ""
    return f'<svg class="lamp {light}" viewBox="35 28 40 78" aria-hidden="true" focusable="false"><use href="#lantern" {PLACE}/>{icon}</svg>'


def niche(light):
    """A lantern in its arch."""
    icon = f'<use href="#i-{light}" {PLACE}/>' if light in ICONS else ""
    return f'<svg class="lamp {light} big" viewBox="0 0 110 128" aria-hidden="true" focusable="false"><use href="#arch"/><g clip-path="url(#hole)"><rect class="shine" width="110" height="128" fill="currentColor" mask="url(#soft)"/></g><g class="hang"><g class="push"><use href="#lantern" {PLACE}/>{icon}</g></g></svg>'
