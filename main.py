# main.py
import argparse
import logging
import os
import signal
import sys
import time

from config import load_config, ConfigError
from devices import list_avfoundation_devices, find_iphone_device
from widget_capturer import WidgetCapturer
from streamer import StreamPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(__file__)


def cmd_list_devices():
    video, audio = list_avfoundation_devices()
    print("\nVideo devices:")
    for idx, name in video:
        print(f"  [{idx}] {name}")
    print("\nAudio devices:")
    for idx, name in audio:
        print(f"  [{idx}] {name}")


def cmd_stream(config_path: str):
    try:
        cfg = load_config(config_path)
    except ConfigError as e:
        logger.error("Config error: %s", e)
        sys.exit(1)

    capture = cfg["capture"]
    source = capture["source"]
    mac_audio = capture.get("mac_audio_device", "")

    # Resolve video/audio devices based on source mode
    if source == "screen":
        screen_device = capture["screen_device"]
        logger.info("Screen capture mode — device: %s, audio: %s",
                     screen_device, mac_audio or "(none)")
        pipeline_kwargs = dict(
            source="screen",
            screen_device=screen_device,
            mac_audio_device=mac_audio,
        )
    else:
        # iPhone mode — use explicit indices if provided, otherwise auto-detect
        if capture.get("video_device"):
            video_device = capture["video_device"]
            audio_device = capture.get("audio_device", video_device)
            logger.info("Using configured devices — video: [%s], audio: [%s]",
                         video_device, audio_device)
        else:
            result = find_iphone_device(capture.get("iphone_name", "iPhone"))
            if result is None:
                logger.error("iPhone not found. Connect via USB and trust the Mac.")
                logger.info("Available devices:")
                cmd_list_devices()
                sys.exit(1)
            video_device, audio_device = result
            logger.info("Found iPhone — video: [%s], audio: [%s]",
                         video_device, audio_device)

        pipeline_kwargs = dict(
            source="iphone",
            video_device=video_device,
            audio_device=audio_device or video_device,
            mac_audio_device=mac_audio,
        )

    # Start widget capturers
    capturers = []
    overlay_paths = []
    for i, widget in enumerate(cfg["widgets"]):
        name = widget.get("name", f"widget_{i}")
        overlay_path = os.path.join(BASE_DIR, f"overlay_{name}.png")
        overlay_paths.append(overlay_path)

        capturer = WidgetCapturer(
            widget_url=widget["url"],
            output_path=overlay_path,
            refresh_interval=widget["refresh_interval"],
            width=widget["width"],
            height=widget["height"],
        )
        capturer.start()
        capturers.append(capturer)
        logger.info("Widget '%s' capturer started (%dx%d, every %ds)",
                     name, widget["width"], widget["height"], widget["refresh_interval"])

    # Wait for first screenshot of each widget
    logger.info("Waiting for widget captures...")
    for path in overlay_paths:
        for _ in range(30):
            if os.path.exists(path):
                break
            time.sleep(1)
        else:
            logger.error("Timed out waiting for widget screenshot: %s", path)
            for c in capturers:
                c.stop()
            sys.exit(1)

    # Build overlay list for FFmpeg
    overlays = []
    for i, widget in enumerate(cfg["widgets"]):
        overlays.append({
            "path": overlay_paths[i],
            "width": widget["width"],
            "height": widget["height"],
            "position": widget["position"],
            "margin": widget["margin"],
        })

    # Build RTMP URL
    rtmp_url = f"{cfg['twitch']['server']}/{cfg['twitch']['stream_key']}"

    # Start stream pipeline
    pipeline = StreamPipeline(
        overlays=overlays,
        rtmp_url=rtmp_url,
        fps=capture["fps"],
        bitrate=capture["bitrate"],
        **pipeline_kwargs,
    )
    pipeline.start()
    logger.info("Streaming to Twitch! Press Ctrl+C to stop. Send SIGUSR1 to restart FFmpeg.")

    # Handle SIGUSR1 for manual restart
    def handle_restart(sig, frame):
        logger.info("Received SIGUSR1 — restarting stream")
        pipeline.restart()

    signal.signal(signal.SIGUSR1, handle_restart)

    # Handle graceful shutdown
    def shutdown(sig, frame):
        logger.info("Shutting down...")
        pipeline.stop()
        for c in capturers:
            c.stop()
        for path in overlay_paths:
            if os.path.exists(path):
                os.remove(path)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Keep alive — the watchdog inside StreamPipeline handles auto-restart
    while True:
        if pipeline.is_running():
            time.sleep(1)
        else:
            # Process exited but watchdog may restart it; wait briefly
            time.sleep(2)
            if not pipeline.is_running():
                logger.warning("FFmpeg process exited and did not restart")
                break

    for c in capturers:
        c.stop()


def cli():
    parser = argparse.ArgumentParser(description="Xbox Stream Overlay — AlertPix widgets")
    parser.add_argument("--config", "-c", default="config.yaml", help="Path to config file")
    parser.add_argument("--list-devices", action="store_true", help="List AVFoundation devices")

    args = parser.parse_args()

    if args.list_devices:
        cmd_list_devices()
    else:
        cmd_stream(args.config)


if __name__ == "__main__":
    cli()
