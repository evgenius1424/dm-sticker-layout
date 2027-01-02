import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout" / "scripts" / "browser.mjs"
BROWSER = os.environ.get("CHROME_PATH")
PAGE = b"""<!doctype html><title>dm</title><input type=file multiple>
<script>document.querySelector("input").onchange = event => { window.names = [...event.target.files].map(f => f.name); }</script>"""


class PageHandler(BaseHTTPRequestHandler):
    tls = None

    def do_CONNECT(self):
        self.send_response(200)
        self.end_headers()
        self.connection = self.tls.wrap_socket(self.connection, server_side=True)
        self.rfile = self.connection.makefile("rb")
        self.wfile = self.connection.makefile("wb", buffering=0)
        self.close_connection = False

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(PAGE)

    def finish(self):
        super().finish()
        self.connection.close()

    def log_message(self, *args):
        pass


@unittest.skipUnless(shutil.which("node") and shutil.which("openssl") and BROWSER, "needs Node.js, OpenSSL and CHROME_PATH")
class BrowserTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), type("Handler", (PageHandler,), {"tls": tls_context(self.root)}))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        proxy = f"http://127.0.0.1:{self.server.server_port}"
        self.env = {**os.environ, "DM_BROWSER_PROFILE": str(self.root / "profile"),
                    "DM_BROWSER_ARGS": f"--headless --no-sandbox --ignore-certificate-errors --proxy-server={proxy}"}
        self.addCleanup(self.call, "close")

    def test_drives_a_dm_page(self):
        tab = self.value("open", "https://foto.dm.de/")["tab"]
        self.assertEqual([page["tab"] for page in self.value("tabs")], [tab])
        self.assertEqual(self.value("run", tab, "window.changed = 1; typeof dmSticker.placeSheet"), "function")
        self.assertEqual(self.value("run", tab, "await Promise.resolve(window.changed)"), 1)
        sticker = self.root / "sticker.png"
        sticker.write_bytes(b"png")
        self.assertEqual(self.value("upload", tab, str(sticker)), {"uploaded": 1})
        self.assertEqual(self.value("run", tab, "window.names"), ["sticker.png"])
        self.value("screenshot", tab, str(self.root / "page.png"))
        self.assertTrue((self.root / "page.png").read_bytes().startswith(b"\x89PNG"))
        failed = self.call("run", tab, "throw new Error('broken')")
        self.assertEqual(failed.returncode, 1)
        self.assertIn("broken", failed.stderr)
        self.assertEqual(self.value("close"), {"closed": True})
        running = subprocess.run(["pgrep", "-f", f"user-data-dir={self.root / 'profile'}"], capture_output=True, text=True)
        self.assertEqual(running.stdout, "")

    def test_refuses_other_sites(self):
        for url in ("https://example.com/", "https://dm.de.example.com/", "file:///etc/hosts"):
            with self.subTest(url):
                self.assertEqual(self.call("open", url).returncode, 1)
        self.assertFalse((self.root / "profile").exists())

    def value(self, *args):
        result = self.call(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def call(self, *args):
        return subprocess.run(["node", str(SCRIPT), *args], env=self.env, capture_output=True, text=True, timeout=60)


def tls_context(folder):
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=foto.dm.de",
                    "-keyout", "key.pem", "-out", "cert.pem"], cwd=folder, check=True, capture_output=True)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(folder / "cert.pem", folder / "key.pem")
    return context


if __name__ == "__main__":
    unittest.main()
