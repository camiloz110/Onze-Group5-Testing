# Onze Test Scripts: Calendar, Last Result and Quick/Live Consistency

Test scripts for the Group 5 Final Testing Report on **Onze** (football manager simulator, `Anelido70/Onze`, SWENG 881).
They automate the backend side of the Calendar (CT), Last Result (LT / LP) and quick-vs-live data (LV) tests, using the same test IDs as the report.

Report revision tested: commit `981bfb6`.

## Files

| File | What it does | Test IDs |
| --- | --- | --- |
| `ct_lt_tests.py` | Main script. Runs the Calendar and Last Result tests and prints PASS / FAIL with expected vs. actual output. | CT-01 to CT-08, CT-08b, CT-10 to CT-13, CT-NEXT-1 (backend), CT-NEXT-2, LT-01 to LT-06, LT-06b, LT-06c, LP-4 |
| `ct12_repeated_fixture.py` | Replays one fixture N times (default 30) and prints the season progress after each replay. | CT-12 |
| `lv_compare.py` | Plays N quick and N live matches (default 60 each), compares what the simulator reported with what was saved in the database, and checks the saved rows against each other. | LV-quick, LV-live, LV-sub |

`ct12_repeated_fixture.py` and `lv_compare.py` import the setup code from `ct_lt_tests.py`, so **keep all three files in the same folder.**

## Requirements

- Python 3.8 or newer (standard library only, nothing to install).
- A copy of the Onze project on your computer (the folder that contains `gui_main.py`).
- Windows, macOS or Linux. On Windows use `py` instead of `python` if `python` is not recognized.

## How to run

Open a terminal in the Onze folder (the PyCharm terminal works), with the three script files in that folder, then run:

```
py ct_lt_tests.py --onze-dir . --migrate
py ct12_repeated_fixture.py --onze-dir . --migrate
py lv_compare.py --onze-dir . --migrate
```

To run all three in one go (PowerShell):

```
py ct_lt_tests.py --onze-dir . --migrate; py ct12_repeated_fixture.py --onze-dir . --migrate; py lv_compare.py --onze-dir . --migrate
```

If the scripts are in a different folder from Onze, point `--onze-dir` at the Onze folder:

```
py ct_lt_tests.py --onze-dir "C:\path\to\Onze" --migrate
```

## Options

| Option | Applies to | Meaning |
| --- | --- | --- |
| `--onze-dir PATH` | all | Onze project root (the folder with `gui_main.py`). Default: current folder. |
| `--db PATH` | all | Database to copy. Default: `football_manager.db` in the Onze folder if it exists; otherwise a fresh database is built with the project's own `init_database.py` and `run_all_updates.py`. |
| `--migrate` | all | Adds the missing `xG` and `pass_accuracy` columns to the **copy** of `match_stats` (see DEF-04 below). |
| `--replays N` | `ct_lt_tests.py`, `ct12_repeated_fixture.py` | Number of replays for CT-12. Default 30. |
| `--matches N` | `lv_compare.py` | Matches per mode. Default 60 (60 quick + 60 live). |
| `--out FOLDER` | all | Where to save the result files. Default `./results`. |
| `--keep` | all | Keep the temporary working copy for debugging. |

## Your files are never modified

Every script copies the project and the database to a temporary folder, and each test runs in its own fresh copy. Your real code and `football_manager.db` are not touched, and the temporary copy is deleted at the end.

## Output

Each script prints its results in the terminal and writes a CSV and a JSON file to the `results` folder (timestamped, so runs never overwrite each other). Use these files as the evidence for the report.

- `ct_lt_tests.py`: one row per test with status, expected and actual. Statuses are `PASS`, `FAIL`, `ERROR` (the test crashed) and `NOT RUN` (for example, LT-05 if no 0-0 occurred in 400 matches). At the end it lists the manual checks.
- `ct12_repeated_fixture.py`: one row per replay (score, progress, current round, whether the season is shown as complete) and the CT-12 verdict.
- `lv_compare.py`: per mode, how many matches are consistent, how many pass each check, and the LV-sub substitution count. The CSV has one row per match.

The exit code is `0` when everything passes and non-zero when any test fails. Several FAILs are expected: they are the defects documented in the report, so a non-zero exit does not mean the script is broken.

## What each script checks

### `ct_lt_tests.py`

The Calendar tests use the same `SeasonManager` code the app uses. The Last Result tests use the same query the "Ultimo Resultado" button uses and read the same data as `ResultWindow` (score, lineups, statistics, events).

