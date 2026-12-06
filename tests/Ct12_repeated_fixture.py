#!/usr/bin/env python3
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import ct_lt_tests as base


def main():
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

    ws = base.Workspace(args.onze_dir, args.db, args.migrate)
    for note in ws.schema_notes:
        print("NOTE:", note)
    season, ms = ws.fresh()
    season.initialize_season()
    home, away = season.fixtures[0][0]
    names = dict(ws.q("SELECT id, short_name FROM teams"))
    print(f"Fixture replayed: {names[home]} (home) vs {names[away]} (away), {args.replays} times\n")
    print(f"{'play #':>6}  {'score':>5}  {'progress (played/total)':>24}  {'current round':>13}  {'Calendario shows season complete':>33}")

    rows = []
    total_matches = len(season.fixtures[0]) * season.total_rounds
    for n in range(1, args.replays + 1):
        r = ms.simulate_match(home, away)
        p = season.get_season_progress()
        # the condition FixtureWindow uses for "Temporada completada" (gui_main.py ~line 1014)
        complete = ws.q1("SELECT COUNT(*) FROM matches WHERE played = 1") >= total_matches
        rows.append({"play": n, "score": f"{r['home_score']}-{r['away_score']}", "played": p["played"],
                     "total": p["total"], "current_round": p["current_round"], "season_complete_shown": complete})
        if n <= 3 or n % 5 == 0 or n == args.replays:
            print(f"{n:>6}  {r['home_score']}-{r['away_score']:<3}  {p['played']:>10}/{p['total']:<13}  "
                  f"{p['current_round']:>13}  {str(complete):>33}")

    distinct = ws.q1("SELECT COUNT(*) FROM (SELECT DISTINCT home_team_id, away_team_id FROM matches WHERE played = 1)")
    final = rows[-1]
    passed = (not final["season_complete_shown"]) and final["played"] == distinct
    print("\nCT-12 expected: season NOT complete; progress counts 1 distinct fixture (1/30)")
    print(f"CT-12 actual:   progress {final['played']}/{final['total']}; distinct fixtures played {distinct}; "
          f"season complete shown: {final['season_complete_shown']}; current round {final['current_round']}")
    print(f"CT-12 status:   {'PASS' if passed else 'FAIL'}")

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(out / f"ct12_{stamp}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(out / f"ct12_{stamp}.json", "w", encoding="utf-8") as f:
        json.dump({"run": stamp, "replays": args.replays, "distinct_fixtures": distinct,
                   "status": "PASS" if passed else "FAIL", "rows": rows}, f, indent=2)
    print(f"Results written to {out}")
    ws.cleanup(args.keep)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()