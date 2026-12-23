"""Render the NFC playoff picture for the 7.3-inch E1002 e-paper display.

Companion to ``render_nfl.py``: same masthead, pennant rows, footer box and
six-ink native 480x800 output, showing the seven NFC seeds "if the season ended
today" and the Wild Card games they would produce.

Records and seeds come from the same nflverse ``games.csv`` as the division
board (see ``nfl_seeding.py``). Clinch marks come from ESPN's standings feed and
are optional: if that feed fails, the column shows dashes.
"""
from __future__ import annotations

import sys
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

import render_nfl as nfl
from nfl_seeding import DIVISION_OF, Season, seed_conference
from render_nfl import BLACK, BLUE, GREEN, RED, WHITE, YELLOW

OUT = nfl.ROOT / "public" / "nfl_nfc_playoffs.png"
ESPN_STANDINGS = "https://site.api.espn.com/apis/v2/sports/football/nfl/standings"
ESPN_ALIASES = {"WSH": "WAS"}
# ESPN's clincher codes -> the label in the CLINCH column.
CLINCH_LABELS = {"*": "BYE", "z": "DIV", "y": "IN", "x": "IN"}
ELIMINATED = "e"

SEEDS = 7
DIVISION_WINNERS = 4
WILD_CARD_GAMES = ((7, 2), (6, 3), (5, 4))  # away seed, home seed
LAST_REGULAR_WEEK = 18

# Final device pixels.
ROW_TOP, ROW_HEIGHT = 185, 66
SEED_X = 42
PENNANT_X = 60
PENNANT_SIZE = (200, 58)
STAT_X = (296, 364, 425)  # W-L, CONF, CLINCH
STAT_WIDTHS = (68, 60, 52)

# Block lettering that matches the division board's pennants (SIL OFL 1.1).
FONT_BLOCK = nfl.ASSETS / "Graduate-Regular.ttf"
# name, field, piping, lettering, drop shadow
PENNANTS = {
    "ARI": ("CARDINALS", RED, BLACK, WHITE, None),
    "ATL": ("FALCONS", BLACK, RED, RED, None),
    "CAR": ("PANTHERS", BLACK, BLUE, WHITE, None),
    "CHI": ("BEARS", BLACK, RED, WHITE, None),
    "DAL": ("COWBOYS", WHITE, BLUE, BLUE, None),
    "DET": ("LIONS", BLUE, BLACK, WHITE, None),
    "GB": ("PACKERS", GREEN, YELLOW, YELLOW, BLACK),
    "LAR": ("RAMS", BLUE, YELLOW, YELLOW, None),
    "MIN": ("VIKINGS", BLUE, YELLOW, WHITE, None),
    "NO": ("SAINTS", BLACK, YELLOW, YELLOW, None),
    "NYG": ("GIANTS", BLUE, RED, WHITE, None),
    "PHI": ("EAGLES", GREEN, BLACK, WHITE, BLACK),
    "SEA": ("SEAHAWKS", BLUE, GREEN, WHITE, None),
    "SF": ("49ERS", RED, YELLOW, WHITE, BLACK),
    "TB": ("BUCCANEERS", WHITE, RED, RED, None),
    "WAS": ("COMMANDERS", RED, YELLOW, YELLOW, None),
}


