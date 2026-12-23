import json,threading,tempfile,unittest,os
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop,QTimer
from kutuphane.ui.ai_asistan_penceresi import AIAsistanPenceresi
from kutuphane.services import AIService,OllamaClient

class Handler(BaseHTTPRequestHandler):
    def send_json(self,data):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    def do_GET(self):
        self.send_json({"models":[{"name":"gemma3:4b"},{"name":"qwen2.5:1.5b"}]})
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_json({"message":{"content":data["model"]}})

class ModelTest(unittest.TestCase):
    def test_model(self):
        app=QApplication.instance() or QApplication([])
        server=HTTPServer(("127.0.0.1",0),Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        w=AIAsistanPenceresi(AIService(client=OllamaClient(base_url=f"http://127.0.0.1:{server.server_port}")))
        def wait():
            loop=QEventLoop()
            QTimer.singleShot(300,loop.quit)
            loop.exec()
        wait()
        self.assertEqual(w.models.count(),2)
        self.assertEqual(w.models.currentText(),w.settings.value("model","qwen2.5:1.5b") if w.settings.value("model") in ["gemma3:4b","qwen2.5:1.5b"] else "qwen2.5:1.5b")
        for name in ["qwen2.5:1.5b","gemma3:4b"]:
            w.models.setCurrentText(name)
            w._send("test","test",w.chat_output)
            self.assertEqual(w.timer.interval(),180000)
            wait()
            self.assertEqual(w.chat_output.toPlainText(),name)
        w.close()
