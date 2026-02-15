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

OVERLAY_PATH = os.path.join(os.path.dirname(__file__), "overlay_qrcode.png")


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

    # Find iPhone device
    result = find_iphone_device(cfg["capture"]["iphone_name"])
    if result is None:
        logger.error(
            "iPhone '%s' not found. Connect via USB and trust the Mac.",
            cfg["capture"]["iphone_name"],
        )
        logger.info("Available devices:")
        cmd_list_devices()
        sys.exit(1)

    video_device, audio_device = result
    logger.info("Found iPhone — video: [%s], audio: [%s]", video_device, audio_device)

    # Start widget capturer
    capturer = WidgetCapturer(
        widget_url=cfg["alertpix"]["widget_url"],
        output_path=OVERLAY_PATH,
        refresh_interval=cfg["alertpix"]["refresh_interval"],
    )
    capturer.start()

    # Wait for first screenshot
    logger.info("Waiting for first QR code capture...")
    for _ in range(30):
        if os.path.exists(OVERLAY_PATH):
            break
        time.sleep(1)
    else:
        logger.error("Timed out waiting for QR code screenshot")
        capturer.stop()
        sys.exit(1)

    # Build RTMP URL
    rtmp_url = f"{cfg['twitch']['server']}/{cfg['twitch']['stream_key']}"

    # Start stream pipeline
    pipeline = StreamPipeline(
        video_device=video_device,
        audio_device=audio_device or video_device,
        overlay_path=OVERLAY_PATH,
        rtmp_url=rtmp_url,
        fps=cfg["capture"]["fps"],
        bitrate=cfg["capture"]["bitrate"],
        overlay_size=cfg["overlay"]["size"],
        overlay_margin=cfg["overlay"]["margin"],
        overlay_position=cfg["overlay"]["position"],
    )
    pipeline.start()
    logger.info("Streaming to Twitch! Press Ctrl+C to stop.")

    # Handle graceful shutdown
    def shutdown(sig, frame):
        logger.info("Shutting down...")
        pipeline.stop()
        capturer.stop()
        if os.path.exists(OVERLAY_PATH):
            os.remove(OVERLAY_PATH)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Keep alive
    while pipeline.is_running():
        time.sleep(1)

    logger.warning("FFmpeg process exited unexpectedly")
    capturer.stop()


def cli():
    parser = argparse.ArgumentParser(description="Xbox Stream Overlay — QR Code for AlertPix")
    parser.add_argument("--config", "-c", default="config.yaml", help="Path to config file")
    parser.add_argument("--list-devices", action="store_true", help="List AVFoundation devices")

    args = parser.parse_args()

    if args.list_devices:
        cmd_list_devices()
    else:
        cmd_stream(args.config)


if __name__ == "__main__":
    cli()
