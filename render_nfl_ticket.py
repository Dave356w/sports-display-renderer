"""Native six-ink retro admission-ticket skin for the NFC playoff board.

Uses the same rows and postseason state as render_nfl_playoffs, without
duplicating any data acquisition or seeding logic.
"""
from math import cos, sin, pi

from PIL import Image, ImageDraw, ImageFont

import render_nfl as nfl
from render_nfl import BLACK, BLUE, GREEN, RED, WHITE, YELLOW

OUT = nfl.ROOT / "public" / "nfl_nfc_playoffs_ticket.png"
GRADUATE = str(nfl.ASSETS / "Graduate-Regular.ttf")
RIBBONS = {
    "ARI": ("CARDINALS", RED), "ATL": ("FALCONS", BLACK),
    "CAR": ("PANTHERS", BLACK), "CHI": ("BEARS", BLACK),
    "DAL": ("COWBOYS", BLUE), "DET": ("LIONS", BLUE),
    "GB": ("PACKERS", GREEN), "LAR": ("RAMS", BLUE),
    "MIN": ("VIKINGS", YELLOW), "NO": ("SAINTS", BLACK),
    "NYG": ("GIANTS", BLUE), "PHI": ("EAGLES", GREEN),
    "SEA": ("SEAHAWKS", GREEN), "SF": ("49ERS", RED),
    "TB": ("BUCCANEERS", RED), "WAS": ("COMMANDERS", RED),
}
WILD_CARD_GAMES = ((7, 2), (6, 3), (5, 4))


def label(img, x, y, value, size, width, *, ink=BLACK, font=nfl.FONT_BOLD,
          minimum=12, anchor="mm"):
    nfl.draw_crisp_text(img, (x, y), value,
                        nfl.fitted_font(value, font, size, width, minimum),
                        fill=ink, anchor=anchor)


def condensed(img, box, text, ink=BLACK, stroke=1, *, fit=False, arch=0):
    """Draw a tightly fitted varsity mask, then threshold to one solid ink."""
    l, t, r, b = box
    font = ImageFont.truetype(GRADUATE, 120)
    # Separate glyph masks prevent bold strokes from fusing on narrow rows.
    pieces = []
    for char in text:
        if char == " ":
            pieces.append(Image.new("L", (25, 120), 0))
            continue
        bounds = font.getbbox(char, stroke_width=stroke)
        piece = Image.new("L", (bounds[2]-bounds[0], 160), 0)
        ImageDraw.Draw(piece).text((-bounds[0], 10), char, font=font,
                                   fill=255, stroke_width=stroke)
        pieces.append(piece)
    gap = 6
    mask = Image.new("L", (sum(p.width for p in pieces)+gap*(len(pieces)-1), 160), 0)
    x = 0
    for piece in pieces:
        mask.paste(piece, (x, 0))
        x += piece.width + gap
    mask = mask.crop(mask.getbbox())
    h = b-t-arch
    w = min(r-l, round(mask.width*h/mask.height)) if fit else r-l
    mask = mask.resize((w, h), Image.Resampling.LANCZOS)
    if arch:
        curved = Image.new("L", (w, h+arch), 0)
        for x in range(w):
            y = round(arch*((2*x/max(1,w-1))-1)**2)
            curved.paste(mask.crop((x, 0, x+1, h)), (x,y))
        mask = curved
    img.paste(ink, (l, t), mask.point(lambda v: 255 if v >= 128 else 0))


def star(draw, x, y, radius, ink=RED):
    points = [(round(x+cos(-pi/2+i*pi/5)*radius*(1 if i%2==0 else .43)),
               round(y+sin(-pi/2+i*pi/5)*radius*(1 if i%2==0 else .43)))
              for i in range(10)]
    draw.polygon(points, fill=ink)


def dashed(draw, y, x1, x2, ink=RED):
    for x in range(x1, x2, 13):
        draw.line((x, y, min(x+7, x2), y), fill=ink, width=2)


def ticket_border(draw, box, ink=RED, step=30, radius=5, sides=False):
    l, t, r, b = box
    draw.rectangle(box, outline=ink, width=2)
    for x in range(l+step, r-radius, step):
        draw.ellipse((x-radius, t-radius, x+radius, t+radius), fill=WHITE,
                     outline=ink, width=2)
        draw.rectangle((x-radius, t-radius, x+radius, t-1), fill=WHITE)
        draw.ellipse((x-radius, b-radius, x+radius, b+radius), fill=WHITE,
                     outline=ink, width=2)
        draw.rectangle((x-radius, b+1, x+radius, b+radius), fill=WHITE)
    if sides:
        for y in range(t+step, b-radius, step):
            for x in (l, r):
                draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                             fill=WHITE, outline=ink, width=2)
                if x == l:
                    draw.rectangle((x-radius, y-radius, x-1, y+radius), fill=WHITE)
                else:
                    draw.rectangle((x+1, y-radius, x+radius, y+radius), fill=WHITE)


