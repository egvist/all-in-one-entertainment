from datetime import date
from unittest.mock import patch

import pytest

from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.api.igdb_mapper import map_igdb_game
from mediaatlas.domain.enums import GameSort


@pytest.mark.parametrize(
    "sort_mode, expected_sort",
    [
        (GameSort.TOP_RATED, "aggregated_rating desc"),
        (GameSort.NEWEST, "first_release_date desc"),
        (GameSort.OLDEST, "first_release_date asc"),
        (GameSort.NAME_ASC, "name asc"),
        (GameSort.NAME_DESC, "name desc"),
    ],
)
def test_discover_sorting(sort_mode, expected_sort):
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(client, "_request_games", return_value=[]) as mock_request:
        client.discover_games(sort_mode=sort_mode)

    query = mock_request.call_args.args[0]

    assert f"sort {expected_sort};" in query


def test_top_rated_requires_ratings():
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(
        client,
        "_request_games",
        return_value=[]
    ) as mock_request:
        client.discover_games(sort_mode=GameSort.TOP_RATED)

    query = mock_request.call_args.args[0]

    assert "aggregated_rating != null" in query
    assert "aggregated_rating_count >= 3" in query

    
@pytest.mark.parametrize(
    "sort_mode",
    [
        GameSort.NEWEST,
        GameSort.OLDEST,
        GameSort.NAME_ASC,
        GameSort.NAME_DESC,
    ],
)
def test_other_sorts_do_not_require_ratings(sort_mode):
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(client, "_request_games", return_value=[]) as mock_request:
        client.discover_games(sort_mode=sort_mode)

    query = mock_request.call_args.args[0]

    assert "aggregated_rating_count >= 5" not in query


def test_game_before_1970():
    game = {
        "id": 123,
        "name": "Old Game",
        "first_release_date": -86400,
    }

    result = map_igdb_game(game)

    assert result.release_date == date(1969, 12, 31)