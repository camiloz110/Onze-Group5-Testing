#!/usr/bin/env python3

import argparse
import csv
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import traceback
from datetime import datetime
from pathlib import Path

RESULTS = []
TESTS = []


def run_py(script, cwd):
    """Run a Python script of the project in `cwd` with UTF-8 output.

    The Onze scripts print emoji; on Windows a captured stdout defaults to cp1252
    and crashes on them (UnicodeEncodeError), so force UTF-8 on both ends.
    """
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run([sys.executable, str(script)], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)



# --------------------------------------------------------------------------
# result bookkeeping
# --------------------------------------------------------------------------
def record(test_id, name, expected, actual, passed, note=""):
    RESULTS.append({"id": test_id, "name": name, "status": "PASS" if passed else "FAIL",
                    "expected": expected, "actual": actual, "note": note})


def record_status(test_id, name, status, expected="", actual="", note=""):
    RESULTS.append({"id": test_id, "name": name, "status": status,
                    "expected": expected, "actual": actual, "note": note})


def test(test_id, name):
    """Register a test function under its report ID so even a crash is reported by ID."""
    def deco(fn):
        fn.test_id, fn.test_name = test_id, name
        TESTS.append(fn)
        return fn
    return deco


# --------------------------------------------------------------------------
# workspace: a throw-away copy of the project + database
# --------------------------------------------------------------------------
class Workspace:
    def __init__(self, onze_dir, db_path, migrate):
        self.src = Path(onze_dir).resolve()
        if not (self.src / "gui_main.py").exists():
            sys.exit(f"gui_main.py not found in {self.src} - pass --onze-dir <Onze project root>")
        self.tmp = Path(tempfile.mkdtemp(prefix="onze_ct_lt_"))
        self.proj = self.tmp / "project"          # pristine copy of the code, used for imports
        self.ignore = shutil.ignore_patterns(".git", "__pycache__", "*.db", "*.pyc", "screenshots")
        shutil.copytree(self.src, self.proj, ignore=self.ignore)
        self.root = self.proj                     # per-test folder; replaced by fresh()
        self.runs = 0
        self.base = self.tmp / "base.db"
        self.opened = []
        self.schema_notes = []
        os.chdir(self.proj)               # the app opens "football_manager.db" relative to cwd
        sys.path.insert(0, str(self.proj))
        self._make_base(db_path, migrate)

    def _make_base(self, db_path, migrate):
        if db_path is None and (self.src / "football_manager.db").exists():
            db_path = self.src / "football_manager.db"
        if db_path:
            shutil.copy(db_path, self.base)
        else:
            build = self.tmp / "build"
            build.mkdir()
            for script in ("database/init_database.py", "database/updates/run_all_updates.py"):
                r = run_py(self.proj / script, build)
                if r.returncode != 0:
                    sys.exit(f"building the database failed ({script}):\n{r.stderr}")
            shutil.copy(build / "football_manager.db", self.base)
        conn = sqlite3.connect(self.base)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(match_stats)")]
        missing = [c for c in ("xG", "pass_accuracy") if c not in cols]
        if missing and migrate:
            for c in missing:
                conn.execute(f"ALTER TABLE match_stats ADD COLUMN {c} REAL DEFAULT 0")
            self.schema_notes.append(f"--migrate: added {missing} to match_stats in the working copy")
        elif missing:
            self.schema_notes.append(f"DEF-04 present: match_stats lacks {missing}; "
                                     "match saves will fail (use --migrate to add them to the copy)")
        # start every run from a database with no matches
        for t in ("match_events", "match_lineups", "match_stats", "matches", "suspensions"):
            conn.execute(f"DELETE FROM {t}")
        conn.commit()
        conn.close()

    def fresh(self):
        """Give the test its own project-shaped folder with an empty database copy.

        A separate folder per test means a crashed save (which can leave an open,
        locked connection behind) can never affect the next test.
        """
        self.close()
        self.runs += 1
        self.root = self.tmp / f"run{self.runs}"
        shutil.copytree(self.proj, self.root, ignore=self.ignore)
        shutil.copy(self.base, self.root / "football_manager.db")
        os.chdir(self.root)
        from simulation.season_manager import SeasonManager
        from simulation.match_simulator import MatchSimulator
        season, ms = SeasonManager(), MatchSimulator()
        self.opened += [season, ms]
        return season, ms

    def close(self):
        for o in self.opened:
            try:
                o.close()
            except Exception:
                pass
        self.opened = []

    def q(self, sql, params=()):
        conn = sqlite3.connect(self.root / "football_manager.db")
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def q1(self, sql, params=()):
        rows = self.q(sql, params)
        return rows[0][0] if rows else None

    def cleanup(self, keep):
        self.close()
        os.chdir(self.tmp.parent)
        if keep:
            print(f"\nWorking copy kept at {self.tmp}")
        else:
            shutil.rmtree(self.tmp, ignore_errors=True)


