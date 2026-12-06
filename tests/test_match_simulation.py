import random
import sqlite3
import threading
import time as real_time
import tkinter as tk
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
import gui_main
import simulation.live_match as live_match_module
from database.init_database import create_database
from database.updates.run_all_updates import run_all_updates
from simulation.live_match import LiveMatchSimulator
from simulation.match_simulator import MatchSimulator

TEAM_NAMES = {
    1: 'Atlético del Puerto', 2: 'Real Club Deportivo', 3: 'Sporting Victoria',
    4: 'Unión Atlética', 5: 'Club Deportivo Alameda', 6: 'Racing del Norte',
}
SEEDS = range(8)

@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    """Fresh database with the project's own migrations (B3b2 by default)."""
    monkeypatch.chdir(tmp_path)
    create_database()
    run_all_updates()

@pytest.fixture
def migrated_schema():
    """B3b1: add the xG / pass_accuracy columns the simulators write (DEF-04 workaround)."""
    with closing(sqlite3.connect('football_manager.db')) as conn:
        conn.execute('ALTER TABLE match_stats ADD COLUMN xG REAL')
        conn.execute('ALTER TABLE match_stats ADD COLUMN pass_accuracy REAL')
        conn.commit()

@pytest.fixture
def simulator():
    ms = MatchSimulator()
    yield ms
    ms.close()

@pytest.fixture
def fast_clock(monkeypatch):
    """Make the live minute loop run in milliseconds instead of ~40 seconds."""
    monkeypatch.setattr(live_match_module, 'time',
                        SimpleNamespace(sleep=lambda _s: real_time.sleep(0.0005)))

def new_live_match(simulator, seed, home=1, away=2, callback=None):
    random.seed(seed)  # MatchSimulator() reseeds from the clock; fix it after.
    live = LiveMatchSimulator(simulator, home, away, callback=callback)
    # simulate_in_thread() sets is_running before starting the loop; the tests
    # call run_simulation() themselves, so they set it the same way.
    live.is_running = True
    return live

def match_window(home_text, away_text):
    """Stand-in for MatchWindow with its two read-only combo boxes."""
    return SimpleNamespace(
        home_var=Mock(get=Mock(return_value=home_text)),
        away_var=Mock(get=Mock(return_value=away_text)),
        team_map={name: team_id for team_id, name in TEAM_NAMES.items()},
        window=Mock(master='root'),
        simulator='match-simulator',
    )

def saved_match(match_id):
    with closing(sqlite3.connect('football_manager.db')) as conn:
        match = conn.execute('SELECT home_team_id, away_team_id, home_score, away_score, played '
                             'FROM matches WHERE id = ?', (match_id,)).fetchone()
        goals = conn.execute("SELECT COUNT(*) FROM match_events WHERE match_id = ? "
                             "AND event_type = 'GOAL'", (match_id,)).fetchone()[0]
        lineups = conn.execute('SELECT side, COUNT(*) FROM match_lineups WHERE match_id = ? '
                               'GROUP BY side', (match_id,)).fetchall()
        stats = conn.execute('SELECT COUNT(*) FROM match_stats WHERE match_id = ?',
                             (match_id,)).fetchone()[0]
    return match, goals, dict(lineups), stats

def match_count():
    with closing(sqlite3.connect('football_manager.db')) as conn:
        return conn.execute('SELECT COUNT(*) FROM matches').fetchone()[0]

def goals_by_team(events):
    home = sum(1 for e in events if e['type'] == 'GOAL' and e['team'] == 'home')
    away = sum(1 for e in events if e['type'] == 'GOAL' and e['team'] == 'away')
    return home, away

def test_SM_02_same_team_rejected(monkeypatch):
    warning, live_window = Mock(), Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showwarning', warning)
    monkeypatch.setattr(gui_main, 'LiveMatchWindow', live_window)
    window = match_window(TEAM_NAMES[1], TEAM_NAMES[1])
    gui_main.MatchWindow.run_simulation(window)
    warning.assert_called_once_with('Error', 'No pueden ser el mismo equipo')
    live_window.assert_not_called()
    window.window.destroy.assert_not_called()

