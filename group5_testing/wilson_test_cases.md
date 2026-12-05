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

GA-05 verified the reset confirmation and application
closing behavior, not whether all database records
were successfully deleted.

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

The missing database column identified in SM-01
corresponds to DEF-04 in the final testing report.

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

## 4. Testing Evidence

Supporting screenshots are available in the evidence
directory.

These results document the original manual testing
activities. Selected General Application and Match
Simulation checks were subsequently included in the
automated pytest suite for CI/CD integration.

## 5. Report References

- Section 5.3.1 - General Application
- Section 5.3.2 - Simulating a Match
- Section 5.4.1 - Graph G1
- Section 7.2 - Defect Log
- Section 9.1 - General Application Testing Evidence
- Section 9.2 - Match Simulation Testing Evidence