WS = None


def fixture_list(season):
    """[(round_number, home_id, away_id)] for the whole season."""
    return [(r + 1, h, a) for r, rnd in enumerate(season.fixtures) for h, a in rnd]


def orphan_counts(ws):
    return {t: ws.q1(f"SELECT COUNT(*) FROM {t} WHERE match_id NOT IN (SELECT id FROM matches)")
            for t in ("match_events", "match_stats", "match_lineups")}


# --------------------------------------------------------------------------
# CT - Calendar
# --------------------------------------------------------------------------
@test("CT-01", "Play round 1 (quick)")
def ct_01():
    season, ms = WS.fresh()
    season.initialize_season()
    for h, a in season.fixtures[0]:
        ms.simulate_match(h, a)
    p, info = season.get_season_progress(), season.get_round_info(1)
    flags = [m["played"] for m in info["matches"]]
    ok = p["played"] == 3 and p["total"] == 30 and p["current_round"] == 2 and all(flags)
    record("CT-01", "Play round 1 (quick)", "round 1 complete; progress 3/30; current round = 2",
           f"progress {p['played']}/{p['total']}; current round {p['current_round']}; round-1 played flags {flags}", ok)


@test("CT-02", "Request rounds 0 and -1")
def ct_02():
    season, _ = WS.fresh()
    season.initialize_season()
    got = [season.get_round_info(0), season.get_round_info(-1)]
    record("CT-02", "Request rounds 0 and -1", "both rejected (None)", f"{got}", all(g is None for g in got))


@test("CT-03", "Request round 5")
def ct_03():
    season, _ = WS.fresh()
    season.initialize_season()
    info = season.get_round_info(5)
    n = len(info["matches"]) if info else None
    record("CT-03", "Request round 5", "round 5 returns its 3 fixtures", f"{n} fixtures returned", n == 3)


@test("CT-04", "Request round 10 (last)")
def ct_04():
    season, _ = WS.fresh()
    season.initialize_season()
    r5 = [(m["home_id"], m["away_id"]) for m in season.get_round_info(5)["matches"]]
    info = season.get_round_info(10)
    r10 = [(m["home_id"], m["away_id"]) for m in info["matches"]] if info else None
    reversed_ok = r10 is not None and sorted(r10) == sorted((a, h) for h, a in r5)
    record("CT-04", "Request round 10 (last)",
           "3 fixtures; second half; same pairings as round 5 with home/away reversed",
           f"{len(r10) if r10 else None} fixtures; is_first_half={info['is_first_half'] if info else None}; "
           f"reversed vs round 5: {reversed_ok}",
           bool(info) and len(r10) == 3 and info["is_first_half"] is False and reversed_ok)


@test("CT-05", "Request round 11")
def ct_05():
    season, _ = WS.fresh()
    season.initialize_season()
    got = season.get_round_info(11)
    record("CT-05", "Request round 11", "rejected (None)", f"{got}", got is None)


