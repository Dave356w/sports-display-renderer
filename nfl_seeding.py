"""NFL playoff seeding from completed games, using the league's tiebreakers.

Input is the game list produced by ``render_nfl.fetch_games``. Seeds are "if the
season ended today": only completed regular-season games count.

Tiebreakers follow the NFL's published order through net points. The last two
steps (net touchdowns, coin toss) cannot be derived from scores, so a tie that
survives everything else falls back to alphabetical order.
https://www.nfl.com/standings/tie-breaking-procedures
"""
from __future__ import annotations

DIVISIONS = {
    "NFC": {
        "EAST": ("DAL", "NYG", "PHI", "WAS"),
        "NORTH": ("CHI", "DET", "GB", "MIN"),
        "SOUTH": ("ATL", "CAR", "NO", "TB"),
        "WEST": ("ARI", "LAR", "SEA", "SF"),
    },
    "AFC": {
        "EAST": ("BUF", "MIA", "NE", "NYJ"),
        "NORTH": ("BAL", "CIN", "CLE", "PIT"),
        "SOUTH": ("HOU", "IND", "JAX", "TEN"),
        "WEST": ("DEN", "KC", "LAC", "LV"),
    },
}
DIVISION_OF = {club: (conf, name) for conf, divisions in DIVISIONS.items()
               for name, clubs in divisions.items() for club in clubs}
MIN_COMMON_GAMES = 4  # wild-card ties only


class Season:
    """Completed regular-season results, indexed by club."""

    def __init__(self, games: list[dict]):
        # club -> [(opponent, points for, points against)]
        self.results: dict[str, list[tuple[str, int, int]]] = {c: [] for c in DIVISION_OF}
        for g in games:
            if g["game_type"] != "REG" or not g["played"]:
                continue
            self.results[g["home"]].append((g["away"], g["home_score"], g["away_score"]))
            self.results[g["away"]].append((g["home"], g["away_score"], g["home_score"]))
        self._conf_rank = {
            club: rank for conf in DIVISIONS
            for club, rank in self._combined_rank(
                [c for c in DIVISION_OF if DIVISION_OF[c][0] == conf]).items()
        }
        self._league_rank = self._combined_rank(list(DIVISION_OF))

    def record(self, club: str, opponents=None) -> tuple[int, int, int]:
        games = [(pf, pa) for opp, pf, pa in self.results[club]
                 if opponents is None or opp in opponents]
        return (sum(pf > pa for pf, pa in games), sum(pf < pa for pf, pa in games),
                sum(pf == pa for pf, pa in games))

    def pct(self, club: str, opponents=None) -> float | None:
        return _pct(self.record(club, opponents))

    def conference_record(self, club: str) -> tuple[int, int, int]:
        return self.record(club, _conference(club))

    def net_points(self, club: str, opponents=None) -> int:
        return sum(pf - pa for opp, pf, pa in self.results[club]
                   if opponents is None or opp in opponents)

    def strength(self, club: str, *, victories: bool) -> float:
        """Combined winning percentage of opponents (beaten, or all played)."""
        totals = [0, 0, 0]
        for opp, pf, pa in self.results[club]:
            if not victories or pf > pa:
                totals = [a + b for a, b in zip(totals, self.record(opp))]
        return _pct(totals) or 0.0

    def common_opponents(self, clubs: list[str]) -> set[str]:
        return set.intersection(*({opp for opp, _, _ in self.results[c]} for c in clubs))

    def _combined_rank(self, clubs: list[str]) -> dict[str, int]:
        """Rank in points scored plus rank in points allowed; lower is better."""
        scored = {c: sum(pf for _, pf, _ in self.results[c]) for c in clubs}
        allowed = {c: sum(pa for _, _, pa in self.results[c]) for c in clubs}
        return {c: sum(v > scored[c] for v in scored.values())
                + sum(v < allowed[c] for v in allowed.values()) for c in clubs}

    # -- tiebreakers -------------------------------------------------------
    # A step maps each tied club to a score (higher is better), or is None when
    # the rules say it does not apply to this group.

    def _head_to_head(self, clubs):
        scores = {c: self.pct(c, clubs) for c in clubs}
        return None if None in scores.values() else scores

    def _sweep(self, clubs):
        """Wild-card head-to-head: three or more clubs need a clean sweep."""
        if len(clubs) == 2:
            return self._head_to_head(clubs)
        scores = {}
        for club in clubs:
            pcts = {self.pct(club, (other,)) for other in clubs if other != club}
            scores[club] = 1 if pcts == {1.0} else -1 if pcts == {0.0} else 0
        return scores

    def _common(self, clubs, minimum=1):
        shared = self.common_opponents(clubs)
        if any(sum(self.record(c, shared)) < minimum for c in clubs):
            return None
        return {c: self.pct(c, shared) for c in clubs}

    def _steps(self, clubs, division: bool):
        def each(score):
            return {c: score(c) for c in clubs}

        def conference():
            return each(lambda c: self.pct(c, _conference(c)) or 0.0)

        if division:
            yield self._head_to_head(clubs)
            yield each(lambda c: self.pct(c, _division(c)) or 0.0)
            yield self._common(clubs)
            yield conference()
        else:
            yield self._sweep(clubs)
            yield conference()
            yield self._common(clubs, MIN_COMMON_GAMES)
        yield each(lambda c: self.strength(c, victories=True))
        yield each(lambda c: self.strength(c, victories=False))
        yield each(lambda c: -self._conf_rank[c])
        yield each(lambda c: -self._league_rank[c])
        if division:
            shared = self.common_opponents(clubs)
            yield each(lambda c: self.net_points(c, shared))
        else:
            yield each(lambda c: self.net_points(c, _conference(c)))
        yield each(self.net_points)

    def _best(self, clubs: list[str], division: bool) -> str:
        """The single club that wins a tie among `clubs`."""
        if len(clubs) == 1:
            return clubs[0]
        if not division:
            # Only the top club of each division enters a wild-card tiebreaker.
            by_division: dict[tuple, list[str]] = {}
            for club in clubs:
                by_division.setdefault(DIVISION_OF[club], []).append(club)
            if len(by_division) == 1:
                return self._best(clubs, True)
            clubs = [self._best(group, True) for group in by_division.values()]
        for scores in self._steps(clubs, division):
            if scores is None:
                continue
            top = max(scores.values())
            survivors = [c for c in clubs if scores[c] == top]
            if len(survivors) < len(clubs):
                # Whoever is left starts over from the first step.
                return self._best(survivors, division)
        return min(clubs)

    def rank(self, clubs, division: bool) -> list[str]:
        """`clubs` best to worst, breaking ties one place at a time."""
        remaining, ordered = list(clubs), []
        while remaining:
            top = max(self.pct(c) or 0.0 for c in remaining)
            tied = [c for c in remaining if (self.pct(c) or 0.0) == top]
            ordered.append(self._best(tied, division))
            remaining.remove(ordered[-1])
        return ordered


