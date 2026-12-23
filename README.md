# Sports Display Renderer

Renderer for the 7.3-inch reTerminal E1002 e-paper sports collectible display.

The repository contains independent MLB and NFL renderers. Both output the panel's native 480x800 portrait pixel grid. The NFL renderer draws text and rules directly at device resolution; the MLB renderer retains its original master/downsample pipeline.

## MLB — NL West

`render.py` composites the existing NL West pennant artwork onto the MLB master and overlays the current date plus live W-L / GB standings from MLB StatsAPI.

![NL West Standings](https://raw.githubusercontent.com/Dave356w/sports-display-renderer/main/public/mlb_nl_west.png)

```bash
pip install -r requirements.txt
python render.py
```

Output: `public/mlb_nl_west.png`

## NFL — NFC West

`render_nfl.py` composites the NFC West pennant artwork in `assets/nfl/` onto the white-background NFC West master, then overlays:

- current Pacific date
- live NFC West W-L record
- division record
- games behind the division leader
- the current week's unique NFC West matchups, each showing its Pacific kickoff time until the game is final and its score afterwards

Schedule and result data come from [nflverse's `games.csv`](https://github.com/nflverse/nfldata), a keyless static file served off GitHub — no API key, quota, or user-agent gate. Standings are computed from completed regular-season games rather than read from a standings feed. The NFL renderer scales the artwork first, then draws solid black text and pixel-aligned rules at the final 480x800 resolution. The original This Week section retains its artwork, single-row game columns, colors, and live schedule/result behavior.

Clubs tied on winning percentage are ordered by a fixed NFC West fallback, not the NFL's full tiebreaker sequence.

Artwork lives in `assets/nfl/`: `background.png` (971x1619 master) plus one 2172x724 illustrated pennant per club (`SF.png`, `SEA.png`, `LAR.png`, `ARI.png`). The original masthead and illustrated pennants are retained. `text-only-pennants.png` is a separate generated concept sheet with oversized team lettering and no small illustrations; the renderer crops its four regions at runtime.

### E1002 artwork treatment

- Exact 480x800 portrait RGB PNG; standings text is drawn at native resolution without dithering. 
- Updated artwork uses six nominal encoding colors: black, white, red, green, blue, yellow. These are not measured physical ink colors. Dark team blues/reds are mapped by hue so a nearest-RGB conversion does not erase the pennants into black.
- White background, solid black numbers, 1–2px rules and a 12px outer margin.
- Long/tied standings records fit their own column without overlapping. Footer type is at least 12px where it fits, because smaller digits fill in on the panel.
- The styled text-only pennants are the default at `public/nfl_nfc_west.png`, so existing display configurations use the new artwork. `public/nfl_nfc_west_text.png` holds the same standings image. The original illustrated assets remain available in `assets/nfl/`.

Display the PNG at 1:1 resolution. In the device/content software, avoid additional smoothing, resizing, or dithering where configurable. If firmware expects a landscape 800x480 buffer, rotate the portrait image by 90 degrees without resampling rather than stretching it. Actual contrast and colors still need a check on the physical screen.

Hardware reference: [Seeed E1002 specifications](https://wiki.seeedstudio.com/getting_started_with_reterminal_e1002/).

![NFC West Standings](https://raw.githubusercontent.com/Dave356w/sports-display-renderer/main/public/nfl_nfc_west_text.png)

```bash
pip install -r requirements.txt
python render_nfl.py
```

Deterministic 2026 Week 1 layout sample (fixed date, not live results):

```bash
NFL_SAMPLE=1 python render_nfl.py
```

Outputs: `public/nfl_nfc_west.png` and `public/nfl_nfc_west_text.png`

### NFC playoff picture

`render_nfl_playoffs.py` renders a companion board in the same style: the seven NFC seeds if the season ended today, with division winners above the red rule and wild cards below, plus the Wild Card games those seeds would produce and the next two clubs still alive.

![NFC Playoff Picture](https://raw.githubusercontent.com/Dave356w/sports-display-renderer/main/public/nfl_nfc_playoffs.png)

```bash
python render_nfl_playoffs.py
```

Outputs:
- `public/nfl_nfc_playoffs.png`: original pennant playoff board, preserved.
- `public/nfl_nfc_playoffs_ticket.png`: retro admission-ticket playoff board (red ticket border, team-color ribbons, perforated cutoff, projected matchups).
- `public/nfl_nfc_west.png`: switches to the ticket board once the NFC West is decided.

- `public/nfl_nfc_west.png` is the address the display polls. It shows the standings until one club's record cannot be caught (or the regular season ends), then the retro admission-ticket playoff board, and returns to the standings when the next season's schedule is published. `public/nfl_nfc_west_text.png` always shows the standings.
- Seeds are computed in `nfl_seeding.py` from the same nflverse results, using the NFL's division and wild-card tiebreakers through net points. Net touchdowns and the coin toss are not derivable from scores; a tie that reaches them falls back to alphabetical order.
- The CLINCH column (`BYE`, `DIV`, `IN`) comes from ESPN's standings feed. If that feed fails, the column shows dashes and the seeds are unaffected.
- If the results feed fails, the previous image is kept.
- After the regular season the columns become WC / DIV / CONF / SB results, clubs still playing move above the red rule, and the footer follows the current round through the Super Bowl. Finished rounds stay in the footer for 18 hours after their last kickoff.
- Pennant colors follow how Spectra 6 inks print: only white and yellow read as light, so touching inks are always one light and one dark. Dark borders get a white inner line; yellow borders get a black outer edge.
- Pennants are drawn at runtime for all 16 clubs in `assets/nfl/Graduate-Regular.ttf` (SIL Open Font License, see `Graduate-OFL.txt`).

### NFC West page

`https://dave356w.github.io/sports-display-renderer/nfl.html`

### Automation

- `.github/workflows/render.yml` — MLB render every 6 hours.
- `.github/workflows/render_nfl.yml` — NFC West and NFC playoff renders every 30 minutes and on manual dispatch; it only commits when the generated PNG changes.

## Matchup site + grading ledger

The daily MLB matchup page, grading ledger, and vs-market scoreboard live in [mlb-matchup-site](https://github.com/Dave356w/mlb-matchup-site).

## License

The code in this repository is released under the [MIT License](LICENSE).

Team artwork is intended for personal, non-commercial use only. MLB and NFL team names, marks, and related trademarks belong to their respective clubs and leagues.