@test("CT-06", "Season before any match")
def ct_06():
    season, _ = WS.fresh()
    season.initialize_season()
    p = season.get_season_progress()
    record("CT-06", "Season before any match", "0/30 played; round 1 current",
           f"{p['played']}/{p['total']}; current round {p['current_round']}",
           p["played"] == 0 and p["total"] == 30 and p["current_round"] == 1)


@test("CT-07", "Complete all 30 fixtures")
def ct_07():
    season, ms = WS.fresh()
    season.initialize_season()
    for _, h, a in fixture_list(season):
        ms.simulate_match(h, a)
    p = season.get_season_progress()
    rounds_full = [all(m["played"] for m in season.get_round_info(r)["matches"]) for r in range(1, 11)]
    ok = p["played"] == 30 and p["total"] == 30 and all(rounds_full)
    record("CT-07", "Complete all 30 fixtures", "30/30 and all 10 rounds fully played",
           f"{p['played']}/{p['total']}; rounds fully played: {sum(rounds_full)}/10; "
           f"current_round reported = {p['current_round']} (season has {p['total_rounds']} rounds)", ok,
           "The 'Temporada completada' message itself is GUI-only (see MANUAL).")


@test("CT-08", "Play ONE round-3 fixture before round 1")
def ct_08():
    """As worded in the report: ONE round-3 fixture is played before round 1."""
    season, ms = WS.fresh()
    season.initialize_season()
    _, h, a = [f for f in fixture_list(season) if f[0] == 3][0]
    ms.simulate_match(h, a)
    p = season.get_season_progress()
    record("CT-08", "Play ONE round-3 fixture before round 1",
           "round 1 still current; progress counts that fixture (1/30)",
           f"progress {p['played']}/{p['total']}; current round {p['current_round']}",
           p["current_round"] == 1 and p["played"] == 1,
           "Report text says progress/round advanced as if round 1 were complete; "
           "with one fixture the formula played // 3 + 1 does not do that - see CT-08b.")


@test("CT-08b", "Play ALL THREE round-3 fixtures before round 1")
def ct_08b():
    """A whole round (3 fixtures) of round 3 is played before round 1."""
    season, ms = WS.fresh()
    season.initialize_season()
    for h, a in season.fixtures[2]:
        ms.simulate_match(h, a)
    p = season.get_season_progress()
    r1 = [m["played"] for m in season.get_round_info(1)["matches"]]
    record("CT-08b", "Play ALL THREE round-3 fixtures before round 1",
           "round 1 (earliest incomplete round) still current",
           f"current round {p['current_round']}; round-1 played flags {r1}",
           p["current_round"] == 1 and not any(r1))


@test("CT-10", "Play a fixture in live mode")
def ct_10():
    from simulation.live_match import LiveMatchSimulator
    season, ms = WS.fresh()
    season.initialize_season()
    h, a = season.fixtures[0][0]
    sim = LiveMatchSimulator(ms, h, a)
    for minute in range(1, 91 + sim.stoppage_time):      # same loop as run_simulation, without sleeps
        sim.current_minute = minute
        sim.fire_events(minute)
    sim.save_match_to_db()
    m = [x for x in season.get_round_info(1)["matches"] if (x["home_id"], x["away_id"]) == (h, a)][0]
    saved = (sim.final_home_score, sim.final_away_score)
    record("CT-10", "Play a fixture in live mode",
           f"fixture shown as played with the live score {saved[0]}-{saved[1]}",
           f"played={m['played']}; calendar score {m['home_score']}-{m['away_score']}",
           m["played"] and (m["home_score"], m["away_score"]) == saved)


@test("CT-11", "Replay the same fixture twice")
def ct_11():
    season, ms = WS.fresh()
    season.initialize_season()
    h, a = season.fixtures[0][0]
    scores = [ms.simulate_match(h, a) for _ in range(2)]
    p = season.get_season_progress()
    record("CT-11", "Replay the same fixture twice", "fixture counted once (progress 1/30)",
           f"progress {p['played']}/{p['total']} after 2 plays "
           f"(scores {[(s['home_score'], s['away_score']) for s in scores]})", p["played"] == 1)