def block_text(text: str, height: int, stroke: float) -> Image.Image:
    """`text` as a tightly cropped mask of heavy varsity capitals."""
    font = ImageFont.truetype(str(FONT_BLOCK), height)
    width = round(height * stroke)
    gap = round(height * 0.05)
    mask = Image.new("L", (height * (len(text) + 2), height * 2), 0)
    draw = ImageDraw.Draw(mask)
    x = height // 2
    for letter in text:
        draw.text((x, height // 4), letter, font=font, fill=255, stroke_width=width)
        x += round(font.getlength(letter)) + width + gap
    return mask.crop(mask.getbbox())


def warp_columns(mask: Image.Image, size: tuple[int, int], edges) -> Image.Image:
    """Stretch each column of `mask` between the (top, bottom) `edges(t)` gives.

    `t` runs 0 to 1 from left to right across the output.
    """
    width, height = size
    flat = mask.resize((width, mask.height), Image.Resampling.LANCZOS)
    out = Image.new("L", size, 0)
    for x in range(width):
        top, bottom = edges(x / max(1, width - 1))
        top, bottom = round(top), round(bottom)
        column = flat.crop((x, 0, x + 1, mask.height))
        out.paste(column.resize((1, bottom - top), Image.Resampling.BOX), (x, top))
    return out


def make_pennant(abbr: str) -> Image.Image:
    """A club pennant in the division board's style: piped, tapered lettering."""
    name, field, piping, ink, shadow = PENNANTS[abbr]
    scale = 8
    width, height = (n * scale for n in PENNANT_SIZE)
    art = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(art)

    def triangle(inset_x, inset_y, tip, color):
        draw.polygon([(inset_x, inset_y), (width - 1 - tip, height // 2),
                      (inset_x, height - 1 - inset_y)], fill=color)

    triangle(0, 0, 0, piping)
    pipe = 3 * scale
    triangle(pipe, round(pipe * 1.2), pipe * 4, field)

    # Lettering tapers with the flag; short names stay short of the full run.
    text_width = min(0.64, 0.12 * len(name) + 0.04) * width
    size = (round(text_width), height)
    left = 7 * scale

    def edges(t):
        available = height * (1 - (left + t * text_width) / width)
        half = (available * 0.80 - pipe * 0.5) / 2
        return height / 2 - half, height / 2 + half

    letters = warp_columns(block_text(name, 200, 0.018), size, edges)
    letters = letters.point(lambda v: 255 if v >= 128 else 0)
    if shadow is not None:
        art.paste(shadow, (left + scale, scale), letters)
    art.paste(ink, (left, 0), letters)
    # One mask per ink, decided by coverage, so no blended colours can appear.
    return _snap(art, PENNANT_SIZE)


def _snap(art: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Downsample flat-ink art, giving each pixel its majority ink."""
    source = art.load()
    out = Image.new("RGB", size)
    sx, sy = art.width // size[0], art.height // size[1]
    for y in range(size[1]):
        for x in range(size[0]):
            counts: dict[tuple, int] = {}
            for dy in range(0, sy, 2):
                for dx in range(0, sx, 2):
                    color = source[x * sx + dx, y * sy + dy]
                    counts[color] = counts.get(color, 0) + 1
            out.putpixel((x, y), max(counts, key=counts.get))
    return out


def draw_masthead(img: Image.Image) -> None:
    """"NFC PLAYOFFS" arched over the division board's red swoosh and stars."""
    with Image.open(nfl.ASSETS / "background.png") as master:
        art = master.convert("RGB").resize(nfl.DEVICE_OUTPUT_SIZE, Image.Resampling.BOX)
    region = (32, 90, 448, 127)
    art = nfl.panel_artwork(art.crop(region), title=True)
    reds = Image.new("L", art.size)
    reds.putdata([255 if color == RED else 0 for color in art.getdata()])
    img.paste(RED, region[:2], reds)

    left, top, width, height, scale = 50, 24, 380, 90, 4

    def edges(t):
        return 0, scale * (68 + 17 * (2 * t - 1) ** 2)

    title = warp_columns(block_text("NFC PLAYOFFS", 240, 0.05),
                         (width * scale, height * scale), edges)
    title = title.resize((width, height), Image.Resampling.BOX)
    img.paste(BLACK, (left, top), title.point(lambda v: 255 if v >= 128 else 0))


def fetch_clinches(season: int) -> dict[str, str]:
    """Club -> ESPN clincher code, for clubs that have one."""
    response = nfl.http_session().get(ESPN_STANDINGS, params={"season": season}, timeout=30)
    response.raise_for_status()
    clinches = {}
    for conference in response.json()["children"]:
        for entry in conference["standings"]["entries"]:
            abbr = entry["team"]["abbreviation"]
            for stat in entry["stats"]:
                if stat.get("name") == "clincher" and stat.get("displayValue"):
                    clinches[ESPN_ALIASES.get(abbr, abbr)] = stat["displayValue"]
    return clinches


def playoff_rows(games: list[dict], clinches: dict[str, str]) -> list[dict]:
    """All 16 NFC clubs in seed order with their display strings."""
    season = Season(games)
    return [{
        "seed": seed,
        "abbr": abbr,
        "wl": nfl._record(*season.record(abbr)),
        "conf": nfl._record(*season.conference_record(abbr)),
        "clinch": CLINCH_LABELS.get(clinches.get(abbr, ""), "—"),
        "eliminated": clinches.get(abbr) == ELIMINATED,
    } for seed, abbr in enumerate(seed_conference(season, "NFC"), start=1)]


def render(rows: list[dict], week: int | None, now: datetime) -> Image.Image:
    img = Image.new("RGB", nfl.DEVICE_OUTPUT_SIZE, WHITE)
    draw = ImageDraw.Draw(img)
    draw_masthead(img)
    date = now.strftime("%B %-d, %Y").upper()
    nfl.draw_crisp_text(img, (nfl.DATE_X, nfl.DATE_Y), date,
                        nfl.fitted_font(date, nfl.FONT_SERIF, 20, 420))
    for x, label in zip(STAT_X, ("W-L", "CONF", "CLINCH")):
        nfl.draw_crisp_text(img, (x, 171), label, nfl.load_font(nfl.FONT_HEAVY, 14))
    draw.line((26, 184, 454, 184), fill=BLACK, width=2)

    for slot, row in enumerate(rows[:SEEDS]):
        top = ROW_TOP + slot * ROW_HEIGHT
        cy = top + ROW_HEIGHT // 2
        nfl.draw_crisp_text(img, (SEED_X, cy), str(row["seed"]),
                            nfl.load_font(nfl.FONT_SERIF, 30))
        img.paste(make_pennant(row["abbr"]), (PENNANT_X, cy - PENNANT_SIZE[1] // 2))
        for x, width, key, size in zip(STAT_X, STAT_WIDTHS, ("wl", "conf", "clinch"),
                                       (24, 20, 18)):
            nfl.draw_crisp_text(img, (x, cy), row[key],
                                nfl.fitted_font(row[key], nfl.FONT_HEAVY, size, width, 13))
        if slot + 1 == DIVISION_WINNERS:
            # Division winners above, wild cards below.
            draw.rectangle((26, top + ROW_HEIGHT - 1, 454, top + ROW_HEIGHT + 1), fill=RED)
        elif slot + 1 < SEEDS:
            draw.line((26, top + ROW_HEIGHT, 454, top + ROW_HEIGHT), fill=BLACK, width=1)

    by_seed = {row["seed"]: row["abbr"] for row in rows}
    cells = [(f"{by_seed[away]} @ {by_seed[home]}", f"{away} @ {home}")
             for away, home in WILD_CARD_GAMES]
    nfl.draw_footer(img, "WILD CARD", week, cells)
    hunt = [row for row in rows[SEEDS:] if not row["eliminated"]][:2]
    if hunt:
        text = "NEXT: " + ", ".join(f"{row['abbr']} {row['wl']}" for row in hunt)
        nfl.draw_crisp_text(img, (449, 775), text,
                            nfl.fitted_font(text, nfl.FONT_BOLD, 9, 168, 8), anchor="rm")
    nfl.draw_frame(img)
    return img


def main() -> int:
    now = datetime.now(nfl.DISPLAY_TZ)
    season = nfl.season_for(now)
    try:
        games = nfl.fetch_games(season)
    except Exception as exc:
        games = []
        print(f"WARNING: nflverse fetch failed: {exc}")
    if not games:
        # A blank or alphabetical playoff picture is worse than an old one.
        print("No games available; keeping the previous playoff image.")
        return 0
    try:
        clinches = fetch_clinches(season)
    except Exception as exc:
        print(f"WARNING: ESPN clinch marks unavailable: {exc}")
        clinches = {}

    rows = playoff_rows(games, clinches)
    week = nfl.current_week(games, now)
    if week is not None:
        week = min(week, LAST_REGULAR_WEEK)
    print(f"NFC playoff picture {now:%Y-%m-%d %H:%M %Z} — week {week or '—'}")
    for row in rows:
        print(f"  {row['seed']:2d} {row['abbr']:3s} {DIVISION_OF[row['abbr']][1]:5s} "
              f"{row['wl']:6s} CONF {row['conf']:6s} "
              f"{'OUT' if row['eliminated'] else row['clinch']}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    render(rows, week, now).save(OUT, format="PNG", optimize=True)
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
