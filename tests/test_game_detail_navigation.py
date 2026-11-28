from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from mediaatlas.gui.main_window import MainWindow
from mediaatlas.domain.models import MediaItem
from mediaatlas.domain.enums import MediaType


def test_game_detail_navigation():
    app = QApplication.instance() or QApplication([])

    # Test sırasında otomatik API yüklemesini engelle.
    with patch.object(MainWindow, "load_initial_games"):
        window = MainWindow(igdb_client=None)

        game = MediaItem(
            source="igdb",
            external_id="123",
            media_type=MediaType.GAME,
            title="Elden Ring",
            description="An action RPG.",
        )

        try:
            window.show_search_result([game])

            window.show()
            app.processEvents()

            # Başlangıçta Discover sayfası görünmeli.
            assert window.content_stack.currentWidget() is window.discover_page

            # Oyun detaylarını aç.
            window.open_game_detail(game)

            assert window.content_stack.currentWidget() is window.detail_page
            assert window.detail_page.title_label.text() == "Elden Ring"

            # Back butonuna bas.
            window.detail_page.back_button.click()

            # Discover sayfasına dönmeli.
            assert window.content_stack.currentWidget() is window.discover_page

        finally:
            window.close()
            app.processEvents()