@test("CT-12", "Replay one fixture N times")
def ct_12(replays=30):
    season, ms = WS.fresh()
    season.initialize_season()
    h, a = season.fixtures[0][0]
    for _ in range(replays):
        ms.simulate_match(h, a)
    p = season.get_season_progress()
    distinct = WS.q1("SELECT COUNT(*) FROM (SELECT DISTINCT home_team_id, away_team_id FROM matches WHERE played = 1)")
    complete = p["played"] >= p["total"]
    record("CT-12", f"Replay one fixture {replays}x", "season NOT complete (1 distinct fixture of 30)",
           f"progress {p['played']}/{p['total']}; distinct fixtures played {distinct}; "
           f"app treats season as complete: {complete}", not complete)


@test("CT-13", "Save results, then open Modo Temporada")
def ct_13():
    season, ms = WS.fresh()
    season.initialize_season()
    for h, a in season.fixtures[0]:
        ms.simulate_match(h, a)
    before = WS.q1("SELECT COUNT(*) FROM matches WHERE played = 1")
    from simulation.season_manager import SeasonManager
    other = SeasonManager()                      # SeasonWindow.__init__ calls initialize_season()
    WS.opened.append(other)
    other.initialize_season()
    after = WS.q1("SELECT COUNT(*) FROM matches WHERE played = 1")
    record("CT-13", "Save results, then open Modo Temporada (initialize_season)",
           f"existing results kept ({before}), or a warning before deleting", f"{before} -> {after} played matches",
           after == before)


@test("CT-NEXT-1 (backend)", "Fixture list available to a new SeasonManager")
def ct_next_1():
    from simulation.season_manager import SeasonManager
    season, _ = WS.fresh()
    season.initialize_season()
    other = SeasonManager()                       # what any later window gets: a new instance
    WS.opened.append(other)
    got = other.get_round_info(1)
    record("CT-NEXT-1 (backend)", "Fixture list available to a new SeasonManager instance",
           "round 1 fixtures can be read (so Calendario can list upcoming matches)",
           f"get_round_info(1) on a new instance -> {None if got is None else 'fixtures'}; "
           f"fixtures held in memory: {len(other.fixtures)} rounds",
           got is not None,
           "Backend evidence for DEF-07 only. The Calendario screen itself is in the MANUAL list.")


@test("CT-NEXT-2", "Modo Temporada at round 1")
def ct_next_2():
    season, _ = WS.fresh()
    season.initialize_season()
    info = season.get_round_info(1)
    flags = [m["played"] for m in info["matches"]]
    record("CT-NEXT-2", "Modo Temporada at round 1", "3 round-1 fixtures, all pending",
           f"{len(flags)} fixtures; played flags {flags}", len(flags) == 3 and not any(flags))


# --------------------------------------------------------------------------
# LT - Last Result  (same queries/functions ResultWindow and show_last_match use)
# --------------------------------------------------------------------------
def last_match_id():
    # identical to FootballManagerGUI.show_last_match
    return WS.q1("SELECT id FROM matches WHERE played = 1 ORDER BY id DESC LIMIT 1")


