# Statistics and Standings Testing

Tester: Camilo Zapata
Course: SWENG 881 - Software Testing
Project: Onze - Group 5

## Testing Methodology

Input Domain Modeling (IDM) with Base Choice
Coverage (BCC). Tests were performed manually
through the Onze GUI.

## Statistics (ST)

Function: get_season_stats()

| Test ID | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| ST-01 | No matches | No matches message | As expected | PASS |
| ST-02 | One match | Correct goals and average | As expected | PASS |
| ST-03 | 3 matches, 11 goals | Average 3.67 | As expected | PASS |
| ST-04 | Dataset with 0-0 match | Correct match count and average | As expected | PASS |
| ST-05 | 8 matches, 38 goals | 8 matches and 38 goals | As expected | PASS |
| ST-06 | Same 8 matches | Average 4.75 | 4.75 | PASS |
| ST-07 | Same 8 matches | Top five scorers displayed | Empty scorer list | FAIL |
| ST-08 | Same 8 matches | Correct highest-scoring team | Incorrect team | FAIL |
| ST-09 | Same 8 matches | Correct biggest victory | As expected | PASS |
| ST-10 | Reset database | Statistics cleared | Previous statistics remain | FAIL |

## Standings (SD)

Function: SeasonManager.get_standings()

| Test ID | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|
| SD-01 | No matches | Zero points and matches | As expected | PASS |
| SD-02 | 2-1 win | Winner receives 3 points | As expected | PASS |
| SD-03 | 1-1 draw | Both teams receive 1 point | As expected | PASS |
| SD-04 | 0-2 loss | Losing team receives 0 points | As expected | PASS |
| SD-05 | Several matches | Correct played, win, draw and loss totals | As expected | PASS |
| SD-06 | Several matches | Correct goal difference | As expected | PASS |
| SD-07 | Several matches | Correct goals for and against | As expected | PASS |
| SD-08 | Several matches | Descending points order | As expected | PASS |
| SD-09 | Equal points | Correct tie-breaking order | As expected | PASS |
| SD-10 | Reset database | Standings return to zero | Old standings remain | FAIL |

## Report References

- Section 5.3.3 - Statistics Testing
- Section 5.3.4 - Standings Testing
- Section 7.2 - Defect Log
- Section 9.3 - Statistics Testing Evidence
- Section 9.4 - Standings Testing Evidence

## Summary

| Feature | Executed | Passed | Failed | Pass Rate |
|---|---:|---:|---:|---:|
| Statistics | 10 | 7 | 3 | 70% |
| Standings | 10 | 9 | 1 | 90% |
| Total | 20 | 16 | 4 | 80% |

Supporting screenshots are available in the evidence
folder. These results are transcribed from the
final testing report.

