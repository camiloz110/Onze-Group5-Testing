# SWENG 881 – Group 5 Software Testing

## Project Overview

This repository contains the testing contributions for Onze, an open-source soccer simulation application developed using Python, Tkinter, and SQLite.

## Team Members

- Camilo Zapata – Statistics and Standings
- Isaac Reyes – Calendar, Last Result, and Exploratory Testing
- Wilson Quilli – General Application and Match Simulation

## Testing Techniques

- Input Domain Modeling
- Each Choice Coverage (ECC)
- Base Choice Coverage (BCC)
- Graph-Based Testing
- Exploratory Testing
- Requirements Traceability

## Testing Evidence

This directory is intended to contain test cases, screenshots, database inspection results, testing scripts, and execution logs supporting the Group 5 Final Testing Report.

## CI/CD Integration

The project uses GitHub Actions and pytest to run the
automated suite in `../tests/` on every push and pull request:

- `test_onze.py`: 15 smoke tests covering all six functional
  groups (15/15 passed locally and on GitHub Actions).
- `test_match_simulation.py`: Simulating a Match (ECC) and
  Graph G1 paths (28 passed, 2 expected failures for DEF-04).
- `test_calendar.py`: Calendar Base Choice Coverage
  (11 passed, 5 expected failures for DEF-02, DEF-03, DEF-07).

Run everything with `python -m pytest tests -v -rx` from the
repository root. See `../tests/README.md` and Section 4 of
`wilson_test_cases.md` for details.

## Original Project

https://github.com/Anelido70/Onze

## Repository Contents

- evidence/ - Manual testing and CI/CD screenshots.
- database_checks.md - Database inspection queries and findings.
- camilo_test_cases.md - Statistics and Standings test cases.
- wilson_test_cases.md - General Application, Match Simulation and G1 test cases, plus the automated SM / CT results.
- ../tests/ - Automated pytest test suite.
- ../.github/workflows/ - GitHub Actions workflow configuration.