# Automated Testing Suite

Automated pytest tests for Onze, Group 5 (SWENG 881). Test IDs match the
Group 5 Final Testing Report and the files in `group5_testing/`.

| File | Covers | Report section | Result |
|---|---|---|---|
| `test_onze.py` | Smoke tests for all six groups (GA, SM, ST, SD, CT, LT) | 5.3 | 15 passed |
| `test_calendar.py` | Calendar (CT): full Base Choice Coverage suite | 5.3.5 | 11 passed, 5 xfailed |
| `test_match_simulation.py` | Simulating a Match (SM): Each Choice Coverage + Graph G1 paths | 5.3.2, 5.4.1 | 28 passed, 2 xfailed |
| **Total** | | | **54 passed, 7 xfailed** |

## How to run

Run these from the repository root (`Onze-Group5-Testing/`):

```bash
python -m pip install pytest

# everything
python -m pytest tests -v -rx

# one file
python -m pytest tests/test_calendar.py -v -rx
python -m pytest tests/test_match_simulation.py -v -rx

# one test
python -m pytest "tests/test_match_simulation.py::test_SM_04a_pause_and_resume" -v
```

`-rx` prints the defect ID next to each expected failure.

**Python needs Tkinter.** The tests import `gui_main`, which imports
`tkinter`. No window opens, but the module must exist. On macOS, Homebrew
Python does not include it. Either install it (`brew install python-tk@3.14`,
matching your version) or use the python.org installer, for example
`/usr/local/bin/python3.13 -m pytest tests -v`. Check with
`python -c "import tkinter"`.

**Your real database is never touched.** Each test `chdir`s into a pytest
temp folder and builds a fresh `football_manager.db` there with
`create_database()` + `run_all_updates()`.

## How to read the results

- `PASSED`: matches the report's PASS row.
- `XFAIL`: an **expected failure**. These are the report's FAIL rows. Each
  one carries `@pytest.mark.xfail(strict=True, reason="DEF-0x ...")`, so the
  defect still shows up while CI stays green.
- `XPASS(strict)`, reported as **FAILED**: a test marked as a known defect
  now passes, so the defect has probably been fixed. Remove the `xfail`
  marker and update the report's status for that test.

## Design notes

- **GUI handlers without a display.** `MatchWindow.run_simulation`,
  `LiveMatchWindow.toggle_pause`, `skip_to_end`, `on_match_update` and
  `SeasonWindow.simulate_round` are called as plain functions on a stand-in
  `self` (a `SimpleNamespace` holding `Mock` widgets). `messagebox` and
  `LiveMatchWindow` are monkeypatched, so the tests can check the exact
  warning text and that no match window opened.
- **Fast live clock.** `LiveMatchSimulator` sleeps 0.4 s per minute (about
  40 s a match). The tests replace `time` inside `simulation.live_match`, so
  a full match takes milliseconds and the rest of pytest keeps the real clock.
- **Deterministic randomness.** `random.seed(n)` is called *after*
  `MatchSimulator()`, because its constructor reseeds from the clock. SM-03
  and SM-04b run with 8 seeds each, so they cover different scores, cards and
  penalties.
- **DEF-04 schema workaround.** `run_all_updates()` creates `match_stats`
  without `xG` / `pass_accuracy`, but both simulators write those columns.
  Tests that need a saved match add the two columns, in the temp database
  only (fixture `migrated_schema` / `isolated_database`). SM-01 and GT-07
  leave them out on purpose, to reproduce DEF-04.

## CI

`.github/workflows/testing.yml` runs `python -m pytest tests -v -rx` on every
push and pull request (Python 3.12, Ubuntu).

Earlier evidence in `group5_testing/evidence/.../08-CI-CD/` shows 15/15
passing for `test_onze.py` alone. The new Calendar and Match Simulation files
were run locally (54 passed, 7 xfailed, three runs in a row, Python 3.13 on
macOS). Their GitHub Actions run happens on the next push.