def result_window_data(match_id):
    """Everything ResultWindow reads for one match."""
    d = {"errors": []}
    d["score"] = WS.q("""SELECT th.short_name, th.id, ta.short_name, ta.id, m.home_score, m.away_score
                         FROM matches m JOIN teams th ON m.home_team_id = th.id
                         JOIN teams ta ON m.away_team_id = ta.id WHERE m.id = ?""", (match_id,))
    from simulation.tactics import TacticsManager          # mirrors ResultWindow.get_lineup_data
    for side, col in (("home", "home_team_id"), ("away", "away_team_id")):
        try:
            team_id = WS.q1(f"SELECT {col} FROM matches WHERE id = ?", (match_id,))
            starter_ids = [r[0] for r in WS.q("""SELECT player_id FROM match_lineups
                           WHERE match_id = ? AND side = ? AND is_starter = 1
                           ORDER BY position_order""", (match_id, side))]
            tm = TacticsManager()
            formation = tm.get_team_tactics(team_id)["formation_name"]
            by_id = {p["id"]: p for p in tm.get_team_players_with_positions(team_id)}
            starters = [by_id[i] for i in starter_ids if i in by_id]
            positioned = tm.get_starting_eleven_with_positions(starters, formation)
            tm.close()
            d[f"lineup_{side}"] = len(positioned)
        except Exception as e:                              # a crash here = ResultWindow would crash
            d[f"lineup_{side}"] = None
            d["errors"].append(f"lineup {side}: {type(e).__name__}: {e}")
    try:                                                    # mirrors create_compact_stats
        d["stats"] = WS.q("""SELECT team_id, shots, shots_on_target, possession, corners, fouls,
                             yellow_cards, red_cards, offsides, passes, tackles, xG, pass_accuracy
                             FROM match_stats WHERE match_id = ?""", (match_id,))
    except Exception as e:
        d["stats"] = []
        d["errors"].append(f"stats: {type(e).__name__}: {e}")
    d["events"] = WS.q("SELECT minute, event_type, description FROM match_events WHERE match_id = ? "
                       "ORDER BY minute", (match_id,))
    return d


def check_full_result(match_id, expected_score):
    d = result_window_data(match_id)
    problems = []
    if not d["score"]:
        return False, "no score row for this match id"
    hs, as_ = d["score"][0][4], d["score"][0][5]
    if (hs, as_) != tuple(expected_score):
        problems.append(f"score {hs}-{as_} != expected {expected_score[0]}-{expected_score[1]}")
    if d["lineup_home"] != 11 or d["lineup_away"] != 11:
        problems.append(f"lineups {d['lineup_home']}+{d['lineup_away']} (expected 11+11)")
    if len(d["stats"]) != 2:
        problems.append(f"{len(d['stats'])} stats rows (expected 2)")
    elif any(v is None for row in d["stats"] for v in row[1:]):
        problems.append("a displayed statistic is NULL")
    goals = sum(1 for e in d["events"] if e[1] == "GOAL")
    if goals != hs + as_:
        problems.append(f"{goals} GOAL events but score total {hs + as_}")
    problems += d["errors"]
    summary = (f"score {hs}-{as_}; lineups {d['lineup_home']}+{d['lineup_away']}; "
               f"stats rows {len(d['stats'])}; events {len(d['events'])} ({goals} goals)")
    return (not problems), summary + ("" if not problems else " | PROBLEMS: " + "; ".join(problems))


@test("LT-01", "One quick match, open Ultimo Resultado")
def lt_01():
    season, ms = WS.fresh()
    r = ms.simulate_match(1, 2)
    ok_id = last_match_id() == r["match_id"]
    ok, summary = check_full_result(r["match_id"], (r["home_score"], r["away_score"]))
    record("LT-01", "One quick match, open Ultimo Resultado",
           "that match; score, 10 stats, events and 11+11 lineups all present and consistent",
           f"last id is the match: {ok_id}; {summary}", ok and ok_id,
           "Base choice is a non-draw (2-1). This run's score was "
           f"{r['home_score']}-{r['away_score']}; the score is random.")


@test("LT-02", "No matches, open Ultimo Resultado")
def lt_02():
    WS.fresh()
    got = last_match_id()
    record("LT-02", "No matches, open Ultimo Resultado",
           "no match found -> 'No hay partidos jugados todavia' branch", f"query returned {got}", got is None)


@test("LT-03", "Three matches, newest shown")
def lt_03():
    season, ms = WS.fresh()
    ids = [ms.simulate_match(1, 2)["match_id"], ms.simulate_match(3, 4)["match_id"],
           ms.simulate_match(5, 6)["match_id"]]
    got = last_match_id()
    record("LT-03", "Three matches, newest shown", f"newest (highest id) = {ids[-1]}", f"last id = {got}",
           got == ids[-1] == max(ids))


