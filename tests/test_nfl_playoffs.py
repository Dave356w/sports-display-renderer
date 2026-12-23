"""Seeding rules and device-output gates for the NFC playoff board."""
import itertools
import unittest
from datetime import datetime
from unittest import mock

import render_nfl as nfl
import render_nfl_playoffs as playoffs
from nfl_seeding import DIVISIONS, Season, seed_conference


def game(home, away, home_score, away_score, game_type="REG"):
    return {"game_type": game_type, "home": home, "away": away, "played": True,
            "home_score": home_score, "away_score": away_score}


class SeedingTests(unittest.TestCase):
    def test_division_winner_outranks_better_wild_card(self):
        games = [game("SF", "ARI", 20, 10), game("SF", "SEA", 20, 10),
                 game("SEA", "ARI", 20, 10), game("SEA", "LAR", 20, 10),
                 game("CAR", "NO", 20, 10), game("ATL", "CAR", 20, 10),
                 game("NO", "ATL", 20, 10)]
        order = seed_conference(Season(games))
        south = next(c for c in order if c in DIVISIONS["NFC"]["SOUTH"])
        self.assertLess(order.index(south), 4)       # .500 champion
        self.assertGreaterEqual(order.index("SEA"), 4)  # .667 runner-up

    def test_head_to_head_beats_point_differential(self):
        games = [game("CHI", "DET", 21, 20), game("DET", "MIN", 50, 0),
                 game("GB", "CHI", 40, 0)]
        ranked = Season(games).rank(("CHI", "DET"), division=True)
        self.assertEqual(ranked, ["CHI", "DET"])

    def test_wild_card_head_to_head_needs_a_sweep_with_three_clubs(self):
        games = [game("DET", "SEA", 20, 10), game("DET", "WAS", 20, 10)]
        season = Season(games)
        self.assertEqual(season._sweep(["DET", "SEA", "WAS"]), {"DET": 1, "SEA": 0, "WAS": 0})

    def test_postseason_and_unplayed_games_do_not_count(self):
        pending = dict(game("SF", "SEA", None, None), played=False)
        season = Season([game("SF", "SEA", 20, 10, "WC"), pending])
        self.assertEqual(season.record("SF"), (0, 0, 0))

    def test_empty_season_still_seeds_every_club_once(self):
        order = seed_conference(Season([]))
        self.assertEqual(len(set(order)), 16)


class PlayoffDisplayTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 9, 30, 12, tzinfo=nfl.DISPLAY_TZ)
        self.rows = playoffs.playoff_rows([], {})

    def test_every_club_pennant_is_panel_colored_and_fits(self):
        clubs = set(itertools.chain(*DIVISIONS["NFC"].values()))
        self.assertEqual(set(playoffs.PENNANTS), clubs)
        for abbr in clubs:
            pennant = playoffs.make_pennant(abbr)
            self.assertEqual(pennant.size, playoffs.PENNANT_SIZE)
            self.assertLessEqual(set(pennant.getdata()), set(nfl.PANEL_COLORS))
        self.assertLessEqual(playoffs.PENNANT_X + playoffs.PENNANT_SIZE[0],
                             playoffs.STAT_X[0] - playoffs.STAT_WIDTHS[0] // 2)

    def test_native_palette_with_widest_records(self):
        for row in self.rows:
            row.update(wl="10-6-1", conf="10-1-1", clinch="BYE")
        img = playoffs.render(self.rows, 18, self.now)
        self.assertEqual(img.size, (480, 800))
        self.assertLessEqual(set(img.getdata()), set(nfl.PANEL_COLORS))
        self.assertEqual(set(img.crop((0, 0, 480, 12)).getdata()), {nfl.WHITE})

    def test_clinch_codes(self):
        rows = {r["abbr"]: r for r in playoffs.playoff_rows(
            [], {"SF": "*", "CAR": "z", "DET": "y", "ARI": "e"})}
        self.assertEqual([rows[c]["clinch"] for c in ("SF", "CAR", "DET", "ARI", "SEA")],
                         ["BYE", "DIV", "IN", "—", "—"])
        self.assertTrue(rows["ARI"]["eliminated"])

    def test_failed_fetch_keeps_previous_image(self):
        with mock.patch.object(nfl, "fetch_games", side_effect=OSError("down")), \
                mock.patch.object(playoffs, "render") as render:
            self.assertEqual(playoffs.main(), 0)
        render.assert_not_called()


if __name__ == "__main__":
    unittest.main()