@pytest.mark.parametrize('team_id', list(TEAM_NAMES))
def test_CT_09_same_team_rejected_for_every_team(monkeypatch, team_id):
    warning, live_window = Mock(), Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showwarning', warning)
    monkeypatch.setattr(gui_main, 'LiveMatchWindow', live_window)
    gui_main.MatchWindow.run_simulation(match_window(TEAM_NAMES[team_id], TEAM_NAMES[team_id]))
    warning.assert_called_once_with('Error', 'No pueden ser el mismo equipo')
    live_window.assert_not_called()

def test_GT_01_empty_selection_branch_unit_level(monkeypatch):
    warning, live_window = Mock(), Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showwarning', warning)
    monkeypatch.setattr(gui_main, 'LiveMatchWindow', live_window)
    gui_main.MatchWindow.run_simulation(match_window('', TEAM_NAMES[2]))
    warning.assert_called_once_with('Error', 'Selecciona ambos equipos')
    live_window.assert_not_called()

def test_GT_02_same_team_then_corrected_opens_live_match(monkeypatch):
    """GT-02 path 1,2,3,5,6,2,3,5,7: warning, user fixes away team, match opens."""
    warning, live_window = Mock(), Mock()
    monkeypatch.setattr(gui_main.messagebox, 'showwarning', warning)
    monkeypatch.setattr(gui_main, 'LiveMatchWindow', live_window)
    window = match_window(TEAM_NAMES[1], TEAM_NAMES[1])
    gui_main.MatchWindow.run_simulation(window)
    window.away_var.get.return_value = TEAM_NAMES[2]
    gui_main.MatchWindow.run_simulation(window)
    warning.assert_called_once()
    window.window.destroy.assert_called_once()
    live_window.assert_called_once_with('root', 'match-simulator', 1, 2)

@pytest.mark.xfail(strict=True, raises=sqlite3.OperationalError,
                   reason='DEF-04: run_all_updates creates match_stats without xG / pass_accuracy')
def test_SM_01_quick_match_saves_on_project_schema(simulator):
    """B1b3, B2b1, B3b2: on the schema the project creates, the save should work."""
    result = simulator.simulate_match(1, 2)
    match, _, _, stats = saved_match(result['match_id'])
    assert match[4] == 1 and stats == 2

@pytest.mark.xfail(strict=True, raises=sqlite3.OperationalError,
                   reason='DEF-04: live save writes xG / pass_accuracy that the schema lacks')
def test_GT_07_live_match_saves_on_project_schema(simulator, fast_clock):
    live = new_live_match(simulator, seed=7)
    live.run_simulation()
    assert live.saved_match_id is not None

@pytest.mark.parametrize('seed', SEEDS)
def test_SM_03_full_live_match_saved(simulator, migrated_schema, fast_clock, seed):
    calls = []
    live = new_live_match(simulator, seed, callback=lambda kind, data: calls.append(
        (kind, data.get('minute') if kind != 'event' else data['minute'])))

    live.run_simulation()
    kinds = [kind for kind, _ in calls]
    assert kinds.count('halftime') == 1
    half = kinds.index('halftime')
    assert calls[half - 1] == ('update', 45)
    assert calls[half + 1][1] == 46
    assert kinds[-1] == 'final'
    assert live.current_minute == 90 + live.stoppage_time
    assert live.is_running is False
    assert (live.home_score, live.away_score) == (live.final_home_score, live.final_away_score)
    assert goals_by_team(live.match_events) == (live.home_score, live.away_score)
    match, goal_rows, lineups, stats = saved_match(live.saved_match_id)
    assert match == (1, 2, live.final_home_score, live.final_away_score, 1)
    assert goal_rows == live.final_home_score + live.final_away_score
    assert lineups == {'home': 11, 'away': 11}
    assert stats == 2

def test_SM_03_quick_match_saved(simulator, migrated_schema):
    random.seed(3)
    result = simulator.simulate_match(1, 2)
    match, goal_rows, _, stats = saved_match(result['match_id'])
    assert match == (1, 2, result['home_score'], result['away_score'], 1)
    assert goal_rows == result['home_score'] + result['away_score']
    assert stats == 2