@test("LT-04", "Newest match played live")
def lt_04():
    from simulation.live_match import LiveMatchSimulator
    season, ms = WS.fresh()
    sim = LiveMatchSimulator(ms, 1, 2)
    for minute in range(1, 91 + sim.stoppage_time):
        sim.current_minute = minute
        sim.fire_events(minute)
    sim.save_match_to_db()
    saved = (sim.final_home_score, sim.final_away_score)
    ok_id = last_match_id() == sim.saved_match_id
    ok, summary = check_full_result(sim.saved_match_id, saved)
    record("LT-04", "Newest match played live",
           "live match shown; score, events, stats, 11+11 lineups consistent",
           f"last id is the match: {ok_id}; {summary}", ok and ok_id)


@test("LT-05", "Newest match ended 0-0")
def lt_05():
    season, ms = WS.fresh()
    pairs = [(h, a) for h in range(1, 7) for a in range(1, 7) if h != a]
    for i in range(400):                         # 0-0 is random: keep playing until one occurs
        h, a = pairs[i % len(pairs)]
        r = ms.simulate_match(h, a)
        if r["home_score"] == 0 and r["away_score"] == 0:
            ok, summary = check_full_result(r["match_id"], (0, 0))
            record("LT-05", "Newest match ended 0-0", "0-0 shown; no goal events", f"after {i + 1} matches: {summary}", ok)
            return
    record_status("LT-05", "Newest match ended 0-0", "NOT RUN", "0-0 shown; no goal events",
                  "no 0-0 occurred in 400 simulated matches", "Re-run, or force a 0-0 row manually.")


@test("LT-06/06b", "Full season, reset, play one match")
def lt_06_and_06b():
    season, ms = WS.fresh()
    season.initialize_season()
    for _, h, a in fixture_list(season):
        ms.simulate_match(h, a)
    before = WS.q1("SELECT COUNT(*) FROM matches")
    # exactly what FootballManagerGUI.reset_database does: python init_database.py from the project root
    proc = run_py("init_database.py", WS.root)
    err = (proc.stderr.strip().splitlines() or [""])[-1]
    left = WS.q1("SELECT COUNT(*) FROM matches")
    orphans = orphan_counts(WS)
    new = ms.simulate_match(1, 2)
    ok_new = last_match_id() == new["match_id"]
    record("LT-06", "Full season, reset, play one match", "the new match is shown, not an old one",
           f"newest match id is the new one: {ok_new}", ok_new,
           "Passes even when the reset did nothing (see LT-06b).")
    record("LT-06b", "After the app's reset: database actually cleared",
           "0 matches left and 0 orphan rows in match_events / match_stats / match_lineups",
           f"reset command exit code {proc.returncode} ({err[:90]}); matches {before} -> {left}; orphan rows {orphans}",
           left == 0 and not any(orphans.values()),
           "Root cause per DEF-01: init_database.py is in database/, not the project root.")


@test("LT-06c (clean_db.py)", "After clean_db.py: no orphan rows")
def lt_06c_clean_db():
    season, ms = WS.fresh()
    for h, a in ((1, 2), (3, 4), (5, 6), (2, 3), (4, 5)):
        ms.simulate_match(h, a)
    proc = run_py("clean_db.py", WS.root)
    left = WS.q1("SELECT COUNT(*) FROM matches")
    orphans = orphan_counts(WS)
    record("LT-06c (clean_db.py)", "After clean_db.py: no orphan rows",
           "0 matches and 0 orphan rows in match_stats / match_lineups",
           f"exit code {proc.returncode}; matches left {left}; orphan rows {orphans}",
           left == 0 and not any(orphans.values()),
           "The other reset path in the repo. Use this row, not LT-06b, if your evidence is orphan rows.")


