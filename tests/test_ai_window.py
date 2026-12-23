import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QPushButton
from kutuphane.database import initialize_database
from kutuphane.services import AIService, OllamaClient
from kutuphane.ui.ai_asistan_penceresi import AIAsistanPenceresi


class AIWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        database = Path(self.temp.name) / "window.db"
        initialize_database(database)
        self.window = AIAsistanPenceresi(
            AIService(database, OllamaClient(base_url="http://127.0.0.1:9"))
        )

    def tearDown(self):
        self.window.close()
        self.app.processEvents()
        self.temp.cleanup()

    def test_close_and_cancel_buttons_exist(self):
        texts = [button.text() for button in self.window.findChildren(QPushButton)]
        self.assertIn("Kapat", texts)
        self.assertIn("İsteği İptal Et", texts)

    def test_window_closes_while_request_is_active(self):
        self.window.show()
        self.window.chat_input.setPlainText("Katalogda kac kitap var?")
        self.window._ask()
        self.assertIsNotNone(self.window.active_reply)
        self.window.reject()
        self.app.processEvents()
        self.assertFalse(self.window.isVisible())


if __name__ == "__main__":
    unittest.main()
