import subprocess
import logging

logger = logging.getLogger(__name__)

POSITION_MAP = {
    "top-right": "main_w-overlay_w-{margin}:{margin}",
    "top-left": "{margin}:{margin}",
    "bottom-right": "main_w-overlay_w-{margin}:main_h-overlay_h-{margin}",
    "bottom-left": "{margin}:main_h-overlay_h-{margin}",
}


def build_ffmpeg_command(
    video_device: str,
    audio_device: str,
    overlay_path: str,
    rtmp_url: str,
    fps: int,
    bitrate: str,
    overlay_size: int,
    overlay_margin: int,
    overlay_position: str,
) -> list[str]:
    pos_template = POSITION_MAP.get(overlay_position, POSITION_MAP["top-right"])
    pos = pos_template.format(margin=overlay_margin)

    filter_complex = (
        f"[1:v]scale={overlay_size}:{overlay_size}[qr];"
        f"[0:v][qr]overlay={pos}"
    )

    return [
        "ffmpeg",
        "-f", "avfoundation",
        "-framerate", str(fps),
        "-i", f"{video_device}:{audio_device}",
        "-stream_loop", "-1",
        "-i", overlay_path,
        "-filter_complex", filter_complex,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-b:v", bitrate,
        "-maxrate", bitrate,
        "-bufsize", f"{int(bitrate.replace('k', '')) * 2}k",
        "-pix_fmt", "yuv420p",
        "-g", str(fps * 2),
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-f", "flv",
        rtmp_url,
    ]


class StreamPipeline:
    def __init__(self, **kwargs):
        self._kwargs = kwargs
        self._process = None

    def start(self):
        cmd = build_ffmpeg_command(**self._kwargs)
        logger.info("Starting FFmpeg: %s", " ".join(cmd))
        self._process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        logger.info("FFmpeg started (PID: %d)", self._process.pid)

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def stop(self):
        if self._process:
            self._process.terminate()
            self._process.wait(timeout=10)
            logger.info("FFmpeg stopped")
