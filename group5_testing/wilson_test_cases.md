# General Application and Match Simulation Testing

**Tester:** Wilson Quilli

**Project:** Onze - Group 5

**Testing Methods:** Manual Testing, Input Domain Modeling,
Each Choice Coverage (ECC), and Graph-Based Testing.

## 1. General Application (GA)

The purpose of these tests was to verify application
startup, data initialization, tactics, season generation,
and application controls.

| Test ID | Test Description | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| GA-01 | Launch application | Main window opens successfully | Application opened | PASS |
| GA-02 | Verify initial data | 6 teams and 108 players loaded | 6 teams and 108 players loaded | PASS |
| GA-03 | Open tactics viewer | Formation and tactics loaded | Tactics loaded | PASS |
| GA-04 | Generate season | 10 rounds and 30 fixtures | 10 rounds and 30 fixtures generated | PASS |
| GA-05 | Reset and close application | Confirmation, success message, and clean closing | Expected messages displayed and application closed | PASS |


## 2. Match Simulation (SM)

The purpose of these tests was to verify team selection,
match execution, match controls, and result persistence.

| Test ID | Test Description | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| SM-01 | Simulate match with missing database columns | Match results and statistics saved | Save failed because xG column was missing | FAIL |
| SM-02 | Select the same team twice | Warning displayed and simulation prevented | Warning displayed | PASS |
| SM-03 | Complete match using migrated schema | Score matches goal events and result is saved | Expected behavior observed | PASS |
| SM-04a | Pause and resume match | Match clock stops and resumes | Expected behavior observed | PASS |
| SM-04b | Skip to end | Final score displayed and match saved | Expected behavior observed | PASS |
| SM-04c | Close second match during simulation | Window closes and application remains usable | Expected behavior observed | PASS |

CT-09 is also listed in the report's Match Simulation
table as a same-team validation check performed by
a second tester. It is not counted as a separate
Wilson test here.

## 3. Graph-Based Testing (G1)

Graph-based testing was used to evaluate match selection
and the live-match lifecycle.

Coverage Criterion: Edge Coverage.

| Test ID | Test Description | Actual Result | Status |
|---|---|---|---|
| GT-01 | Leave one team selection empty | Infeasible because selections have default values | N/A |
| GT-02 | Select same team, correct selection, and simulate | Warning displayed and corrected match completed | PASS |
| GT-03 | Complete match without interaction | Match completed and result displayed | PASS |
| GT-04 | Pause and resume match | Match paused and resumed successfully | PASS |
| GT-05 | Skip to end before halftime | Final result displayed and saved | PASS |
| GT-06 | Close match during simulation | Window closed and application remained usable | PASS |
| GT-07 | Complete match with missing xG column | Database exception during saving | FAIL |

### Edge Coverage

- Total edges: 19
- Infeasible edges: 2
- Feasible edges: 17
- Feasible edges covered: 17
- Reported edge coverage: 100%

Graph test paths and detailed coverage calculations
are documented in Section 5.4.1 of the final report.

## 4. Automated pytest Tests

The manual SM and G1 results above were automated in
`tests/test_match_simulation.py`. Calendar (CT) coverage is in
`tests/test_calendar.py`. Each pytest function is named after the
report test ID it reproduces.

### How to Run

From the repository root (`Onze-Group5-Testing/`):

```bash
python -m pip install pytest
python -m pytest tests -v -rx                            # whole suite
python -m pytest tests/test_match_simulation.py -v -rx   # Match Simulation only
python -m pytest tests/test_calendar.py -v -rx           # Calendar only
```

The Python you use must include Tkinter (`python -c "import tkinter"`).
No window opens, and every test builds its own temporary
`football_manager.db`, so the real database is never changed.
See `tests/README.md` for details.

### Reading the Output

- **PASSED**: same as a PASS in the report.
- **XFAIL**: a known defect reproduced on purpose. The `-rx` flag prints
  its DEF ID. These are the report's FAIL rows.
- **XPASS (shown as FAILED)**: a known defect no longer reproduces, so it
  was probably fixed. Remove the marker and update the report.

### Simulating a Match - `tests/test_match_simulation.py`

