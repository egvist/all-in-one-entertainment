from PySide6.QtCore import QObject, Signal, Slot
from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.enums import GameSort

class GameLoadWorker(QObject):

    result_ready = Signal(object)
    finished = Signal()
    error = Signal(str)

    def __init__(self, client: IGDBClient, query: str | None = None, sort_mode: GameSort = GameSort.TOP_RATED, page: int = 1, page_size: int = 20):
        super().__init__()
        self.query = query
        self.client = client
        self.sort_mode = sort_mode
        self.page = page
        self.page_size = page_size

    @Slot()
    def run(self):
        try:
            if self.query is None:
                games = self.client.discover_games(page = self.page, page_size = self.page_size, sort_mode=self.sort_mode)

            else:
                games = self.client.search_games(self.query, self.page, self.page_size)

            self.result_ready.emit(games)
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()

