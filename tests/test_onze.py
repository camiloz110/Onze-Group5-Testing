import sqlite3
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import gui_main
from database.init_database import create_database
from database.updates.run_all_updates import run_all_updates
from simulation.season_manager import SeasonManager
from simulation.match_simulator import MatchSimulator
from utils import get_available_teams, get_season_stats


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    create_database()
    run_all_updates()


@pytest.fixture
def season():
    manager = SeasonManager()
    yield manager
    manager.close()


def add_match(home=1, away=2, hs=2, aws=1, played=1):
    with closing(sqlite3.connect('football_manager.db')) as conn:
        cursor = conn.execute(
            'INSERT INTO matches (home_team_id, away_team_id, home_score, '
            'away_score, match_date, played) VALUES (?, ?, ?, ?, ?, ?)',
            (home, away, hs, aws, '2026-12-01', played))
        conn.commit()
        return cursor.lastrowid


def test_GA_02_initial_data():
    assert len(get_available_teams()) == 6
    with closing(sqlite3.connect('football_manager.db')) as conn:
        assert conn.execute('SELECT COUNT(*) FROM players').fetchone()[0] == 108


def test_GA_04_season(season):
    assert season.initialize_season() == (6, 10)
    assert sum(map(len, season.fixtures)) == 30


def test_SM_03_quick_match_persistence():
    # Reproduce the documented local schema workaround only in the test DB.
    with closing(sqlite3.connect('football_manager.db')) as conn:
        conn.execute('ALTER TABLE match_stats ADD COLUMN xG REAL')
        conn.execute('ALTER TABLE match_stats ADD COLUMN pass_accuracy REAL')
        conn.commit()
    simulator = MatchSimulator()
    try:
        result = simulator.simulate_match(1, 2)
        with closing(sqlite3.connect('football_manager.db')) as conn:
            row = conn.execute('SELECT home_score, away_score, played FROM matches WHERE id=?', (result['match_id'],)).fetchone()
            assert row == (result['home_score'], result['away_score'], 1)
            assert conn.execute('SELECT COUNT(*) FROM match_stats WHERE match_id=?', (result['match_id'],)).fetchone()[0] == 2
    finally:
        simulator.close()


def test_ST_01_empty_statistics():
    stats = get_season_stats()
    assert (stats['total_matches'], stats['total_goals'], stats['avg_goals']) == (0, 0, 0)


def test_ST_02_single_match():
    add_match()
    stats = get_season_stats()
    assert (stats['total_matches'], stats['total_goals'], stats['avg_goals']) == (1, 3, 3)


def test_ST_03_multiple_matches():
    add_match(1, 2, 2, 1)
    add_match(3, 4, 3, 1)
    add_match(5, 6, 2, 2)
    stats = get_season_stats()
    assert (stats['total_matches'], stats['total_goals'], stats['avg_goals']) == (3, 11, 3.67)


def test_SD_01_empty_standings(season):
    rows = season.get_standings()
    assert len(rows) == 6
    assert all(row['points'] == row['played'] == 0 for _, row in rows)


def test_SD_02_win(season):
    add_match()
    rows = dict(season.get_standings())
    assert rows[1]['points'] == 3 and rows[1]['won'] == 1


def test_SD_03_draw(season):
    add_match(hs=1, aws=1)
    rows = dict(season.get_standings())
    assert all(rows[i]['points'] == rows[i]['drawn'] == 1 for i in (1, 2))


def test_SD_04_loss(season):
    add_match(hs=0, aws=2)
    rows = dict(season.get_standings())
    assert rows[1]['points'] == 0 and rows[1]['lost'] == 1


def test_SD_06_goal_difference(season):
    add_match(1, 2, 3, 1)
    add_match(1, 3, 0, 2)
    rows = dict(season.get_standings())
    assert (rows[1]['gf'], rows[1]['ga']) == (3, 3)
    assert rows[2]['gf'] - rows[2]['ga'] == -2
    assert rows[3]['gf'] - rows[3]['ga'] == 2


def test_CT_02_invalid_round(season):
    season.initialize_season()
    assert season.get_round_info(0) is None
    assert season.get_round_info(-1) is None


def test_CT_05_round_above_limit(season):
    season.initialize_season()
    assert season.get_round_info(11) is None


def test_LT_02_empty_history(monkeypatch):
    message = Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showinfo', message)
    gui_main.FootballManagerGUI.show_last_match(SimpleNamespace(root=None))
    message.assert_called_once_with('Info', 'No hay partidos jugados todavía.')


def test_LT_03_latest_match(monkeypatch):
    add_match()
    add_match(3, 4)
    latest = add_match(5, 6)
    add_match(1, 3, played=0)
    window = Mock()
    monkeypatch.setattr(gui_main, 'ResultWindow', window)
    gui_main.FootballManagerGUI.show_last_match(SimpleNamespace(root=None))
    window.assert_called_once_with(None, latest)
