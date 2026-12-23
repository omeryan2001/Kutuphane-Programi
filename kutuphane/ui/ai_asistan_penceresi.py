"""Iptal edilebilir yerel yapay zeka asistani."""

import json
from PySide6.QtCore import QSettings, QByteArray, QTimer, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTabWidget,
    QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)
from kutuphane.services.ai_service import AIError, AIService


class AIAsistanPenceresi(QDialog):
    REQUEST_TIMEOUT_MS = 180_000

    def __init__(self, service: AIService | None = None, parent=None) -> None:
        super().__init__(parent)
        self.service = service or AIService()
        self.network = QNetworkAccessManager(self)
        self.active_reply: QNetworkReply | None = None
        self.active_output: QTextBrowser | None = None
        self.recommendation_books: list[dict] | None = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._timeout)
        self.setWindowTitle("Yapay Zekâ Asistanı - Yerel ve İnternetsiz")
        self.resize(860, 680)
        self.setMinimumSize(720, 560)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        title = QLabel("Yapay Zekâ Asistanı")
        title.setObjectName("pageTitle")
        privacy = QLabel(
            "🔒 Yerel Ollama kullanılır. Öğrenci adı, telefon, e-posta ve "
            "öğrenci numarası yapay zekâ modeline gönderilmez."
        )
        privacy.setObjectName("aiPrivacy")
        privacy.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(privacy)
        row = QHBoxLayout()
        row.addWidget(QLabel("Yerel model"))
        self.settings = QSettings("KutuphaneProgrami", "KutuphaneProgrami")
        self.models = QComboBox()
        self.preferred = ["qwen2.5:1.5b", "gemma3:1b", "gemma3:4b", "qwen3:4b"]
        self.models.addItems(self.preferred)
        self.models.setCurrentText(self.settings.value("model", self.service.client.model))
        self.models.activated.connect(self._remember)
        row.addWidget(self.models, 1)
        self.refresh = QPushButton("Listeyi yenile")
        self.refresh.clicked.connect(self._discover)
        row.addWidget(self.refresh)
        root.addLayout(row)
        tabs = QTabWidget()
        tabs.addTab(self._chat_tab(), "Kütüphane Sohbeti")
        tabs.addTab(self._recommendation_tab(), "Akıllı Kitap Tavsiyesi")
        root.addWidget(tabs, 1)
        self.info = QLabel()
        self.info.setWordWrap(True)
        root.addWidget(self.info)
        self._discover()
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.cancel_button = QPushButton("İsteği İptal Et")
        self.cancel_button.setObjectName("ikincilDugme")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_request)
        self.close_button = QPushButton("Kapat")
        self.close_button.clicked.connect(self.reject)
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.close_button)
        root.addLayout(actions)

    def _remember(self, index):
        self.settings.setValue("model", self.models.itemText(index))

    def _discover(self):
        self.refresh.setEnabled(False)
        self.info.setText("Ollama modelleri aranıyor…")
        request = QNetworkRequest(QUrl(self.service.client.base_url + "/api/tags"))
        request.setTransferTimeout(5000)
        reply = self.network.get(request)
        reply.finished.connect(self._loaded)

    def _loaded(self):
        reply = self.sender()
        self.refresh.setEnabled(self.active_reply is None)
        reply.deleteLater()
        try:
            data = json.loads(bytes(reply.readAll()))
            names = [m["name"] for m in data["models"] if isinstance(m.get("name"), str)
                     and not m.get("remote_host") and "cloud" not in m["name"].lower()]
        except (ValueError, KeyError, TypeError, AttributeError):
            self.info.setText("Model listesi alınamadı. Ollama'yı kontrol edin ve listeyi yenileyin.")
            return
        if self.active_reply is not None:
            self.info.setText("İstek tamamlanınca model listesini yenileyebilirsiniz.")
            return
        if not names:
            self.info.setText("Yerel model bulunamadı. Terminalde ollama list ile kontrol edin.")
            return
        choices = [m for m in self.preferred if m in names]
        choices.extend(m for m in names if m not in choices)
        self.models.clear()
        self.models.addItems(choices)
        self.models.setCurrentText(self.settings.value("model", choices[0]))
        self.info.setText("Yüklü modeller listelendi. Bekleme sınırı 180 saniye.")

    def _chat_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        self.chat_output = QTextBrowser()
        self.chat_output.setPlainText(
            "Merhaba! Kütüphane istatistikleri veya mevcut kitaplar hakkında "
            "soru sorabilirsiniz.\n\nÖrnek: Rafımızdaki bilim kurgu kitaplarını öner."
        )
        self.chat_input = QTextEdit()
        self.chat_input.setPlaceholderText("Sorunuzu yazın...")
        self.chat_input.setMaximumHeight(105)
        self.chat_button = QPushButton("Asistana Sor")
        self.chat_button.clicked.connect(self._ask)
        layout.addWidget(self.chat_output, 1)
        layout.addWidget(self.chat_input)
        layout.addWidget(self.chat_button)
        return page

    def _recommendation_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        explanation = QLabel(
            "Öğrenci numarası yalnızca yerel veritabanında eşleştirilir. Modele "
            "sadece sınıf, şube ve anonim okuma geçmişi aktarılır. Öneriler yalnızca "
            "kütüphanede mevcut kitaplardan seçilir."
        )
        explanation.setWordWrap(True)
        line = QHBoxLayout()
        self.student_number = QLineEdit()
        self.student_number.setPlaceholderText("Öğrenci numarası")
        self.recommend_button = QPushButton("Kitap Öner")
        self.recommend_button.clicked.connect(self._recommend)
        line.addWidget(self.student_number, 1)
        line.addWidget(self.recommend_button)
        self.recommend_output = QTextBrowser()
        layout.addWidget(explanation)
        layout.addLayout(line)
        layout.addWidget(self.recommend_output, 1)
        return page

    def _ask(self) -> None:
        try:
            result = self.service.topic_answer(self.chat_input.toPlainText())
            if result:
                self.chat_output.setPlainText(result)
                return
            system_prompt, user_prompt = self.service.prepare_chat(
                self.chat_input.toPlainText()
            )
        except AIError as error:
            self.chat_output.setPlainText("HATA: " + str(error))
            return
        self.recommendation_books = None
        self._send(system_prompt, user_prompt, self.chat_output)

    def _recommend(self) -> None:
        try:
            system_prompt, user_prompt, books = self.service.prepare_recommendation(
                self.student_number.text()
            )
        except AIError as error:
            self.recommend_output.setPlainText("HATA: " + str(error))
            return
        self.recommendation_books = books
        self._send(system_prompt, user_prompt, self.recommend_output)

    def _send(self, system_prompt: str, user_prompt: str, output: QTextBrowser) -> None:
        if self.active_reply is not None:
            output.setPlainText("Önce devam eden isteği iptal edin.")
            return
        client = self.service.client
        client.model = self.models.currentText()
        request = QNetworkRequest(QUrl(client.base_url + "/api/chat"))
        request.setHeader(
            QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json"
        )
        payload = {
            "model": client.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {"temperature": 0.25, "num_predict": 384},
        }
        self.active_output = output
        output.setPlainText(
            "Yerel yapay zekâ yanıt hazırlıyor... İsterseniz iptal edebilirsiniz."
        )
        self._set_busy(True)
        self.active_reply = self.network.post(
            request, QByteArray(json.dumps(payload).encode("utf-8"))
        )
        self.active_reply.finished.connect(self._reply_finished)
        self.timer.start(self.REQUEST_TIMEOUT_MS)

    def _reply_finished(self) -> None:
        reply, output = self.active_reply, self.active_output
        self.timer.stop()
        self.active_reply = None
        self.active_output = None
        self._set_busy(False)
        if reply is None or output is None:
            return
        if reply.error() == QNetworkReply.NetworkError.OperationCanceledError:
            output.setPlainText("İstek iptal edildi.")
            reply.deleteLater()
            return
        if reply.error() != QNetworkReply.NetworkError.NoError:
            detail = reply.errorString()
            try:
                detail = str(json.loads(bytes(reply.readAll()))["error"])[:350]
            except (ValueError, TypeError, KeyError):
                pass
            output.setPlainText(f"Ollama ({self.models.currentText()}): {detail}\n"
                                "Ollama çalışıyorsa listeyi yenileyip yüklü bir model seçin.")
            reply.deleteLater()
            return
        try:
            payload = json.loads(bytes(reply.readAll()).decode("utf-8"))
            answer = payload["message"]["content"].strip()
            if self.recommendation_books is not None:
                answer = self.service.finish_recommendation(
                    answer, self.recommendation_books
                )
            output.setPlainText(answer)
        except (KeyError, ValueError, AIError) as error:
            output.setPlainText("HATA: Geçersiz yapay zekâ yanıtı: " + str(error))
        finally:
            self.recommendation_books = None
            reply.deleteLater()

    def _set_busy(self, busy: bool) -> None:
        self.models.setEnabled(not busy)
        self.refresh.setEnabled(not busy)
        self.chat_button.setEnabled(not busy)
        self.recommend_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)

    def _timeout(self) -> None:
        output = self.active_output
        if self.active_reply is not None:
            self.active_reply.abort()
        if output is not None:
            output.setPlainText(
                "İstek 180 saniye içinde tamamlanmadığı için iptal edildi. "
                "Listeden daha küçük bir model seçin veya daha kısa bir soru deneyin."
            )

    def _cancel_request(self) -> None:
        if self.active_reply is not None:
            self.active_reply.abort()

    def reject(self) -> None:
        self._cancel_request()
        super().reject()

    def closeEvent(self, event) -> None:
        self._cancel_request()
        event.accept()
