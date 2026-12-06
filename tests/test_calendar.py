import random
import sqlite3
from collections import Counter
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
import gui_main
from database.init_database import create_database
from database.updates.run_all_updates import run_all_updates
from simulation.live_match import LiveMatchSimulator
from simulation.match_simulator import MatchSimulator
from simulation.season_manager import SeasonManager

TEAMS = 6
ROUNDS = 10
MATCHES_PER_ROUND = 3
TOTAL_FIXTURES = 30

@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    create_database()
    run_all_updates()
    with closing(sqlite3.connect('football_manager.db')) as conn:
        conn.execute('ALTER TABLE match_stats ADD COLUMN xG REAL')
        conn.execute('ALTER TABLE match_stats ADD COLUMN pass_accuracy REAL')
        conn.commit()

@pytest.fixture
def season():
    manager = SeasonManager()
    manager.initialize_season()
    yield manager
    manager.close()

@pytest.fixture
def quick_sim():
    simulator = MatchSimulator()
    random.seed(881)  # MatchSimulator() reseeds from the clock; fix it after.
    yield simulator
    simulator.close()

def play_quick(simulator, home, away):
    return simulator.simulate_match(home, away)

def played_rows():
    with closing(sqlite3.connect('football_manager.db')) as conn:
        return conn.execute('SELECT COUNT(*) FROM matches WHERE played = 1').fetchone()[0]

def simulate_round_via_gui(season, simulator, round_number, monkeypatch):
    info = Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showinfo', info)
    window = SimpleNamespace(season=season, ms=simulator,
                             current_round=round_number, update_view=Mock())
    gui_main.SeasonWindow.simulate_round(window)
    return info

def test_CT_01_base_play_round_one(season, quick_sim, monkeypatch):
    info = simulate_round_via_gui(season, quick_sim, 1, monkeypatch)
    round_one = season.get_round_info(1)
    assert all(m['played'] for m in round_one['matches'])
    assert all(m['match_id'] is not None for m in round_one['matches'])
    progress = season.get_season_progress()
    assert progress['played'] == 3
    assert progress['total'] == TOTAL_FIXTURES
    assert progress['current_round'] == 2
    assert progress['progress_percent'] == pytest.approx(10.0)
    assert info.call_args.args[0] == 'Jornada Completada'

def test_CT_NEXT_2_round_one_pending_at_start(season):
    round_one = season.get_round_info(1)
    assert round_one['round'] == 1
    assert round_one['is_first_half'] is True
    assert len(round_one['matches']) == MATCHES_PER_ROUND
    for match in round_one['matches']:
        assert match['played'] is False
        assert match['match_id'] is None
        assert match['home_score'] is None and match['away_score'] is None
        assert match['home_name'] and match['away_name']

@pytest.mark.parametrize('round_number', [0, -1])
def test_CT_02_round_below_range_rejected(season, round_number):
    assert season.get_round_info(round_number) is None

def test_CT_03_middle_round(season):
    info = season.get_round_info(5)
    assert info['round'] == 5
    assert info['is_first_half'] is True
    assert len(info['matches']) == MATCHES_PER_ROUND
    assert [(m['home_id'], m['away_id']) for m in info['matches']] == season.fixtures[4]

def test_CT_04_last_round_reverses_home_and_away(season):
    info = season.get_round_info(10)
    assert info['is_first_half'] is False
    assert len(info['matches']) == MATCHES_PER_ROUND
    pairs = [(m['home_id'], m['away_id']) for m in info['matches']]
    assert pairs == [(away, home) for home, away in season.fixtures[4]]

def test_CT_05_round_above_range_rejected(season):
    assert season.get_round_info(11) is None

def test_CT_06_no_matches_played(season):
    progress = season.get_season_progress()
    assert progress == {
        'played': 0,
        'total': TOTAL_FIXTURES,
        'current_round': 1,
        'total_rounds': ROUNDS,
        'progress_percent': 0,
    }

