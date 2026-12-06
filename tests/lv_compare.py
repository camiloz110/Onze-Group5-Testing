#!/usr/bin/env python3

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import ct_lt_tests as base

CHECKS = ["score_saved", "scoreboard", "goal_events", "goals_per_team", "events_saved",
          "lineups", "stats_rows", "stats_values", "cards_vs_events"]
SAVED_TYPES = ("GOAL", "YELLOW_CARD", "RED_CARD", "SUBSTITUTION")   # what save_match_to_db keeps


def check_match(ws, mid, home, away, reported, scoreboard=None, fired=None):
    """Return ({check: True/False/None}, {check: detail}, info). None = not applicable."""
    res, why, info = {}, {}, {}

    def put(name, ok, detail=""):
        res[name], why[name] = ok, detail

    row = ws.q("SELECT home_team_id, away_team_id, home_score, away_score, played FROM matches WHERE id = ?", (mid,))
    if not row:
        for c in CHECKS:
            put(c, False, "no matches row")
        return res, why, info
    _, _, hs, as_, played = row[0]
    put("score_saved", played == 1 and (hs, as_) == tuple(reported),
        f"saved {hs}-{as_}, reported {reported[0]}-{reported[1]}, played={played}")
    if scoreboard is None:
        put("scoreboard", None)
    else:
        put("scoreboard", tuple(scoreboard) == (hs, as_), f"scoreboard {scoreboard[0]}-{scoreboard[1]}, saved {hs}-{as_}")

    events = ws.q("SELECT minute, event_type, player_id, description FROM match_events WHERE match_id = ? ORDER BY id", (mid,))
    goals = [e for e in events if e[1] == "GOAL"]
    put("goal_events", len(goals) == hs + as_, f"{len(goals)} GOAL events, score total {hs + as_}")

    if goals and all(g[2] for g in goals):
        team_of = dict(ws.q("SELECT id, team_id FROM players"))
        h = sum(1 for g in goals if team_of.get(g[2]) == home)
        a = sum(1 for g in goals if team_of.get(g[2]) == away)
        put("goals_per_team", (h, a) == (hs, as_), f"events {h}-{a}, score {hs}-{as_}")
    elif not goals:
        put("goals_per_team", (hs, as_) == (0, 0), "no goal events")
    else:
        put("goals_per_team", None)
        info["goal_events_with_player_id_0"] = sum(1 for g in goals if not g[2])

    if fired is None:
        put("events_saved", None)
    else:
        want = [(e["minute"], e["type"], e.get("description", "")) for e in fired if e["type"] in SAVED_TYPES]
        got = [(e[0], e[1], e[3]) for e in events]
        put("events_saved", want == got, f"fired {len(want)} saveable events, saved {len(got)}")

    problems = []
    for side, team in (("home", home), ("away", away)):
        lu = ws.q("SELECT player_id, position_order FROM match_lineups WHERE match_id = ? AND side = ? AND is_starter = 1 "
                  "ORDER BY position_order", (mid, side))
        ids = [x[0] for x in lu]
        wrong = [i for i in ids if ws.q1("SELECT team_id FROM players WHERE id = ?", (i,)) != team]
        if len(lu) != 11:
            problems.append(f"{side}: {len(lu)} starters")
        if len(set(ids)) != len(ids):
            problems.append(f"{side}: duplicate players")
        if wrong:
            problems.append(f"{side}: {len(wrong)} player(s) from another team")
        if [x[1] for x in lu] != list(range(1, len(lu) + 1)):
            problems.append(f"{side}: position_order not 1..{len(lu)}")
    put("lineups", not problems, "; ".join(problems) or "11 + 11 valid")

    stats = ws.q("SELECT team_id, shots, shots_on_target, possession, corners, fouls, yellow_cards, red_cards, offsides, "
                 "passes, tackles, xG, pass_accuracy FROM match_stats WHERE match_id = ?", (mid,))
    put("stats_rows", sorted(s[0] for s in stats) == sorted([home, away]),
        f"{len(stats)} rows for teams {[s[0] for s in stats]}")
    problems = []
    if len(stats) == 2:
        if any(v is None for s in stats for v in s[1:]):
            problems.append("NULL statistic")
        if abs(sum(s[3] for s in stats if s[3] is not None) - 100) > 0.2:
            problems.append(f"possession sums to {sum(s[3] for s in stats if s[3] is not None)}")
        if any(s[2] is not None and s[1] is not None and s[2] > s[1] for s in stats):
            problems.append("shots on target > shots")
        yc, rc = sum(s[6] or 0 for s in stats), sum(s[7] or 0 for s in stats)
        ey = sum(1 for e in events if e[1] == "YELLOW_CARD")
        er = sum(1 for e in events if e[1] == "RED_CARD")
        put("cards_vs_events", (yc, rc) == (ey, er), f"stats yellow/red {yc}/{rc}, events {ey}/{er}")
    else:
        put("cards_vs_events", False, "no stats to compare")
    put("stats_values", len(stats) == 2 and not problems,
        "needs exactly 2 stats rows" if len(stats) != 2 else ("; ".join(problems) or "ok"))
    return res, why, info


