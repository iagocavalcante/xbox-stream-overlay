import threading
import time
import logging
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)


class WidgetCapturer:
    def __init__(self, widget_url: str, output_path: str, refresh_interval: int = 30,
                 width: int = 400, height: int = 400):
        self.widget_url = widget_url
        self.output_path = output_path
        self.refresh_interval = refresh_interval
        self.width = width
        self.height = height
        self._running = False
        self._thread = None

    def _loop(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": self.width, "height": self.height})
            page.goto(self.widget_url, wait_until="networkidle")
            logger.info("Widget browser opened: %s", self.widget_url)

            while self._running:
                try:
                    page.screenshot(path=self.output_path, omit_background=True)
                    logger.debug("Widget screenshot saved to %s", self.output_path)
                except Exception as e:
                    logger.error("Failed to capture widget: %s", e)
                    try:
                        page.reload(wait_until="networkidle")
                    except Exception:
                        pass
                time.sleep(self.refresh_interval)

            browser.close()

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
