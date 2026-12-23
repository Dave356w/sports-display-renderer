import unittest
from datetime import datetime

import render_nfl as nfl
import render_nfl_ticket as ticket


def rows(clubs):
    return [dict(seed=i+1, abbr=club, wl="10-5-2", conf="7-3-2",
                 clinch="DIV" if i == 0 else "—", eliminated=False)
            for i, club in enumerate(clubs)]


class TicketTests(unittest.TestCase):
    now = datetime(2026, 12, 22, tzinfo=nfl.DISPLAY_TZ)

    def check_image(self, img):
        self.assertEqual(img.size, (480, 800))
        self.assertEqual(img.mode, "RGB")
        self.assertTrue(set(img.getdata()) <= set(nfl.PANEL_COLORS))

    def test_all_nfc_teams_and_tied_records(self):
        clubs = list(ticket.RIBBONS)
        for start in (0, 7, 9):
            board = ticket.render(rows(clubs[start:start+7] + clubs[:2]),
                                  17, self.now)
            self.check_image(board)

    def test_postseason_rounds_and_cutoff(self):
        clubs = list(ticket.RIBBONS)[:7]
        seed_rows = rows(clubs)
        status = {club: ["BYE" if i == 0 else "W", "W", "L"]
                  for i, club in enumerate(clubs)}
        for alive, title, cells in [
            (clubs, "WILD CARD", [("ARI @ ATL", "FINAL 35-21")]*3),
            (clubs[:4], "DIVISIONAL", [("CAR @ CHI", "SUN 3:30 PM")]*2),
            (clubs[:2], "NFC TITLE", [("CAR @ CHI", "TBD")]),
            (clubs[:1], "SUPER BOWL", [("ARI vs AFC", "TBD")]),
            ([], "SUPER BOWL", [("ARI vs AFC", "FINAL 21-35")]),
        ]:
            self.check_image(ticket.render(seed_rows, 18, self.now,
                dict(alive=alive, title=title, cells=cells, results=status)))

if __name__ == "__main__":
    unittest.main()
