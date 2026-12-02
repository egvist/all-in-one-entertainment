
import os
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtNetwork import QNetworkAccessManager

from mediaatlas.api.igdb_mapper import map_igdb_game
from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.models import MediaItem
from mediaatlas.domain.enums import MediaType
from mediaatlas.gui.widgets.game_card import GameCard
from mediaatlas.gui.pages.game_detail_page import GameDetailPage


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def create_game(rating=None, count=None):
    return MediaItem(
        source="igdb",
        external_id="123",
        media_type=MediaType.GAME,
        title="Example Game",
        critic_rating=rating,
        critic_rating_count=count,
    )


def test_mapper_with_critic_rating():
    data = {
        "id": 123,
        "name": "Example Game",
        "aggregated_rating": 92.5,
        "aggregated_rating_count": 24,
    }

    game = map_igdb_game(data)

    assert game.critic_rating == 92.5
    assert game.critic_rating_count == 24


def test_mapper_without_critic_rating():
    data = {
        "id": 123,
        "name": "Example Game",
    }

    game = map_igdb_game(data)

    assert game.critic_rating is None
    assert game.critic_rating_count is None


def test_search_requests_critic_fields():
    client = IGDBClient("fake_id", "fake_secret")

    with patch.object(
        client, "_request_games", return_value=[]
    ) as mock_request:
        client.search_games("Mario")

    query = mock_request.call_args.args[0]

    assert "aggregated_rating" in query
    assert "aggregated_rating_count" in query


def test_game_card_with_rating(qapp):
    game = create_game(92.5, 24)
    manager = QNetworkAccessManager()
    card = GameCard(game, manager)

    texts = [
        label.text()
        for label in card.findChildren(QLabel)
    ]

    assert "92.5 / 100" in texts
    assert "(24 reviews)" in texts


def test_game_card_without_rating(qapp):
    game = create_game()
    manager = QNetworkAccessManager()
    card = GameCard(game, manager)

    texts = [
        label.text()
        for label in card.findChildren(QLabel)
    ]

    assert "Not Rated" in texts
    assert not any("None reviews" in text for text in texts)


def test_detail_page_rating(qapp):
    page = GameDetailPage()

    page.set_game(create_game(92.5, 24))

    assert page.critic_rating_label.text() == "92.5 / 100"
    assert page.critic_reviews_label.text() == "(24 reviews)"


def test_detail_page_switch_game(qapp):
    page = GameDetailPage()

    page.set_game(create_game(92.5, 24))
    page.set_game(create_game())

    assert page.critic_rating_label.text() == "Not Rated"
    assert page.critic_reviews_label.text() == "No reviews available"


def test_zero_rating(qapp):
    page = GameDetailPage()

    page.set_game(create_game(0.0, 0))

    assert page.critic_rating_label.text() == "0.0 / 100"
    assert page.critic_reviews_label.text() == "(0 reviews)"
