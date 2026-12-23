"""Render the NFC playoff picture for the 7.3-inch E1002 e-paper display.

Companion to ``render_nfl.py``: same masthead, pennant rows, footer box and
six-ink native 480x800 output, showing the seven NFC seeds "if the season ended
today" and the Wild Card games they would produce. Once the regular season
ends the same rows track each club's result by round, through the Super Bowl.

``public/nfl_nfc_west.png`` is the address the display polls. ``render_nfl.py``
writes the standings there first; from the moment the NFC West is decided this
script replaces it with the retro admission-ticket playoff board. A new season's schedule undoes that.

Records and seeds come from the same nflverse ``games.csv`` as the division
board (see ``nfl_seeding.py``). Clinch marks come from ESPN's standings feed and
are optional: if that feed fails, the column shows dashes.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

import render_nfl as nfl
import render_nfl_ticket as ticket
from nfl_seeding import (DIVISION_OF, DIVISIONS, Season, division_decided,
                         regular_season_over, seed_conference)
from render_nfl import BLACK, BLUE, GREEN, RED, WHITE, YELLOW

OUT = nfl.ROOT / "public" / "nfl_nfc_playoffs.png"
ESPN_STANDINGS = "https://site.api.espn.com/apis/v2/sports/football/nfl/standings"
ESPN_ALIASES = {"WSH": "WAS"}
# ESPN's clincher codes -> the label in the CLINCH column.
CLINCH_LABELS = {"*": "BYE", "z": "DIV", "y": "IN", "x": "IN"}
ELIMINATED = "e"

CORNER_WIDTH = 170  # right of the footer's centre rule
SEEDS = 7
DIVISION_WINNERS = 4
WILD_CARD_GAMES = ((7, 2), (6, 3), (5, 4))  # away seed, home seed
LAST_REGULAR_WEEK = 18
# nflverse game_type, column header, footer title
ROUNDS = (("WC", "WC", "WILD CARD"), ("DIV", "DIV", "DIVISIONAL"),
          ("CON", "CONF", "NFC TITLE"), ("SB", "SB", "SUPER BOWL"))
# How long a finished round's scores stay in the footer, from its last kickoff.
RESULTS_LINGER = timedelta(hours=18)

# Final device pixels.
ROW_TOP, ROW_HEIGHT = 185, 66
SEED_X = 42
PENNANT_X = 60
PENNANT_SIZE = (180, 62)
EDGE_CURVE = 0.82  # below 1 bows the edges outward, giving the last letters room
# On Spectra 6 only white and yellow read as light; black, red, blue and green
# all print dark. Inks that touch must therefore be one light and one dark, or
# the edge between them disappears.
LIGHT_INKS = (WHITE, YELLOW)
# Border bands in device pixels, measured vertically so they hold to the tip.
PIPING, KEYLINE = 2.5, 1.25
LETTER_GAP = 1.75  # field kept clear between the border and the lettering
STAT_X = (296, 364, 425)  # W-L, CONF, CLINCH
STAT_WIDTHS = (60, 52, 52)  # leaves a clear gap between two tied records
ROUND_X = (285, 334, 383, 431)
ROUND_WIDTH = 46

# Block lettering that matches the division board's pennants (SIL OFL 1.1).
FONT_BLOCK = nfl.ASSETS / "Graduate-Regular.ttf"
# name, field, piping, lettering
PENNANTS = {
    "ARI": ("CARDINALS", RED, BLACK, WHITE),
    "ATL": ("FALCONS", BLACK, RED, WHITE),
    "CAR": ("PANTHERS", BLACK, BLUE, WHITE),
    "CHI": ("BEARS", BLACK, RED, WHITE),
    "DAL": ("COWBOYS", WHITE, BLUE, BLUE),
    "DET": ("LIONS", BLUE, BLACK, WHITE),
    "GB": ("PACKERS", GREEN, YELLOW, YELLOW),
    "LAR": ("RAMS", BLUE, YELLOW, YELLOW),
    "MIN": ("VIKINGS", BLUE, YELLOW, WHITE),
    "NO": ("SAINTS", BLACK, YELLOW, YELLOW),
    "NYG": ("GIANTS", BLUE, RED, WHITE),
    "PHI": ("EAGLES", GREEN, BLACK, WHITE),
    "SEA": ("SEAHAWKS", BLUE, GREEN, WHITE),
    "SF": ("49ERS", RED, YELLOW, WHITE),
    "TB": ("BUCCANEERS", WHITE, RED, RED),
    "WAS": ("COMMANDERS", RED, YELLOW, YELLOW),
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


def border_bands(piping, field) -> list[tuple[float, tuple]]:
    """(thickness, ink) from the outside in, alternating light and dark."""
    if piping in LIGHT_INKS:
        return [(KEYLINE, BLACK), (PIPING, piping)]  # edge it against the paper
    if field in LIGHT_INKS:
        return [(PIPING, piping)]
    return [(PIPING, piping), (KEYLINE, WHITE)]


def make_pennant(abbr: str) -> Image.Image:
    """A club pennant in the division board's style: piped, tapered lettering."""
    name, field, piping, ink = PENNANTS[abbr]
    scale = 8
    width, height = (n * scale for n in PENNANT_SIZE)
    art = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(art)

    def half_height(x):
        return height / 2 * (1 - x / width) ** EDGE_CURVE

    def flag(inset, color):
        """The flag shrunk by `inset` device pixels on every side."""
        inset = round(inset * scale)
        for x in range(inset, width):
            half = half_height(x) - inset
            if half > 0:
                draw.line((x, height / 2 - half, x, height / 2 + half), fill=color)

    border = 0
    for thickness, band in border_bands(piping, field):
        flag(border, band)
        border += thickness
    flag(border, field)

    # Lettering tapers with the flag; short names stay short of the full run.
    text_width = min(0.68, 0.133 * len(name) + 0.04) * width
    size = (round(text_width), height)
    left = 8 * scale

    def edges(t):
        available = half_height(left + t * text_width)
        half = min(available * 0.80, available - (border + LETTER_GAP) * scale)
        return height / 2 - half, height / 2 + half

    letters = warp_columns(block_text(name, 200, 0.018), size, edges)
    letters = letters.point(lambda v: 255 if v >= 128 else 0)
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


