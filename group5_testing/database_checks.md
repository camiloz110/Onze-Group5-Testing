# Database Inspection

Tester: Camilo Zapata
Project: Onze - Group 5

## Purpose

Database inspection was performed to investigate
match-saving failures and verify stored match data.

## Database Schema Inspection

The following SQLite query checks the columns
available in the match_stats table.

```sql
PRAGMA table_info(match_stats);
```

## Supporting Database Queries

The following read-only queries can be used to
inspect database tables and saved match records.

```sql
SELECT name FROM sqlite_master WHERE type = 'table';

SELECT COUNT(*) FROM matches;

SELECT COUNT(*) FROM match_stats;

SELECT * FROM matches;

SELECT * FROM match_stats;
```

## Observed Defect (DEF-04)

The match_stats table was missing the xG and
pass_accuracy columns. This caused match-saving
operations to fail.

## Local Workaround

The missing columns were added to the local testing
database. A subsequent match between ADP and CDA
completed successfully with a final score of 2-0.

This was a local testing workaround, not a permanent
fix to the original application's database migration.

## Evidence

Supporting screenshots are included in the evidence
folder and Section 9.2 of the final testing report.