def substitution_counts(ws):
    subs = ws.q("SELECT description FROM match_events WHERE event_type = 'SUBSTITUTION'")
    missing = sum(1 for (d,) in subs if "entra" not in (d or "").lower())
    return len(subs), missing


def run_mode(ws, mode, n):
    from simulation.live_match import LiveMatchSimulator
    season, ms = ws.fresh()
    pairs = [(h, a) for h in range(1, 7) for a in range(1, 7) if h != a]
    rows = []
    for i in range(n):
        home, away = pairs[i % len(pairs)]
        if mode == "quick":
            r = ms.simulate_match(home, away)
            mid, reported, scoreboard, fired = r["match_id"], (r["home_score"], r["away_score"]), None, None
        else:
            sim = LiveMatchSimulator(ms, home, away)
            for minute in range(1, 91 + sim.stoppage_time):      # same loop as run_simulation, no sleeps
                sim.current_minute = minute
                sim.fire_events(minute)
            sim.save_match_to_db()
            mid, reported = sim.saved_match_id, (sim.final_home_score, sim.final_away_score)
            scoreboard, fired = (sim.home_score, sim.away_score), sim.match_events
        res, why, info = check_match(ws, mid, home, away, reported, scoreboard, fired)
        rows.append({"match_id": mid, "home": home, "away": away, "reported": f"{reported[0]}-{reported[1]}",
                     "consistent": all(v is not False for v in res.values()), "checks": res, "why": why, "info": info})
    return rows, substitution_counts(ws)


def summarize(mode, rows, subs, n):
    ok = sum(r["consistent"] for r in rows)
    print(f"\n=== LV-{mode}: {ok}/{n} matches consistent ===")
    for c in CHECKS:
        applicable = [r for r in rows if r["checks"][c] is not None]
        if not applicable:
            print(f"  {c:<16} not applicable in {mode} mode")
            continue
        bad = [r for r in applicable if r["checks"][c] is False]
        line = f"  {c:<16} {len(applicable) - len(bad)}/{len(applicable)} ok"
        if bad:
            line += f"   e.g. match {bad[0]['match_id']}: {bad[0]['why'][c]}"
        print(line)
    infos = Counter()
    for r in rows:
        for k, v in r["info"].items():
            infos[k] += v
    for k, v in infos.items():
        print(f"  INFO {k}: {v} (across {n} matches)")
    total, missing = subs
    print(f"  LV-sub: {missing}/{total} substitution lines missing the incoming player")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--onze-dir", default=".")
    ap.add_argument("--db")
    ap.add_argument("--migrate", action="store_true")
    ap.add_argument("--matches", type=int, default=60, help="matches per mode (default 60)")
    ap.add_argument("--out", default="results")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass

    ws = base.Workspace(args.onze_dir, args.db, args.migrate)
    print(f"LV comparison | {datetime.now():%Y-%m-%d %H:%M} | python {sys.version.split()[0]} | {args.matches} quick + {args.matches} live")
    for note in ws.schema_notes:
        print("NOTE:", note)

    results, summary = {}, {}
    try:
        for mode in ("quick", "live"):
            rows, subs = run_mode(ws, mode, args.matches)
            results[mode] = rows
            summary[mode] = {"consistent": summarize(mode, rows, subs, args.matches), "matches": args.matches,
                             "sub_lines": subs[0], "sub_missing_incoming": subs[1]}
    except Exception as e:
        print(f"\nERROR: {type(e).__name__}: {e}")
        if "xG" in str(e):
            print("HINT: DEF-04 - match_stats has no xG/pass_accuracy column. Re-run with --migrate.")
        ws.cleanup(args.keep)
        sys.exit(2)

    print("\nSUMMARY (report format)")
    for mode in ("quick", "live"):
        s = summary[mode]
        print(f"  LV-{mode}: {s['consistent']}/{s['matches']} consistent")
    q, l = summary["quick"], summary["live"]
    print(f"  LV-sub: live {l['sub_missing_incoming']}/{l['sub_lines']} missing incoming player; "
          f"quick {q['sub_missing_incoming']}/{q['sub_lines']}")

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(out / f"lv_{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["mode", "match_id", "home", "away", "reported", "consistent"] + CHECKS)
        for mode, rows in results.items():
            for r in rows:
                w.writerow([mode, r["match_id"], r["home"], r["away"], r["reported"], r["consistent"]]
                           + ["n/a" if r["checks"][c] is None else r["checks"][c] for c in CHECKS])
    with open(out / f"lv_{stamp}.json", "w", encoding="utf-8") as f:
        json.dump({"run": stamp, "summary": summary, "matches": results}, f, indent=2, default=str)
    print(f"Results written to {out}")
    ws.cleanup(args.keep)
    bad = any(summary[m]["consistent"] != summary[m]["matches"] for m in summary)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()