def bracket(seeds: list[str], games: list[dict], now: datetime) -> dict:
    """Postseason state for the seven NFC `seeds`, best first.

    Pairings follow from the seeds and results (the top seed left always hosts
    the lowest), so a round is shown before nflverse lists its games; the feed
    then supplies kickoff times and scores.
    """
    listed = {(g["game_type"], frozenset((g["home"], g["away"]))): g for g in games}
    results: dict[str, list[str]] = {club: [] for club in seeds}
    results[seeds[0]].append("BYE")
    alive = list(seeds)
    title, cells = "", []
    for index, (kind, _, round_title) in enumerate(ROUNDS):
        if kind == "SB":
            # The AFC side is only known from the feed.
            final = next((g for g in games if g["game_type"] == "SB"
                          and alive[0] in (g["home"], g["away"])), None)
            pairs = [(final["away"], final["home"])] if final else [(alive[0], "AFC")]
        else:
            field = alive[1:] if kind == "WC" else alive
            pairs = [(field[-1 - i], field[i]) for i in range(len(field) // 2)]
        played = [listed.get((kind, frozenset(pair))) for pair in pairs]
        started = [g["dt"] for g in played if g]
        previous_done = index == 0 or now >= shown_until
        if previous_done:
            title = round_title
            cells = [_playoff_cell(pair, g) for pair, g in zip(pairs, played)]
        for pair, g in zip(pairs, played):
            if not (g and g["played"]):
                continue
            home_won = g["home_score"] > g["away_score"]
            winner = g["home"] if home_won else g["away"]
            for club in pair:
                if club in results:
                    results[club].append("W" if club == winner else "L")
                    if club != winner:
                        alive.remove(club)
        if not all(g and g["played"] for g in played):
            break
        shown_until = max(started) + RESULTS_LINGER
    return {"results": results, "alive": alive, "title": title, "cells": cells}


def _playoff_cell(pair: tuple[str, str], game: dict | None) -> tuple[str, str]:
    if game is None:
        return f"{pair[0]} @ {pair[1]}" if pair[1] != "AFC" else f"{pair[0]} vs AFC", "TBD"
    separator = "vs" if game["game_type"] == "SB" else "@"
    status = (f"FINAL {game['away_score']}-{game['home_score']}" if game["played"]
              else nfl.time_label(game["dt"]))
    return f"{game['away']} {separator} {game['home']}", status


def render(rows: list[dict], week: int | None, now: datetime,
           postseason: dict | None = None) -> Image.Image:
    """The seeding board, or the round-by-round board when given a `bracket`."""
    img = Image.new("RGB", nfl.DEVICE_OUTPUT_SIZE, WHITE)
    draw = ImageDraw.Draw(img)
    draw_masthead(img)
    date = now.strftime("%B %-d, %Y").upper()
    nfl.draw_crisp_text(img, (nfl.DATE_X, nfl.DATE_Y), date,
                        nfl.fitted_font(date, nfl.FONT_SERIF, 20, 420))
    if postseason:
        # Clubs still playing sit above the red rule, both groups in seed order.
        rows = sorted(rows[:SEEDS], key=lambda r: r["abbr"] not in postseason["alive"])
        split = len(postseason["alive"])
        headers = zip(ROUND_X, (header for _, header, _ in ROUNDS))
    else:
        split = DIVISION_WINNERS
        headers = zip(STAT_X, ("W-L", "CONF", "CLINCH"))
    for x, label in headers:
        nfl.draw_crisp_text(img, (x, 171), label, nfl.load_font(nfl.FONT_HEAVY, 14))
    draw.line((26, 184, 454, 184), fill=BLACK, width=2)

    for slot, row in enumerate(rows[:SEEDS]):
        top = ROW_TOP + slot * ROW_HEIGHT
        cy = top + ROW_HEIGHT // 2
        nfl.draw_crisp_text(img, (SEED_X, cy), str(row["seed"]),
                            nfl.load_font(nfl.FONT_SERIF, 30))
        img.paste(make_pennant(row["abbr"]), (PENNANT_X, cy - PENNANT_SIZE[1] // 2))
        if postseason:
            for x, result in zip(ROUND_X, postseason["results"][row["abbr"]]):
                nfl.draw_crisp_text(img, (x, cy), result, nfl.fitted_font(
                    result, nfl.FONT_HEAVY, 18 if result == "BYE" else 24, ROUND_WIDTH, 13))
        else:
            for x, width, key, size in zip(STAT_X, STAT_WIDTHS, ("wl", "conf", "clinch"),
                                           (24, 20, 18)):
                nfl.draw_crisp_text(img, (x, cy), row[key], nfl.fitted_font(
                    row[key], nfl.FONT_HEAVY, size, width, 13))
        if slot + 1 == split and split < SEEDS:
            # Division winners above, wild cards below.
            draw.rectangle((26, top + ROW_HEIGHT - 1, 454, top + ROW_HEIGHT + 1), fill=RED)
        elif slot + 1 < SEEDS:
            draw.line((26, top + ROW_HEIGHT, 454, top + ROW_HEIGHT), fill=BLACK, width=1)

    if postseason:
        nfl.draw_footer(img, postseason["title"], "POSTSEASON", postseason["cells"], "TBD")
        nfl.draw_frame(img)
        return img

    by_seed = {row["seed"]: row["abbr"] for row in rows}
    cells = [(f"{by_seed[away]} @ {by_seed[home]}", f"{away} @ {home}")
             for away, home in WILD_CARD_GAMES]
    nfl.draw_footer(img, "WILD CARD", f"WEEK {week or '—'}", cells, "TBD")
    hunt = [row for row in rows[SEEDS:] if not row["eliminated"]][:2]
    if hunt:
        # Name one club rather than shrink the line when long records crowd it.
        font = nfl.load_font(nfl.FONT_BOLD, nfl.CORNER_SIZE)
        text = "NEXT: " + ", ".join(f"{row['abbr']} {row['wl']}" for row in hunt)
        if font.getlength(text) > CORNER_WIDTH:
            text = f"NEXT: {hunt[0]['abbr']} {hunt[0]['wl']}"
        nfl.draw_crisp_text(img, (449, 775), text, font, anchor="rm")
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
    postseason = None
    if regular_season_over(games):
        postseason = bracket([row["abbr"] for row in rows[:SEEDS]], games, now)
        print(f"  {postseason['title']}: {postseason['cells']}")
    image = render(rows, week, now, postseason)
    ticket_image = ticket.render(rows, week, now, postseason)
    outputs = [(OUT, image), (ticket.OUT, ticket_image)]
    if division_decided(games, DIVISIONS["NFC"]["WEST"]):
        outputs.append((nfl.OUT, ticket_image))  # the address the display polls
    for path, board in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        board.save(path, format="PNG", optimize=True)
        print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