def test_CT_07_full_season_completed(season, quick_sim, monkeypatch):
    for round_number in range(1, ROUNDS + 1):
        simulate_round_via_gui(season, quick_sim, round_number, monkeypatch)

    progress = season.get_season_progress()
    assert progress['played'] == TOTAL_FIXTURES
    assert progress['progress_percent'] == pytest.approx(100.0)
    for round_number in range(1, ROUNDS + 1):
        assert all(m['played'] for m in season.get_round_info(round_number)['matches'])

    info = simulate_round_via_gui(season, quick_sim, ROUNDS, monkeypatch)
    info.assert_called_once_with('Info', 'Todos los partidos de esta jornada ya se han jugado.')
    assert played_rows() == TOTAL_FIXTURES

@pytest.mark.xfail(strict=True, reason='DEF-03: current round = played // 3 + 1, ignores round order')
def test_CT_08_out_of_order_does_not_advance_current_round(season, quick_sim):
    for home, away in season.fixtures[2]:
        play_quick(quick_sim, home, away)

    assert not any(m['played'] for m in season.get_round_info(1)['matches'])
    assert season.get_season_progress()['current_round'] == 1

@pytest.mark.xfail(strict=True, reason='DEF-03: progress uses COUNT(*), a replay counts as a new fixture')
def test_CT_11_replayed_fixture_counted_once(season, quick_sim):
    home, away = season.fixtures[0][0]
    play_quick(quick_sim, home, away)
    play_quick(quick_sim, home, away)
    assert season.get_season_progress()['played'] == 1

@pytest.mark.xfail(strict=True, reason='DEF-03: 30 replays of one fixture report a complete season')
def test_CT_12_fixture_replayed_30_times_is_not_a_full_season(season, quick_sim):
    home, away = season.fixtures[0][0]
    for _ in range(TOTAL_FIXTURES):
        play_quick(quick_sim, home, away)

    progress = season.get_season_progress()
    assert progress['played'] == 1
    assert progress['progress_percent'] < 100

def test_CT_10_live_result_appears_on_calendar(season, monkeypatch):
    simulator = MatchSimulator()
    random.seed(10)
    try:
        home, away = season.fixtures[0][0]
        live = LiveMatchSimulator(simulator, home, away)
        live.save_match_to_db() 

        match = season.get_round_info(1)['matches'][0]
        assert (match['home_id'], match['away_id']) == (home, away)
        assert match['played'] is True
        assert match['match_id'] == live.saved_match_id
        assert (match['home_score'], match['away_score']) == (live.final_home_score,
                                                             live.final_away_score)
    finally:
        simulator.close()

@pytest.mark.xfail(strict=True, reason='DEF-07: fixtures live only in SeasonManager memory, never saved')
def test_CT_NEXT_1_calendario_can_see_upcoming_fixtures(season):
    other_view = SeasonManager()
    try:
        info = other_view.get_round_info(1)
        assert info is not None
        assert len(info['matches']) == MATCHES_PER_ROUND
    finally:
        other_view.close()

@pytest.mark.xfail(strict=True, reason='DEF-02: initialize_season deletes saved results without warning')
def test_CT_13_opening_modo_temporada_keeps_saved_results(quick_sim):
    play_quick(quick_sim, 1, 2)
    play_quick(quick_sim, 3, 4)
    assert played_rows() == 2
    manager = SeasonManager()
    try:
        manager.initialize_season()
    finally:
        manager.close()

    assert played_rows() == 2

def test_R02_double_round_robin_structure(season):
    assert season.total_rounds == ROUNDS
    assert len(season.fixtures) == ROUNDS
    assert all(len(r) == MATCHES_PER_ROUND for r in season.fixtures)

    for round_matches in season.fixtures:
        teams_in_round = [team for pair in round_matches for team in pair]
        assert sorted(teams_in_round) == list(range(1, TEAMS + 1))

    all_pairs = [pair for r in season.fixtures for pair in r]
    assert len(set(all_pairs)) == TOTAL_FIXTURES          #no ordered pair repeats
    assert all(home != away for home, away in all_pairs)
    for home, away in all_pairs:
        assert (away, home) in all_pairs                   #return leg exists

    home_games = Counter(home for home, _ in all_pairs)
    away_games = Counter(away for _, away in all_pairs)
    assert all(home_games[t] == 5 and away_games[t] == 5 for t in range(1, TEAMS + 1))