| Test ID | Blocks / Path | pytest function | What is checked | Result |
|---|---|---|---|---|
| SM-01 | B1b3, B2b1, B3b2 | `test_SM_01_quick_match_saves_on_project_schema` | Quick save on the schema `run_all_updates` creates | XFAIL (DEF-04: `no column named xG`) |
| SM-02 | B1b2 | `test_SM_02_same_team_rejected` | Warning "No pueden ser el mismo equipo"; no live window opens | PASS |
| CT-09 | B1b2 | `test_CT_09_same_team_rejected_for_every_team` | Same-team rule for all 6 teams (6 runs) | PASS 6/6 |
| SM-03 | B1b3, B2b1, B3b1 | `test_SM_03_full_live_match_saved` | Full live match: half-time once after 45', clock to 90'+stoppage, score = goal events, match + 22 lineups + 2 stat rows saved (8 seeds) | PASS 8/8 |
| SM-03 | B1b3, B2b1, B3b1 | `test_SM_03_quick_match_saved` | Same check in quick mode | PASS |
| SM-04a | B2b2 | `test_SM_04a_pause_and_resume` | Pause at 20': clock stays at 20', button reads "Reanudar"; resume: "Pausar", match finishes and saves | PASS |
| SM-04b | B2b3 | `test_SM_04b_skip_to_end_before_half_time` | Skip at 30': every pending event added once, final score and labels set, match saved, result opens after 800 ms (8 seeds) | PASS 8/8 |
| SM-04c | B2b4 | `test_SM_04c_close_window_mid_match` | Closing at 30' stops the thread, nothing is saved, and a second match still saves | PASS |
| GT-01 | 1,2,3,4,2 | `test_GT_01_empty_selection_branch_unit_level` | "Selecciona ambos equipos" guard, called directly | PASS (unit level; still N/A in the GUI) |
| GT-02 | 1,2,3,5,6,2,3,5,7 | `test_GT_02_same_team_then_corrected_opens_live_match` | Warning, then the corrected pick opens `LiveMatchWindow(root, sim, 1, 2)` | PASS |
| GT-07 | ...,8,10,8,12 | `test_GT_07_live_match_saves_on_project_schema` | Live save on the unmigrated schema | XFAIL (DEF-04) |


### Calendar - `tests/test_calendar.py`

| Test ID | Block | pytest function | Result |
|---|---|---|---|
| CT-01 | Base | `test_CT_01_base_play_round_one` | PASS: 3/30, current round 2 |
| CT-NEXT-2 | Base (assert.) | `test_CT_NEXT_2_round_one_pending_at_start` | PASS |
| CT-02 | E1b1 | `test_CT_02_round_below_range_rejected` (0, -1) | PASS |
| CT-03 | E1b3 | `test_CT_03_middle_round` | PASS |
| CT-04 | E1b4 | `test_CT_04_last_round_reverses_home_and_away` | PASS |
| CT-05 | E1b5 | `test_CT_05_round_above_range_rejected` | PASS |
| CT-06 | E2b1 | `test_CT_06_no_matches_played` | PASS: 0/30, round 1 |
| CT-07 | E2b3 | `test_CT_07_full_season_completed` | PASS: 30/30, 100% |
| CT-08 | E3b2 | `test_CT_08_out_of_order_does_not_advance_current_round` | XFAIL (DEF-03): round 2 reported, expected 1 |
| CT-11 | E4b2 | `test_CT_11_replayed_fixture_counted_once` | XFAIL (DEF-03): counted 2, expected 1 |
| CT-12 | E4b3 | `test_CT_12_fixture_replayed_30_times_is_not_a_full_season` | XFAIL (DEF-03): 30/30 reported, expected 1 |
| CT-10 | E5b2 | `test_CT_10_live_result_appears_on_calendar` | PASS |
| CT-NEXT-1 | E6b2 | `test_CT_NEXT_1_calendario_can_see_upcoming_fixtures` | XFAIL (DEF-07): a second view gets `None` |
| CT-13 | E7b2 | `test_CT_13_opening_modo_temporada_keeps_saved_results` | XFAIL (DEF-02): 2 results deleted to 0 |
| R-02 | Structure | `test_R02_double_round_robin_structure` | PASS: 10x3 fixtures, each team once per round, 5 home / 5 away |

### Automated Results

Local run on macOS with Python 3.13, the same result on three runs in a row:

| File | Passed | Expected failures (XFAIL) |
|---|---|---|
| `tests/test_onze.py` | 15 | 0 |
| `tests/test_match_simulation.py` | 28 | 2 (DEF-04) |
| `tests/test_calendar.py` | 11 | 5 (DEF-02, DEF-03 x3, DEF-07) |
| **Total** | **54** | **7** |

The automated results agree with the manual report. Every manual PASS in
SM, G1 and CT passes, and every manual FAIL reproduces with the root cause
in the Section 7.2 defect log. Running the XFAIL tests with `--runxfail`
shows each one fails at the expected assertion: `no column named xG` for
DEF-04, current round 2 for CT-08, 30/30 for CT-12, and so on. The
automated suite found no new defects.