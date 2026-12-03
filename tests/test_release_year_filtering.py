
import os
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from mediaatlas.api.date_filters import year_to_unix_range
from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.enums import GameSort
from mediaatlas.gui.main_window import MainWindow
from mediaatlas.gui.workers import GameLoadWorker


@pytest.fixture
def client():
    return IGDBClient("fake_id", "fake_secret")


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])

    with patch.object(MainWindow, "load_initial_games"):
        win = MainWindow(igdb_client=None)

    yield win

    win.close()
    app.processEvents()


# --- Date conversion ---

def test_year_to_unix_range():
    assert year_to_unix_range(2020) == (
        1577836800,
        1609459200
    )


@pytest.mark.parametrize(
    "year",
    [1969, 2101, True, 2020.5, "2020", None]
)
def test_invalid_release_year(year):
    with pytest.raises(ValueError):
        year_to_unix_range(year)


# --- IGDB queries ---

def test_discover_release_year(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(release_year=2022)

    query = mock_request.call_args.args[0]

    assert "first_release_date >= 1640995200" in query
    assert "first_release_date < 1672531200" in query
    assert "aggregated_rating_count >= 3" in query


def test_search_release_year(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.search_games(
            "Elden Ring",
            release_year=2022
        )

    query = mock_request.call_args.args[0]

    assert 'search "Elden Ring";' in query
    assert "first_release_date >= 1640995200" in query
    assert "first_release_date < 1672531200" in query


def test_combined_filters(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(
            release_year=2022,
            platform_id=167,
            min_critic_rating=80,
            min_critic_reviews=5
        )

    query = mock_request.call_args.args[0]

    assert "platforms = (167)" in query
    assert "aggregated_rating >= 80" in query
    assert "aggregated_rating_count >= 5" in query
    assert "first_release_date >= 1640995200" in query
    assert "first_release_date < 1672531200" in query


def test_no_release_year_filter(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(release_year=None)

    query = mock_request.call_args.args[0]

    assert "first_release_date >=" not in query
    assert "first_release_date <" not in query


@pytest.mark.parametrize("year", [1969, 2101, True, "2022"])
def test_discover_invalid_year(client, year):
    with pytest.raises(ValueError):
        client.discover_games(release_year=year)


@pytest.mark.parametrize("year", [1969, 2101, True, "2022"])
def test_search_invalid_year(client, year):
    with pytest.raises(ValueError):
        client.search_games("Mario", release_year=year)


# --- Worker ---

def test_worker_forwards_year_to_discover():
    client = Mock()
    client.discover_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        release_year=2022
    )

    worker.run()

    assert client.discover_games.call_args.kwargs[
        "release_year"
    ] == 2022


def test_worker_forwards_year_to_search():
    client = Mock()
    client.search_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        query="Mario",
        release_year=2020
    )

    worker.run()

    assert client.search_games.call_args.kwargs[
        "release_year"
    ] == 2020


# --- MainWindow ---

def test_year_waits_for_search(window):
    window.current_page = 3

    with patch.object(window, "start_loading") as load:
        window.release_year_spin.setValue(2022)

        assert window.applied_release_year is None
        assert window.current_page == 3
        load.assert_not_called()

        window.handle_search()

        assert window.applied_release_year == 2022
        assert window.current_page == 1

        load.assert_called_once_with(
            query=None,
            sort_mode=GameSort.TOP_RATED,
            page=1
        )


def test_any_year_means_none(window):
    window.release_year_spin.setValue(2022)

    with patch.object(window, "start_loading"):
        window.handle_search()

        assert window.applied_release_year == 2022

        window.release_year_spin.setValue(1969)
        window.handle_search()

    assert window.applied_release_year is None


def test_pagination_preserves_applied_year(window):
    window.applied_release_year = 2022
    window.current_page = 2

    # Change UI selection without pressing Search
    window.release_year_spin.setValue(2020)

    with (
        patch("mediaatlas.gui.main_window.GameLoadWorker")
        as worker_cls,
        patch("mediaatlas.gui.main_window.QThread")
    ):
        window.next_page()

    kwargs = worker_cls.call_args.kwargs

    assert kwargs["page"] == 3
    assert kwargs["release_year"] == 2022
    assert window.release_year_spin.value() == 2020


def test_year_disabled_during_loading(window):
    with (
        patch("mediaatlas.gui.main_window.GameLoadWorker"),
        patch("mediaatlas.gui.main_window.QThread")
    ):
        window.start_loading()

    assert not window.release_year_spin.isEnabled()

    window.on_search_finished()

    assert window.release_year_spin.isEnabled()


def test_enter_applies_release_year(window):
    window.release_year_spin.setValue(2022)

    with patch.object(window, "start_loading") as load:
        window.release_year_spin.lineEdit().returnPressed.emit()

    assert window.applied_release_year == 2022
    assert load.call_count == 1