def division_decided(games: list[dict], clubs) -> bool:
    """True once one club's record cannot be caught, or the season is over.

    Judged on records alone, so a division won on a tiebreaker counts as decided
    only when the regular season ends.
    """
    points = dict.fromkeys(clubs, 0.0)
    remaining = dict.fromkeys(clubs, 0)
    for g in games:
        if g["game_type"] != "REG":
            continue
        for club, pf, pa in ((g["home"], g["home_score"], g["away_score"]),
                             (g["away"], g["away_score"], g["home_score"])):
            if club not in points:
                continue
            if not g["played"]:
                remaining[club] += 1
            else:
                points[club] += 1 if pf > pa else 0.5 if pf == pa else 0
    if not any(points.values()):
        return False
    if regular_season_over(games):
        return True
    leader = max(points, key=points.get)
    return all(points[leader] > points[c] + remaining[c] for c in clubs if c != leader)


def regular_season_over(games: list[dict]) -> bool:
    regular = [g["played"] for g in games if g["game_type"] == "REG"]
    return bool(regular) and all(regular)


def _pct(record) -> float | None:
    wins, losses, ties = record
    played = wins + losses + ties
    return (wins + 0.5 * ties) / played if played else None


def _division(club: str) -> tuple[str, ...]:
    conf, name = DIVISION_OF[club]
    return DIVISIONS[conf][name]


def _conference(club: str) -> set[str]:
    return {c for clubs in DIVISIONS[DIVISION_OF[club][0]].values() for c in clubs}


def seed_conference(season: Season, conference: str = "NFC") -> list[str]:
    """All 16 clubs in seed order: four division winners, then everyone else."""
    divisions = DIVISIONS[conference].values()
    winners = [season.rank(clubs, division=True)[0] for clubs in divisions]
    others = [c for clubs in divisions for c in clubs if c not in winners]
    return season.rank(winners, division=False) + season.rank(others, division=False)