def test_SM_04a_pause_and_resume(simulator, migrated_schema, fast_clock):
    pause_btn = Mock()
    paused = threading.Event()
    window = SimpleNamespace(live_match=None, pause_btn=pause_btn)

    def on_update(kind, data):
        if kind == 'update' and data['minute'] == 20 and not paused.is_set():
            gui_main.LiveMatchWindow.toggle_pause(window)   # user clicks Pausar
            paused.set()

    live = new_live_match(simulator, seed=4, callback=on_update)
    window.live_match = live
    worker = threading.Thread(target=live.run_simulation, daemon=True)
    worker.start()

    assert paused.wait(timeout=10)
    real_time.sleep(0.3)                     # time passes while paused...
    assert live.current_minute == 20         # ...but the clock does not move
    assert live.is_paused is True
    pause_btn.config.assert_called_with(text='▶️ Reanudar')

    gui_main.LiveMatchWindow.toggle_pause(window)               # user clicks Reanudar
    assert live.is_paused is False
    pause_btn.config.assert_called_with(text='⏸️ Pausar')

    worker.join(timeout=20)
    assert not worker.is_alive()
    assert live.current_minute == 90 + live.stoppage_time
    assert live.saved_match_id is not None

@pytest.mark.parametrize('seed', SEEDS)
def test_SM_04b_skip_to_end_before_half_time(simulator, migrated_schema, monkeypatch, seed):
    monkeypatch.setattr(gui_main.tk, 'Frame', Mock())
    monkeypatch.setattr(gui_main.tk, 'Label', Mock())

    live = new_live_match(simulator, seed)
    for minute in range(1, 31):              
        live.current_minute = minute
        live.fire_events(minute)

    window = SimpleNamespace(
        live_match=live, match_id=None,
        home_score_label=Mock(), away_score_label=Mock(), minute_label=Mock(),
        pause_btn=Mock(), events_frame=Mock(), events_canvas=Mock(),
        window=Mock(), show_full_result=Mock())

    gui_main.LiveMatchWindow.skip_to_end(window)

    assert live.is_running is False
    assert (live.home_score, live.away_score) == (live.final_home_score, live.final_away_score)
    window.home_score_label.config.assert_called_with(text=str(live.final_home_score))
    window.away_score_label.config.assert_called_with(text=str(live.final_away_score))
    window.minute_label.config.assert_called_with(text=f"90'+{live.stoppage_time}")
    window.pause_btn.config.assert_called_with(text='Finalizado', state='disabled')
    assert sorted(map(id, live.match_events)) == sorted(map(id, live.pregenerated_events))
    assert goals_by_team(live.match_events) == (live.final_home_score, live.final_away_score)
    assert window.match_id == live.saved_match_id is not None
    match, goal_rows, lineups, stats = saved_match(window.match_id)
    assert match == (1, 2, live.final_home_score, live.final_away_score, 1)
    assert goal_rows == live.final_home_score + live.final_away_score
    assert lineups == {'home': 11, 'away': 11} and stats == 2
    window.window.after.assert_called_once_with(800, window.show_full_result)

def test_SM_04c_close_window_mid_match(simulator, migrated_schema, fast_clock):
    closed = threading.Event()
    errors = []

    def after(*_args):
        if closed.is_set():
            raise tk.TclError("can't invoke \"after\" command: application has been destroyed")

    gui_window = SimpleNamespace(window=Mock(after=Mock(side_effect=after)),
                                 _update_gui=Mock())

    def callback(kind, data):
        if kind == 'update' and data['minute'] == 30:
            closed.set()                                  # user closes the window
        gui_main.LiveMatchWindow.on_match_update(gui_window, kind, data)

    live = new_live_match(simulator, seed=5, callback=callback)

    def run():
        try:
            live.run_simulation()
        except tk.TclError as exc:
            errors.append(exc)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(timeout=10)

    assert not worker.is_alive()
    assert len(errors) == 1
    assert live.current_minute == 30
    assert live.saved_match_id is None
    assert match_count() == 0

    second = new_live_match(simulator, seed=6)
    second.run_simulation()
    assert second.saved_match_id is not None
    assert match_count() == 1