@test("LP-4", "Played match with no stats/events/lineups")
def lp_4():
    season, ms = WS.fresh()
    conn = sqlite3.connect(WS.root / "football_manager.db")
    cur = conn.execute("INSERT INTO matches (home_team_id, away_team_id, home_score, away_score, match_date, played) "
                       "VALUES (1, 2, 1, 0, datetime('now'), 1)")
    mid = cur.lastrowid
    conn.commit()
    conn.close()
    d = result_window_data(mid)
    reached = len(d["stats"]) < 2 and not d["events"]
    ok = reached and not d["errors"]
    record("LP-4", "Played match with no match_stats / match_events / match_lineups rows",
           "'Sin datos' and 'Sin eventos' branches reached; no crash",
           f"stats rows {len(d['stats'])}; events {len(d['events'])}; errors: {d['errors'] or 'none'}", ok,
           "Data layer only. Open Ultimo Resultado in the GUI on this same state to confirm the window opens.")


MANUAL = [
    ("CT-09", "Same team in both combo boxes -> warning, no match starts (MatchWindow, GUI)"),
    ("CT-NEXT-1", "Open Calendario mid-season: are upcoming fixtures of the current round listed? "
                  "(report: only last 10 results shown)"),
    ("CT-07", "After 30/30 played, does Modo Temporada show 'Temporada completada'?"),
    ("LT-01..LT-06", "Open Ultimo Resultado in the GUI for the states above; check the window layout, "
                     "10 stat bars, event list and both lineups on the pitch."),
    ("LP-4", "Run the LP-4 state in the GUI and confirm 'Sin datos' / 'Sin eventos' appear without a crash."),
]


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    global WS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onze-dir", default=".")
    ap.add_argument("--db")
    ap.add_argument("--migrate", action="store_true")
    ap.add_argument("--replays", type=int, default=30)
    ap.add_argument("--out", default="results")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    WS = Workspace(args.onze_dir, args.db, args.migrate)
    ct_12.__defaults__ = (args.replays,)
    commit = ""
    try:
        commit = subprocess.run(["git", "-C", str(WS.src), "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
    except Exception:
        pass
    print(f"Onze CT/LT tests | {datetime.now():%Y-%m-%d %H:%M} | python {sys.version.split()[0]} | commit {commit or 'n/a'}")
    for n in WS.schema_notes:
        print("NOTE:", n)

    for fn in TESTS:
        before = len(RESULTS)
        try:
            fn()
        except Exception as e:
            record_status(fn.test_id, fn.test_name, "ERROR", actual=f"{type(e).__name__}: {e}",
                          note=traceback.format_exc().strip().splitlines()[-3] if args.keep else "")
        for r in RESULTS[before:]:
            print(f"  {r['status']:<7} {r['id']}")

    print("\n" + "=" * 100)
    for r in RESULTS:
        print(f"[{r['status']}] {r['id']} - {r['name']}")
        print(textwrap.indent(f"expected: {r['expected']}\nactual:   {r['actual']}"
                              + (f"\nnote:     {r['note']}" if r["note"] else ""), "    "))
    counts = {s: sum(1 for r in RESULTS if r["status"] == s) for s in ("PASS", "FAIL", "ERROR", "NOT RUN")}
    print("=" * 100)
    print("SUMMARY: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v)
          + f"  (of {len(RESULTS)} automated checks)")
    if any("xG" in r["actual"] for r in RESULTS if r["status"] == "ERROR"):
        print("\nHINT: ERRORs mentioning xG are DEF-04 (match_stats has no xG/pass_accuracy column). "
              "Re-run with --migrate to test everything else on a corrected copy.")
    print("\nMANUAL checks (GUI only - not run by this script):")
    for tid, what in MANUAL:
        print(f"  [ ] {tid}: {what}")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(out_dir / f"results_{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "status", "expected", "actual", "note"])
        w.writeheader()
        w.writerows(RESULTS)
    with open(out_dir / f"results_{stamp}.json", "w", encoding="utf-8") as f:
        json.dump({"run": stamp, "commit": commit, "python": sys.version.split()[0],
                   "schema_notes": WS.schema_notes, "results": RESULTS}, f, indent=2, ensure_ascii=False)
    print(f"\nResults written to {out_dir}")
    WS.cleanup(args.keep)
    sys.exit(1 if counts["FAIL"] or counts["ERROR"] else 0)


if __name__ == "__main__":
    main()