def render(rows, week, now, postseason=None):
    img = Image.new("RGB", nfl.DEVICE_OUTPUT_SIZE, WHITE)
    d = ImageDraw.Draw(img)
    ticket_border(d, (14, 14, 465, 785), step=32, radius=8)
    for x in (27, 33, 39, 440, 446, 452):
        d.line((x, 49, x, 104), fill=RED, width=2)
    condensed(img, (48, 31, 432, 104), "NFC PLAYOFFS", stroke=5, arch=7)
    # Fine curved underline follows the old admission-ticket masthead.
    d.line([(100, 115), (150, 109), (195, 106), (240, 105),
            (285, 106), (330, 109), (380, 115)], fill=RED, width=3)
    star(d, 77, 132, 8)
    star(d, 403, 132, 8)
    label(img, 240, 132, now.strftime("%B %d, %Y").upper(), 21, 300,
          font=nfl.FONT_SERIF)
    dashed(d, 151, 30, 450, BLACK)

    if postseason:
        visible = sorted(rows[:7], key=lambda row: row["abbr"] not in postseason["alive"])
        split = len(postseason["alive"])
        xs, widths = (286, 335, 384, 433), (45, 45, 45, 39)
        headers = ("WC", "DIV", "CONF", "SB")
        ribbon_right = 257
    else:
        visible, split = rows[:7], 4
        xs, widths = (298, 365, 428), (64, 59, 52)
        headers = ("W-L-T", "CONF", "CLINCH")
        ribbon_right = 260
    for x, width, header in zip(xs, widths, headers):
        label(img, x, 166, header, 14, width)

    for slot, row in enumerate(visible):
        top = 179 + 64*slot + (8 if 0 < split < 7 and slot >= split else 0)
        bottom, cy = top+57, top+28
        # Black perforated seed stub and a colored admission-ticket ribbon.
        d.rectangle((29, top, 65, bottom), outline=BLACK, width=2)
        # Inward semicircular perforations, rather than detached circular holes.
        for y in (top+9, bottom-9):
            d.ellipse((23, y-6, 35, y+6), fill=WHITE, outline=BLACK, width=2)
            d.rectangle((23, y-6, 28, y+6), fill=WHITE)
        label(img, 47, cy, str(row["seed"]), 30, 29, font=nfl.FONT_HEAVY)
        name, ink = RIBBONS[row["abbr"]]
        d.polygon([(72, top+4), (ribbon_right, top+4),
                   (ribbon_right-22, cy), (ribbon_right, bottom-4),
                   (72, bottom-4)], fill=ink, outline=BLACK)
        # Bold slab-style varsity letters, preserving their natural proportions
        # until the longest club names need horizontal compression.
        condensed(img, (80, cy-16, ribbon_right-25, cy+16), name,
                  BLACK if ink == YELLOW else WHITE, stroke=4, fit=True)
        values = postseason["results"][row["abbr"]] if postseason else (
            row["wl"], row["conf"], row["clinch"])
        for i,(x,width,value) in enumerate(zip(xs, widths, values)):
            label(img, x, cy, value, 23 if i == 0 else 19, width, minimum=12)
        if slot+1 == split and 0 < split < 7:
            dashed(d, bottom+7, 29, 450)
        elif slot < len(visible)-1:
            d.line((72, bottom+3, 450, bottom+3), fill=BLACK, width=1)

    by_seed = {row["seed"]: row["abbr"] for row in rows}
    if postseason:
        footer_title, cells = postseason["title"], postseason["cells"]
        bottom_left, hunt = "POSTSEASON", ""
    else:
        footer_title = "PROJECTED WILD CARD"
        cells = [(f"{by_seed[a]} @ {by_seed[h]}", f"{a} @ {h}")
                 for a,h in WILD_CARD_GAMES]
        bottom_left = f"WEEK {week or '—'}"
        # Keep only the next two contenders; fit or fall back to one.
        contenders = [r for r in rows[7:] if not r["eliminated"]][:2]
        hunt = "  ".join(f"{r['abbr']} {r['wl']}" for r in contenders)
    ticket_border(d, (29, 647, 450, 751), step=30, radius=6, sides=True)
    star(d, 51, 667, 7)
    star(d, 428, 667, 7)
    label(img, 240, 667, footer_title, 23, 345, ink=RED,
          font="/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf")
    d.line((47, 683, 433, 683), fill=RED, width=2)
    count = max(1, len(cells))
    for i, (name, status) in enumerate(cells):
        left, right = 39+402*i/count, 39+402*(i+1)/count
        cx, width = round((left+right)/2), int(right-left)-8
        if i:
            d.line((int(left), 692, int(left), 736), fill=BLACK)
        label(img, cx, 704, name, 19, width, minimum=10)
        label(img, cx, 728, status, 15, width, minimum=10)
    label(img, 32, 768, bottom_left, 13, 125, anchor="lm")
    if hunt:
        label(img, 447, 768, "IN THE HUNT: "+hunt, 13, 300,
              minimum=10, anchor="rm")
    return img
