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

The project uses GitHub Actions and pytest to
automatically execute 15 automated tests covering
all six functional groups.

The workflow runs on pushes and pull requests.

All 15 automated tests passed during local
execution and GitHub Actions execution.

## Original Project

https://github.com/Anelido70/Onze

## Repository Contents

- evidence/ - Manual testing and CI/CD screenshots.
- database_checks.md - Database inspection queries and findings.
- test_cases.md - Statistics and Standings test cases.
- ../tests/ - Automated pytest test suite.
- ../.github/workflows/ - GitHub Actions workflow configuration.