| Test | Checks |
| --- | --- |
| CT-01 | Playing round 1 gives 3/30 progress and moves the current round to 2 |
| CT-02, CT-05 | Rounds 0, -1 and 11 are rejected |
| CT-03, CT-04 | Round 5 and round 10 return 3 fixtures; round 10 reverses round 5's home/away |
| CT-06 | Before any match: 0/30, round 1 |
| CT-07 | After all 30 fixtures: 30/30, all rounds played |
| CT-08, CT-08b | A fixture (CT-08) or a whole round (CT-08b) played out of order |
| CT-10 | A fixture played in live mode appears as played with the live score |
| CT-11 | Replaying a fixture does not count it twice |
| CT-12 | Replaying one fixture 30 times does not complete the season |
| CT-13 | Opening Modo Temporada (`initialize_season`) does not delete saved results |
| CT-NEXT-1 | Fixture list can be read by a new `SeasonManager` (backend evidence for DEF-07) |
| CT-NEXT-2 | Round 1 fixtures are all pending at the start |
| LT-01 | One quick match: last result is that match; score, stats, events and 11 + 11 lineups are consistent |
| LT-02 | No matches: no last result found |
| LT-03 | Three matches: the newest is shown |
| LT-04 | A live match is shown with consistent data |
| LT-05 | A 0-0 match shows no goal events |
| LT-06, LT-06b | After the app's own reset (`python init_database.py` from the project root), the database is cleared |
| LT-06c | After `clean_db.py`, no orphan rows remain in `match_stats` / `match_lineups` |
| LP-4 | A played match with no stats, events or lineups does not break the data loading |

### `ct12_repeated_fixture.py`

Same check as CT-12 in the main script, with the progress after each replay printed so it can be used as a screenshot-style record. "Season complete shown" uses the same condition as the Calendario window (30 played matches).

### `lv_compare.py`

For every quick and every live match, a match counts as **consistent** only if all of these pass:

| Check | Meaning |
| --- | --- |
| `score_saved` | Saved score equals the score the simulator reported |
| `scoreboard` | (live) Scoreboard built from the fired goal events equals the saved score |
| `goal_events` | Number of GOAL events equals the total goals |
| `goals_per_team` | (quick) GOAL events per team equal each team's goals. Live events store `player_id = 0`, so this cannot be checked in live mode (DEF-05) and is reported as INFO |
| `events_saved` | (live) Events fired during play equal the events saved, in order |
| `lineups` | 11 distinct starters per side, from the right team, positions 1 to 11 |
| `stats_rows` | Exactly 2 `match_stats` rows, one per team |
| `stats_values` | No NULL statistics, possession adds to 100, shots on target not above shots |
| `cards_vs_events` | Yellow and red card totals in the statistics equal the card events |

**LV-sub** counts substitution lines that name the player coming off but not the one coming on (DEF-08).

## Known limitations

- **No GUI testing.** The scripts check the data the windows read, not the windows themselves. These stay manual (the script prints this list at the end): CT-09 (same team in both boxes), the Calendario display of upcoming fixtures (CT-NEXT-1), the "Temporada completada" message, the Last Result window layout (LT-01 to LT-06), and opening the LP-4 state in the GUI.
- **Live matches are driven without the pauses.** The live simulator runs the same minute-by-minute loop as the app, but without the real-time sleeps, and without the Pause and Skip buttons.
- **Scores are random.** `MatchSimulator` reseeds itself on every run, so goal totals differ between runs and cannot be fixed from outside. Compare PASS / FAIL and the checks, not goal totals. Each result file records the score of every match played.
- **The reset tests run on a copy.** LT-06b runs `init_database.py` from the copy's project root, exactly as the app's reset button does. The script in the repo lives in `database/`, so the reset does nothing (DEF-01).

## Relation to the defect log

| Defect | Seen in |
| --- | --- |
| DEF-01 Reset does not clear results | LT-06b (LT-06c shows what `clean_db.py` leaves behind) |
| DEF-02 Opening Modo Temporada deletes saved results without warning | CT-13 |
| DEF-03 Season progress counts replays and ignores round order | CT-08b, CT-11, CT-12 (CT-08 as worded in the report: see its note) |
| DEF-04 Match save fails on missing columns (`xG`, `pass_accuracy`) | Run without `--migrate`: saves fail, most tests report `ERROR` |
| DEF-05 Top-scorer list is empty (live events saved with `player_id = 0`) | `lv_compare.py` INFO line |
| DEF-07 Calendario shows no upcoming fixtures (fixture list only in memory) | CT-NEXT-1 (backend part) |
| DEF-08 Live substitution text omits the incoming player | LV-sub |

DEF-06 (wrong highest-scoring team) belongs to the Statistics tests and is not covered by these scripts.

Run without `--migrate` first if you want to reproduce DEF-04 itself.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `error: argument --onze-dir: expected one argument` | The option needs a value: `--onze-dir .` (a dot means the current folder). |
| `gui_main.py not found` | `--onze-dir` must point at the folder that contains `gui_main.py`. |
| `ModuleNotFoundError: ct_lt_tests` | Keep `ct12_repeated_fixture.py` and `lv_compare.py` in the same folder as `ct_lt_tests.py`. |
| Many `ERROR` rows mentioning `xG` | That is DEF-04. Re-run with `--migrate`. |
| `python` is not recognized (Windows) | Use `py` instead. |

## Suggested layout for the test-team repository

```
scripts/     ct_lt_tests.py, ct12_repeated_fixture.py, lv_compare.py, README.md
results/     the CSV / JSON files from your runs
evidence/    screenshots, named by test ID
```
