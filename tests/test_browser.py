import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "dm-sticker-layout" / "scripts" / "browser.mjs"
BROWSER = os.environ.get("CHROME_PATH")
PAGE = b"""<!doctype html><title>dm</title><input type=file multiple>
<script>document.querySelector("input").onchange = event => { window.names = [...event.target.files].map(f => f.name); }</script>"""
CONFIGURATOR = b"""<!doctype html><script>setTimeout(() => {
  location.hash = "/start;projectId=12ab-34cd;";
  document.body.innerHTML = "<button>Weiter</button>";
  document.querySelector("button").onclick = () => {
    location.href = localStorage.store ? "/onsite/editor.html#/edit;projectId=12ab-34cd;" : "/checkout.html#/on-site?productID=7204";
  };
}, 300)</script>"""
EDITOR = """<!doctype html><div id="usercentrics-root"></div><input type=file multiple><script>%s</script><script>
window.steps = [];
const banner = document.querySelector("#usercentrics-root").attachShadow({ mode: "open" });
banner.innerHTML = "<button>Alle akzeptieren</button><button>Nur technisch notwendige Cookies</button>";
banner.querySelectorAll("button").forEach(button => button.onclick = () => { steps.push(button.textContent); banner.innerHTML = ""; });
document.querySelector("input").onchange = event => { window.names = [...event.target.files].map(f => f.name); };
setTimeout(() => document.body.insertAdjacentHTML("beforeend", `<svg class="product-svg"></svg>
  <button title="Fotofläche hinzufügen und Fotos finden"></button>
  <button title="Überprüfe Deine Gestaltung in der Druckvorschau." onclick="showPreview()"></button>
  <button id="editorBuyButton" onclick="steps.push('basket')">In den Warenkorb</button>`), 300);
function showPreview() {
  steps.push("preview");
  document.body.insertAdjacentHTML("beforeend", `<cw-preview>wird geladen</cw-preview>`);
  setTimeout(() => { document.querySelector("cw-preview").innerHTML = `<img alt="Vorschau des Projekts."
    src="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='9' height='9'/>">`; }, 300);
}
dmSticker.preflight = async () => ({ method: location.hash.includes("12ab-34cd") ? "state" : "accessibility", canRestoreArtwork: true, stateMissing: [] });
dmSticker.placeSheet = async (names, options) => {
  steps.push(["place", names, window.names, options]);
  return { artworkVerified: false, expectedContours: names.length, contours: names.length + 1, cutsUpdated: true,
    artworkChecks: names.map((filename, index) => ({ filename, status: index ? "solid-background" : "restored" })) };
};
</script>""" % (SCRIPT.parent / "editor.js").read_text(encoding="utf-8")
PAGES = {"/onsite/freiform-sticker-konfigurator.html": CONFIGURATOR, "/onsite/editor.html": EDITOR.encode()}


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
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGES.get(self.path, PAGE))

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

    def test_places_a_sheet_and_opens_the_preview(self):
        layers = self.layers((1561, 1050))
        picture = self.root / "vorschau.png"
        arguments = ("place", str(layers), str(picture), "--allow-rectangles", "b.png")
        waiting = self.value(*arguments)
        self.assertFalse(waiting["placed"])
        self.assertIn("store", waiting["tellUser"])
        self.value("run", waiting["tab"], "localStorage.store = 1; "
                   "setTimeout(() => { location.href = '/onsite/editor.html#/edit;projectId=12ab-34cd;'; }); 1")
        while "/onsite/editor.html" not in self.value("tabs")[0]["url"]:
            time.sleep(0.1)
        result = self.value(*arguments)
        self.assertEqual(result["tab"], waiting["tab"])
        self.assertTrue(result["placed"])
        self.assertTrue(any("In den Warenkorb" in step for step in result["tellUser"]))
        self.assertEqual(len(result["problems"]), 2)
        self.assertIn("b.png: solid-background", result["problems"])
        self.assertTrue(picture.read_bytes().startswith(b"\x89PNG"))
        names = ["a.png", "b.png"]
        self.assertEqual(self.value("run", result["tab"], "steps"), [
            "Nur technisch notwendige Cookies",
            ["place", names, names, {"method": "state", "allowRectangles": ["b.png"]}],
            "preview",
        ])
        second = self.value(*arguments)
        self.assertTrue(second["placed"])
        self.assertNotEqual(second["tab"], result["tab"])

    def test_refuses_unpacked_artwork(self):
        failed = self.call("place", str(self.layers((800, 800))), str(self.root / "vorschau.png"))
        self.assertEqual(failed.returncode, 1)
        self.assertIn("Clean and pack", failed.stderr)
        self.assertFalse((self.root / "profile").exists())

    def test_refuses_other_sites(self):
        for url in ("https://example.com/", "https://dm.de.example.com/", "file:///etc/hosts"):
            with self.subTest(url):
                self.assertEqual(self.call("open", url).returncode, 1)
        self.assertFalse((self.root / "profile").exists())

    def layers(self, size):
        folder = self.root / "sheet-layers"
        folder.mkdir()
        for name in ("b.png", "a.png"):
            Image.new("RGBA", size).save(folder / name)
        return folder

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
