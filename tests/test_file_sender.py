"""Run unittest discovery with the EAF root on PYTHONPATH and QT_QPA_PLATFORM=offscreen."""

import http.client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from PyQt6.QtWidgets import QApplication

from buffer import FileTransferWidget


class FileSenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def download(self, widget, path):
        connection = http.client.HTTPConnection("127.0.0.1", widget.port, timeout=2)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            return response.status, response.read(), response.getheader("Content-Disposition")
        finally:
            connection.close()

    @patch("buffer.get_local_ip", return_value="127.0.0.1")
    def test_independent_senders(self, _):
        with tempfile.TemporaryDirectory() as directory:
            senders = []
            for name in ["first.txt", "中文 #.txt"]:
                path = Path(directory) / name
                path.write_bytes(name.encode())
                widget = FileTransferWidget(str(path), "black")
                self.addCleanup(widget.stop_server)
                self.assertFalse(widget.qrcode_label.pixmap().isNull())
                senders.append((widget, path))

            for sender, path in senders:
                status, data, header = self.download(sender, sender.server.download_path)
                self.assertEqual(status, 200)
                self.assertEqual(data, path.read_bytes())
                self.assertIn(quote(path.name), header)

            first, second = [sender for sender, _ in senders]
            self.assertEqual(self.download(first, second.server.download_path)[0], 404)
            second.stop_server()
            self.assertFalse(second.sender_thread.is_alive())
            self.assertEqual(second.server.socket.fileno(), -1)
            self.assertEqual(self.download(first, first.server.download_path)[0], 200)
