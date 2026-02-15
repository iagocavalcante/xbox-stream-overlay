import os
import tempfile
import time
from unittest.mock import patch, MagicMock
from widget_capturer import WidgetCapturer


def test_capturer_saves_screenshot(tmp_path):
    output_path = str(tmp_path / "qrcode.png")
    mock_page = MagicMock()
    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page
    mock_pw = MagicMock()
    mock_pw.chromium.launch.return_value = mock_browser

    with patch("widget_capturer.sync_playwright") as mock_sync:
        mock_sync.return_value.__enter__ = MagicMock(return_value=mock_pw)
        mock_sync.return_value.__exit__ = MagicMock(return_value=False)

        capturer = WidgetCapturer(
            widget_url="https://widget.alertpix.live/qrcode/test",
            output_path=output_path,
            refresh_interval=30,
        )
        capturer._capture_once(mock_pw)

        mock_page.goto.assert_called_once_with(
            "https://widget.alertpix.live/qrcode/test",
            wait_until="networkidle",
        )
        mock_page.screenshot.assert_called_once()


def test_capturer_thread_lifecycle(tmp_path):
    output_path = str(tmp_path / "qrcode.png")
    capturer = WidgetCapturer(
        widget_url="https://example.com",
        output_path=output_path,
        refresh_interval=1,
    )
    assert capturer._running is False
