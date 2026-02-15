import threading
import time
import logging
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class WidgetCapturer:
    def __init__(self, widget_url: str, output_path: str, refresh_interval: int = 30):
        self.widget_url = widget_url
        self.output_path = output_path
        self.refresh_interval = refresh_interval
        self._running = False
        self._thread = None

    def _capture_once(self, pw):
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 400, "height": 400})
        page.goto(self.widget_url, wait_until="networkidle")
        page.screenshot(path=self.output_path, omit_background=True)
        browser.close()
        logger.info("QR code screenshot saved to %s", self.output_path)

    def _loop(self):
        with sync_playwright() as pw:
            while self._running:
                try:
                    self._capture_once(pw)
                except Exception as e:
                    logger.error("Failed to capture widget: %s", e)
                time.sleep(self.refresh_interval)

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("Widget capturer started (interval: %ds)", self.refresh_interval)

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Widget capturer stopped")
