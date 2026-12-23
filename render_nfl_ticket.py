"""Native six-ink retro admission-ticket skin for the NFC playoff board.

Uses the same rows and postseason state as render_nfl_playoffs, without
duplicating any data acquisition or seeding logic.
"""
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


def condensed(img, box, text, ink=BLACK, stroke=1):
    """Draw a tightly fitted varsity mask, then threshold to one solid ink."""
    l, t, r, b = box
    font = ImageFont.truetype(GRADUATE, 120)
    bounds = font.getbbox(text, stroke_width=stroke)
    mask = Image.new("L", (bounds[2]-bounds[0], bounds[3]-bounds[1]), 0)
    ImageDraw.Draw(mask).text((-bounds[0], -bounds[1]), text, font=font,
                              fill=255, stroke_width=stroke)
    mask = mask.crop(mask.getbbox())
    mask = mask.resize((r-l, b-t), Image.Resampling.LANCZOS)
    img.paste(ink, (l, t), mask.point(lambda v: 255 if v >= 128 else 0))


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
    ticket_border(d, (14, 14, 465, 785), step=31, radius=5)
    for x in (26, 33, 440, 447):
        d.line((x, 38, x, 99), fill=RED, width=2)
    condensed(img, (46, 36, 434, 101), "NFC PLAYOFFS", stroke=3)
    d.line((80, 111, 400, 111), fill=RED, width=2)
    label(img, 240, 132, now.strftime("%B %d, %Y").upper(), 20, 345,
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
        for y in (top+1, bottom-1):
            d.ellipse((24, y-4, 34, y+4), fill=WHITE, outline=BLACK)
        label(img, 47, cy, str(row["seed"]), 28, 28, font=nfl.FONT_SERIF)
        name, ink = RIBBONS[row["abbr"]]
        d.polygon([(72, top+4), (ribbon_right, top+4),
                   (ribbon_right-22, cy), (ribbon_right, bottom-4),
                   (72, bottom-4)], fill=ink, outline=BLACK)
        text_width = min(ribbon_right-105, max(74, len(name)*18))
        condensed(img, (80, cy-17, 80+text_width, cy+17), name,
                  BLACK if ink == YELLOW else WHITE, stroke=2)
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
    ticket_border(d, (29, 646, 450, 751), step=28, radius=4, sides=True)
    label(img, 240, 666, footer_title, 23, 380, ink=RED, font=nfl.FONT_SERIF)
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
