"""Seeding rules and device-output gates for the NFC playoff board."""
import itertools
import unittest
from datetime import datetime, timedelta
from unittest import mock

import render_nfl as nfl
import render_nfl_playoffs as playoffs
from nfl_seeding import DIVISIONS, Season, division_decided, seed_conference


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


class DivisionDecidedTests(unittest.TestCase):
    WEST = DIVISIONS["NFC"]["WEST"]

    def test_needs_a_lead_larger_than_the_games_left(self):
        pending = dict(game("SEA", "DAL", None, None), played=False)
        won = [game("SF", "ARI", 20, 10)]
        self.assertFalse(division_decided([pending], self.WEST))
        self.assertFalse(division_decided(won + [pending], self.WEST))  # SEA can tie
        self.assertTrue(division_decided(won * 2 + [pending], self.WEST))


class BracketTests(unittest.TestCase):
    SEEDS = ["SF", "CHI", "NYG", "CAR", "DET", "MIN", "SEA"]
    START = datetime(2027, 1, 16, 13, tzinfo=nfl.DISPLAY_TZ)

    def played(self, kind, away, away_score, home_score, home, day=0):
        return dict(game(home, away, home_score, away_score, kind),
                    dt=self.START + timedelta(days=day))

    def wild_card(self):
        return [self.played("WC", "SEA", 20, 10, "CHI"),
                self.played("WC", "MIN", 10, 20, "NYG"),
                self.played("WC", "DET", 10, 20, "CAR")]

    def test_reseeds_after_an_upset(self):
        state = playoffs.bracket(self.SEEDS, self.wild_card(), self.START + timedelta(days=2))
        self.assertEqual(state["title"], "DIVISIONAL")
        self.assertEqual(state["cells"], [("SEA @ SF", "TBD"), ("CAR @ NYG", "TBD")])
        self.assertEqual(state["alive"], ["SF", "NYG", "CAR", "SEA"])
        self.assertEqual(state["results"]["SF"], ["BYE"])

    def test_finished_round_lingers(self):
        state = playoffs.bracket(self.SEEDS, self.wild_card(), self.START + timedelta(hours=5))
        self.assertEqual(state["title"], "WILD CARD")
        self.assertEqual(state["cells"][0], ("SEA @ CHI", "FINAL 20-10"))

    def test_through_the_super_bowl_in_panel_colors(self):
        games = self.wild_card() + [
            self.played("DIV", "SEA", 10, 20, "SF", 7), self.played("DIV", "CAR", 10, 20, "NYG", 7),
            self.played("CON", "NYG", 10, 20, "SF", 14)]
        now = self.START + timedelta(days=16)
        self.assertEqual(playoffs.bracket(self.SEEDS, games, now)["cells"], [("SF vs AFC", "TBD")])
        games.append(self.played("SB", "SF", 20, 10, "BUF", 28))
        now = self.START + timedelta(days=30)
        state = playoffs.bracket(self.SEEDS, games, now)
        self.assertEqual(state["results"]["SF"], ["BYE", "W", "W", "W"])
        self.assertEqual(state["cells"], [("SF vs BUF", "FINAL 20-10")])
        rows = [dict(seed=i, abbr=c) for i, c in enumerate(self.SEEDS, 1)]
        img = playoffs.render(rows, None, now, state)
        self.assertLessEqual(set(img.getdata()), set(nfl.PANEL_COLORS))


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

    def test_touching_pennant_inks_contrast_on_the_real_panel(self):
        # Photographed 7.3" Spectra 6 patches, from the epaper-dithering package.
        measured = {nfl.BLACK: (26, 13, 35), nfl.WHITE: (185, 202, 205),
                    nfl.YELLOW: (202, 184, 0), nfl.RED: (121, 9, 0),
                    nfl.BLUE: (0, 69, 139), nfl.GREEN: (40, 82, 57)}

        def luminance(ink):
            r, g, b = ((v / 255) ** 2.2 for v in measured[ink])
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        for abbr, (_, field, piping, letters) in playoffs.PENNANTS.items():
            bands = [ink for _, ink in playoffs.border_bands(piping, field)]
            stack = [nfl.WHITE, *bands, field, letters]  # paper to lettering
            for a, b in zip(stack, stack[1:]):
                light, dark = sorted((luminance(a), luminance(b)), reverse=True)
                with self.subTest(club=abbr, inks=(a, b)):
                    self.assertGreater((light + 0.05) / (dark + 0.05), 3)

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
