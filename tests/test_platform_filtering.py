
import os
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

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


def test_discover_platform_filter(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(platform_id=167)

    query = mock_request.call_args.args[0]

    assert "platforms = (167)" in query
    assert "aggregated_rating_count >= 3" in query


def test_discover_combined_filters(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(
            platform_id=6,
            min_critic_rating=80,
            min_critic_reviews=5
        )

    query = mock_request.call_args.args[0]

    assert "platforms = (6)" in query
    assert "aggregated_rating >= 80" in query
    assert "aggregated_rating_count >= 5" in query


def test_search_platform_filter(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.search_games(
            "Elden Ring",
            platform_id=167
        )

    query = mock_request.call_args.args[0]

    assert 'search "Elden Ring";' in query
    assert "platforms = (167)" in query


def test_no_platform_filter(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(platform_id=None)

    query = mock_request.call_args.args[0]

    assert "platforms =" not in query


@pytest.mark.parametrize(
    "platform_id",
    [0, -1, True, False, "167", 167.0]
)
def test_invalid_platform_discover(client, platform_id):
    with pytest.raises(ValueError):
        client.discover_games(platform_id=platform_id)


@pytest.mark.parametrize(
    "platform_id",
    [0, -1, True, False, "167", 167.0]
)
def test_invalid_platform_search(client, platform_id):
    with pytest.raises(ValueError):
        client.search_games("Mario", platform_id=platform_id)


def test_worker_forwards_platform_to_discover():
    client = Mock()
    client.discover_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        platform_id=167,
        page=2
    )

    worker.run()

    client.discover_games.assert_called_once_with(
        page=2,
        page_size=20,
        sort_mode=GameSort.TOP_RATED,
        min_critic_rating=None,
        min_critic_reviews=None,
        platform_id=167,
        release_year=None
    )

def test_worker_forwards_platform_to_search():
    client = Mock()
    client.search_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        query="Mario",
        platform_id=6
    )

    worker.run()

    client.search_games.assert_called_once_with(
        "Mario",
        1,
        20,
        min_critic_rating=None,
        min_critic_reviews=None,
        platform_id=6,
        release_year=None
    )

def test_platform_selection_waits_for_search(window):
    index = window.platform_combo.findData(167)
    assert index >= 0

    with patch.object(window, "start_loading") as load:
        window.platform_combo.setCurrentIndex(index)

        assert window.applied_platform_id is None
        load.assert_not_called()

        window.handle_search()

        assert window.applied_platform_id == 167
        load.assert_called_once_with(
            query=None,
            sort_mode=GameSort.TOP_RATED,
            page=1
        )


def test_pagination_uses_applied_platform(window):
    window.applied_platform_id = 167
    window.current_page = 2

    # Change selection without pressing Search
    index = window.platform_combo.findData(6)
    window.platform_combo.setCurrentIndex(index)

    with (
        patch("mediaatlas.gui.main_window.GameLoadWorker") as worker_cls,
        patch("mediaatlas.gui.main_window.QThread")
    ):
        window.next_page()

    kwargs = worker_cls.call_args.kwargs

    assert kwargs["page"] == 3
    assert kwargs["platform_id"] == 167
    assert window.platform_combo.currentData() == 6


def test_platform_disabled_while_loading(window):
    with (
        patch("mediaatlas.gui.main_window.GameLoadWorker"),
        patch("mediaatlas.gui.main_window.QThread")
    ):
        window.start_loading()

    assert not window.platform_combo.isEnabled()

    window.on_search_finished()

    assert window.platform_combo.isEnabled()
