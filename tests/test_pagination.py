from unittest.mock import Mock, patch

import pytest
from PySide6.QtWidgets import QApplication

from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.enums import GameSort
from mediaatlas.gui.main_window import MainWindow
from mediaatlas.gui.workers import GameLoadWorker


@pytest.mark.parametrize(
    "page, expected_offset",
    [
        (1, 0),
        (2, 20),
        (3, 40),
    ],
)
def test_discover_pagination(page, expected_offset):
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(
        client,
        "_request_games",
        return_value=[]
    ) as mock_request:
        client.discover_games(page=page, page_size=20)

    query = mock_request.call_args.args[0]

    assert "limit 20;" in query
    assert f"offset {expected_offset};" in query


def test_search_pagination():
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(
        client,
        "_request_games",
        return_value=[]
    ) as mock_request:
        client.search_games(
            "Elden Ring",
            page=3,
            page_size=10
        )

    query = mock_request.call_args.args[0]

    assert "limit 10;" in query
    assert "offset 20;" in query


def test_worker_discover_pagination():
    client = Mock()
    client.discover_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        sort_mode=GameSort.NEWEST,
        page=3,
        page_size=20
    )

    worker.run()

    client.discover_games.assert_called_once()

    args, kwargs = client.discover_games.call_args

    page = kwargs["page"] if "page" in kwargs else args[0]
    page_size = kwargs["page_size"] if "page_size" in kwargs else args[1]

    assert page == 3
    assert page_size == 20
    assert kwargs["sort_mode"] == GameSort.NEWEST


def test_worker_search_pagination():
    client = Mock()
    client.search_games.return_value = []

    worker = GameLoadWorker(
        client=client,
        query="Mario",
        page=2,
        page_size=10
    )

    worker.run()

    client.search_games.assert_called_once()

    args, kwargs = client.search_games.call_args

    query = kwargs["title"] if "title" in kwargs else args[0]
    page = kwargs["page"] if "page" in kwargs else args[1]
    page_size = kwargs["page_size"] if "page_size" in kwargs else args[2]

    assert query == "Mario"
    assert page == 2
    assert page_size == 10


def test_next_previous_navigation():
    app = QApplication.instance() or QApplication([])

    # Prevent the automatic background API request.
    with patch.object(MainWindow, "load_initial_games"):
        window = MainWindow(igdb_client=None)

        try:
            window.active_query = "Mario"

            with patch.object(window, "start_loading") as mock_loading:
                window.next_page()

                assert window.current_page == 2
                assert mock_loading.call_args.kwargs["page"] == 2
                assert mock_loading.call_args.kwargs["query"] == "Mario"

                window.previous_page()

                assert window.current_page == 1
                assert mock_loading.call_args.kwargs["page"] == 1

                # We cannot go before page 1.
                window.previous_page()

                assert window.current_page == 1
                assert mock_loading.call_count == 2

        finally:
            window.close()
            app.processEvents()


def test_empty_page_disables_next():
    app = QApplication.instance() or QApplication([])

    with patch.object(MainWindow, "load_initial_games"):
        window = MainWindow(igdb_client=None)

        try:
            window.current_page = 2
            window.show_search_result([])

            assert window.page_label.text() == "Page 2"
            assert window.previous_button.isEnabled()
            assert not window.next_button.isEnabled()
            assert window.result_label.text() == "No more games."

        finally:
            window.close()
            app.processEvents()