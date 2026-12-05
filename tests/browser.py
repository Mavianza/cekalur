"""Uji antarmuka Chromium melalui server Python lokal dan SQLite sementara."""
import json
import os
from pathlib import Path
import re
import unittest
from xml.etree.ElementTree import fromstring

from playwright.sync_api import expect, sync_playwright
from support import app

SHOTS = os.environ.get("CEKALUR_SCREENSHOTS")


class BrowserFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ.get("CEKALUR_CHROMIUM") or None, headless=True, args=["--no-sandbox"]
        )
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        server = app()
        self.url, self.db = server.__enter__()
        self.addCleanup(server.__exit__, None, None, None)
        self.context = self.browser.new_context(accept_downloads=True, viewport={"width": 1366, "height": 768})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.errors = []
        self.remote = []
        self.context.route("**/*", self.route)
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(self.url)
        expect(self.button("Tambah simpul")).to_be_enabled()

    def route(self, route):
        if route.request.url.startswith(("http:", "https:")) and not route.request.url.startswith(self.url + "/"):
            self.remote.append(route.request.url)
            route.abort()
        else:
            route.continue_()

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(self.remote, [])

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)

    def shot(self, name):
        if SHOTS:
            self.page.screenshot(path=Path(SHOTS) / name, quality=65, full_page=True)

    def demo(self):
        self.button("Muat contoh fiktif").click()
        expect(self.page.locator("#notice")).to_contain_text("Contoh fiktif dimuat")

    def dialog_button(self, name):
        return self.page.get_by_role("dialog").get_by_role("button", name=name, exact=True)

    def test_trace_repairs_an_infinite_cycle_and_downloads_drawio(self):
        p = self.page
        expect(self.button("Unduh draw.io")).to_be_disabled()
        self.shot("awal.jpg")
        self.demo()
        expect(p.locator("#verdict")).to_contain_text("masalah struktur")
        trap = p.locator('[data-code="cycle-trap"]')
        trap.focus()
        p.keyboard.press("Enter")
        expect(p.locator("#trace")).to_have_text("Rute dari Mulai: Mulai → Buka formulir → Berkas lengkap? → Perbaiki berkas")
        expect(trap).to_have_attribute("aria-pressed", "true")
        self.shot("temuan.jpg")

        p.locator("#edges button").filter(has_text="Ulangi").click()
        p.locator("#to").select_option("n3")
        p.locator("#edge-label").fill("Periksa lagi")
        self.dialog_button("Simpan").click()
        expect(p.get_by_role("dialog")).to_be_hidden()
        expect(p.locator('[data-code="cycle-trap"]')).to_have_count(0)
        expect(p.locator('[data-code="cycle-exit"]')).to_be_visible()
        p.locator("#nodes button").filter(has_text="Arsip lokal").click()
        p.once("dialog", lambda dialog: dialog.accept())
        self.dialog_button("Hapus").click()
        expect(p.locator("#verdict")).to_contain_text("Struktur lolos")
        expect(p.locator("#check-meta")).to_have_text("6 dari 6 terjangkau · 6 punya jalur ke Selesai")
        self.shot("hasil.jpg")
        with p.expect_download() as event:
            self.button("Unduh draw.io").click()
        self.assertEqual(event.value.suggested_filename, "cekalur.drawio")
        xml = fromstring(event.value.path().read_bytes())
        self.assertEqual(len(xml.findall(".//mxCell[@vertex='1']")), 6)
        repair = xml.find(".//mxCell[@id='e6']")
        self.assertEqual((repair.get("source"), repair.get("target"), repair.get("value")), ("n5", "n3", "Periksa lagi"))
        p.reload()
        expect(p.locator("#verdict")).to_contain_text("Struktur lolos")

    def test_invalid_import_keeps_project_and_two_tabs_only_one_writer(self):
        p = self.page
        self.demo()
        p.once("dialog", lambda dialog: dialog.accept())
        p.locator("#file").set_input_files({
            "name": "rusak.json", "mimeType": "application/json",
            "buffer": json.dumps({"version": 1, "name": "Rusak", "nodes": [], "edges": [
                {"id": "e1", "source": "n1", "target": "n2", "label": ""}
            ]}).encode(),
        })
        expect(p.locator("#notice")).to_contain_text("dua simpul")
        expect(p.locator("#name")).to_have_value(re.compile("Contoh fiktif"))
        self.shot("validasi.jpg")

        other = self.context.new_page()
        other.goto(self.url)
        expect(other.locator("#rename")).to_be_enabled()
        p.locator("#name").fill("Revisi pertama")
        p.locator("#rename").click()
        expect(p.locator("#notice")).to_contain_text("Nama proyek disimpan")
        other.locator("#name").fill("Revisi tab kedua")
        other.locator("#rename").click()
        expect(other.locator("#notice")).to_contain_text("tab lain")
        other.locator("#reload").click()
        expect(other.locator("#name")).to_have_value("Revisi pertama")

    def test_create_from_scratch_keyboard_and_mobile(self):
        p = self.page
        p.set_viewport_size({"width": 390, "height": 844})
        self.button("Tambah simpul").click()
        self.dialog_button("Simpan").click()
        expect(p.locator("#dialog-error")).to_contain_text("Judul simpul")
        p.locator("#node-title").fill("Buka daftar")
        self.dialog_button("Simpan").click()
        expect(p.locator("#node-count")).to_have_text("1")
        self.button("Tambah simpul").click()
        p.locator("#node-title").fill("Selesai membuka")
        p.locator("#kind").select_option("end")
        self.dialog_button("Simpan").click()
        expect(p.locator("#node-count")).to_have_text("2")
        self.button("Tambah panah").click()
        self.dialog_button("Simpan").click()
        expect(p.locator("#verdict")).to_contain_text("Struktur lolos")
        for width in (390, 320):
            p.set_viewport_size({"width": width, "height": 844})
            self.assertLessEqual(p.evaluate("document.documentElement.scrollWidth"), width)
        p.set_viewport_size({"width": 390, "height": 844})
        self.shot("ponsel.jpg")


if __name__ == "__main__":
    unittest.main(verbosity=2)
