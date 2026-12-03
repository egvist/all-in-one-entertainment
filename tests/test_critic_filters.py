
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

    # Prevent automatic API requests during construction.
    with patch.object(MainWindow, "load_initial_games"):
        win = MainWindow(igdb_client=None)

    yield win

    win.close()
    app.processEvents()


def get_discover_query(client, **kwargs):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.discover_games(**kwargs)

    return mock_request.call_args.args[0]


def test_top_rated_default_reviews(client):
    query = get_discover_query(client)

    assert "aggregated_rating != null" in query
    assert "aggregated_rating_count >= 3" in query


def test_discover_custom_filters(client):
    query = get_discover_query(
        client,
        min_critic_rating=80,
        min_critic_reviews=10,
        page=2
    )

    assert "aggregated_rating >= 80" in query
    assert "aggregated_rating_count >= 10" in query
    assert "offset 20;" in query
    assert "aggregated_rating_count >= 3" not in query


def test_newest_without_filters(client):
    query = get_discover_query(
        client,
        sort_mode=GameSort.NEWEST
    )

    assert "where " not in query
    assert "sort first_release_date desc;" in query


def test_search_custom_filters(client):
    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.search_games(
            "Mario",
            min_critic_rating=75,
            min_critic_reviews=3
        )

    query = mock_request.call_args.args[0]

    assert 'search "Mario";' in query
    assert "where aggregated_rating >= 75" in query
    assert "aggregated_rating_count >= 3;" in query


@pytest.mark.parametrize(
    "rating",
    [-1, 101, float("nan"), float("inf"), True, "80"]
)
def test_invalid_rating(client, rating):
    with pytest.raises(ValueError):
        client.discover_games(min_critic_rating=rating)


@pytest.mark.parametrize(
    "reviews",
    [-1, 2.5, True, "3"]
)
def test_invalid_review_count(client, reviews):
    with pytest.raises(ValueError):
        client.discover_games(min_critic_reviews=reviews)

def test_worker_forwards_filters():
    client = Mock()
    client.search_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        query="Mario",
        page=2,
        page_size=20,
        min_critic_rating=80,
        min_critic_reviews=3
    )

    worker.run()

    client.search_games.assert_called_once_with(
        "Mario",
        2,
        20,
        min_critic_rating=80,
        min_critic_reviews=3,
        platform_id=None,
        release_year=None
    )

def test_rating_change_waits_for_search(window):
    window.active_query = "Mario"
    window.search_input.setText("Mario")
    window.current_page = 4

    with patch.object(window, "start_loading") as load:
        window.min_rating_spin.setValue(80)

        # Editing the filter must not start a request.
        assert window.current_page == 4
        load.assert_not_called()

        window.handle_search()

        load.assert_called_once_with(
            query="Mario",
            sort_mode=GameSort.TOP_RATED,
            page=1
        )

    assert window.current_page == 1


def test_review_change_waits_for_search(window):
    window.active_query = "Elden Ring"
    window.search_input.setText("Elden Ring")
    window.current_page = 3

    with patch.object(window, "start_loading") as load:
        window.min_reviews_combo.setCurrentIndex(3)

        assert window.min_reviews_combo.currentData() == 3
        assert window.current_page == 3
        load.assert_not_called()

        window.handle_search()

        load.assert_called_once_with(
            query="Elden Ring",
            sort_mode=GameSort.TOP_RATED,
            page=1
        )

    assert window.current_page == 1


def test_search_ignored_while_loading(window):
    window._search_running = True

    with patch.object(window, "start_loading") as load:
        window.min_rating_spin.setValue(90)
        window.min_reviews_combo.setCurrentIndex(3)
        window.handle_search()

        load.assert_not_called()


def test_empty_search_uses_discover(window):
    window.search_input.clear()
    window.active_query = "Mario"
    window.current_page = 5

    with patch.object(window, "start_loading") as load:
        window.handle_search()

        load.assert_called_once_with(
            query=None,
            sort_mode=GameSort.TOP_RATED,
            page=1
        )

    assert window.active_query is None
    assert window.current_page == 1


def test_review_change_waits_for_search(window):
    window.active_query = "Elden Ring"
    window.search_input.setText("Elden Ring")
    window.current_page = 3

    with patch.object(window, "start_loading") as mock_loading:
        # Change the filter
        window.min_reviews_combo.setCurrentIndex(3)

        # No request or page reset yet
        assert window.min_reviews_combo.currentData() == 3
        assert window.active_query == "Elden Ring"
        assert window.current_page == 3
        mock_loading.assert_not_called()

        # Apply filters with Search
        window.handle_search()

        mock_loading.assert_called_once_with(
            query="Elden Ring",
            sort_mode=GameSort.TOP_RATED,
            page=1
        )

    assert window.current_page == 1


def test_start_loading_passes_applied_filters(window):
    # Filters already applied by the user
    window.applied_min_critic_rating = 80
    window.applied_min_critic_reviews = 3

    # User edits the UI, but does not press Search
    window.min_rating_spin.setValue(90)
    window.min_reviews_combo.setCurrentIndex(4)

    with (
        patch("mediaatlas.gui.main_window.GameLoadWorker") as worker_cls,
        patch("mediaatlas.gui.main_window.QThread")
    ):
        window.start_loading(
            query="Mario",
            sort_mode=GameSort.TOP_RATED,
            page=2
        )

    kwargs = worker_cls.call_args.kwargs

    assert kwargs["page"] == 2
    assert kwargs["min_critic_rating"] == 80
    assert kwargs["min_critic_reviews"] == 3


def test_filter_change_ignored_while_loading(window):
    window._search_running = True

    with patch.object(window, "start_loading") as load:
        window.min_rating_spin.setValue(90)

    load.assert_not_called()
