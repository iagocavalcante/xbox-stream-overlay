import subprocess
import logging
import threading
import time

logger = logging.getLogger(__name__)

POSITION_MAP = {
    "top-right": "main_w-overlay_w-{margin}:{margin}",
    "top-left": "{margin}:{margin}",
    "bottom-right": "main_w-overlay_w-{margin}:main_h-overlay_h-{margin}",
    "bottom-left": "{margin}:main_h-overlay_h-{margin}",
}


def build_ffmpeg_command(
    overlays: list[dict],
    rtmp_url: str,
    fps: int,
    bitrate: str,
    source: str = "iphone",
    video_device: str = "",
    audio_device: str = "",
    mac_audio_device: str = "",
    screen_device: str = "Capture screen 0",
) -> list[str]:
    cmd = ["ffmpeg", "-y"]

    if source == "screen":
        # Screen capture: video from screen, audio from BlackHole only
        cmd.extend([
            "-f", "avfoundation",
            "-framerate", str(fps),
            "-i", f"{screen_device}:none",
        ])
        if mac_audio_device:
            cmd.extend([
                "-f", "avfoundation",
                "-i", f":{mac_audio_device}",
            ])
    else:
        # iPhone mode: video+audio from USB device
        cmd.extend([
            "-f", "avfoundation",
            "-framerate", str(fps),
            "-i", f"{video_device}:{audio_device}",
        ])
        if mac_audio_device:
            cmd.extend([
                "-f", "avfoundation",
                "-i", f":{mac_audio_device}",
            ])

    # Add each overlay as an input — use image2 loop so FFmpeg re-reads from disk
    for overlay in overlays:
        cmd.extend([
            "-f", "image2",
            "-loop", "1",
            "-framerate", "1",
            "-i", overlay["path"],
        ])

    # Build filter chain: overlay each widget onto the video
    filters = []

    # Determine input index offset
    if source == "screen":
        overlay_input_offset = 2 if mac_audio_device else 1
    else:
        overlay_input_offset = 2 if mac_audio_device else 1

    for i, overlay in enumerate(overlays):
        input_idx = i + overlay_input_offset
        width = overlay.get("width", 150)
        height = overlay.get("height", 150)
        margin = overlay.get("margin", 20)
        position = overlay.get("position", "top-right")

        pos_template = POSITION_MAP.get(position, POSITION_MAP["top-right"])
        pos = pos_template.format(margin=margin)

        label_in = f"[{input_idx}:v]"
        label_scaled = f"[ov{i}]"
        label_base = "[0:v]" if i == 0 else f"[tmp{i-1}]"
        label_out = f"[tmp{i}]" if i < len(overlays) - 1 else ""

        filters.append(f"{label_in}scale={width}:{height}{label_scaled}")
        filters.append(f"{label_base}{label_scaled}overlay={pos}{label_out}")

    # Audio handling
    if source == "screen":
        # Screen mode: only BlackHole audio, no mixing needed
        if mac_audio_device:
            audio_map = ["-map", "1:a"]
        else:
            audio_map = ["-an"]
    else:
        # iPhone mode: mix iPhone audio + Mac audio if both present
        if mac_audio_device:
            filters.append("[0:a][1:a]amix=inputs=2:duration=longest:normalize=0[aout]")
            audio_map = ["-map", "[aout]"]
        else:
            audio_map = []

    cmd.extend(["-filter_complex", ";".join(filters)])
    cmd.extend(audio_map)

    cmd.extend([
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-b:v", bitrate,
        "-maxrate", bitrate,
        "-bufsize", f"{int(bitrate.replace('k', '')) * 2}k",
        "-pix_fmt", "yuv420p",
        "-g", str(fps * 2),
        "-c:a", "aac",
        "-b:a", "160k",
        "-ar", "48000",
        "-ac", "2",
        "-f", "flv",
        rtmp_url,
    ])

    return cmd


class StreamPipeline:
    MAX_RESTARTS = 5

    def __init__(self, watchdog_timeout: float = 10.0, **kwargs):
        self._kwargs = kwargs
        self._process = None
        self._watchdog_timeout = watchdog_timeout
        self._watchdog_thread = None
        self._stop_event = threading.Event()
        self._restart_count = 0

    def start(self):
        cmd = build_ffmpeg_command(**self._kwargs)
        safe_cmd = [c if not c.startswith("rtmp") else c.split("/")[0] + "//****" for c in cmd]
        logger.info("Starting FFmpeg: %s", " ".join(safe_cmd))
        self._stop_event.clear()
        self._process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        logger.info("FFmpeg started (PID: %d)", self._process.pid)
        self._start_watchdog()

    def _start_watchdog(self):
        self._watchdog_thread = threading.Thread(target=self._watchdog_loop, daemon=True)
        self._watchdog_thread.start()

    def _watchdog_loop(self):
        last_output_time = time.monotonic()
        while not self._stop_event.is_set() and self._process and self._process.poll() is None:
            # Try to read a line from stderr (FFmpeg progress goes here)
            try:
                line = self._process.stderr.readline()
                if line:
                    last_output_time = time.monotonic()
                    decoded = line.decode("utf-8", errors="replace").strip()
                    if decoded:
                        logger.info("FFmpeg: %s", decoded)
                else:
                    time.sleep(0.5)
            except Exception:
                time.sleep(0.5)

            elapsed = time.monotonic() - last_output_time
            if elapsed > self._watchdog_timeout:
                logger.warning("FFmpeg stalled (no output for %.0fs), restarting...", elapsed)
                self._do_restart()
                return

        # Process crashed — log remaining stderr and restart
        if not self._stop_event.is_set() and self._process:
            rc = self._process.poll()
            if rc is not None and rc != 0:
                remaining = self._process.stderr.read()
                if remaining:
                    for line in remaining.decode("utf-8", errors="replace").strip().splitlines()[-20:]:
                        logger.error("FFmpeg: %s", line)
                logger.error("FFmpeg exited with code %d, restarting...", rc)
                self._do_restart()

    def _do_restart(self):
        self._restart_count += 1
        if self._restart_count > self.MAX_RESTARTS:
            logger.error("FFmpeg exceeded max restarts (%d), giving up", self.MAX_RESTARTS)
            self._kill_process()
            return
        logger.info("Restarting FFmpeg (restart #%d/%d)...", self._restart_count, self.MAX_RESTARTS)
        self._kill_process()
        time.sleep(2)
        self.start()

    def _kill_process(self):
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=5)

    def restart(self):
        """Public restart method, e.g. triggered by SIGUSR1."""
        logger.info("Manual restart requested")
        self._stop_event.set()
        self._do_restart()

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def get_error(self) -> str:
        if self._process and self._process.stderr:
            return self._process.stderr.read().decode("utf-8", errors="replace")
        return ""

    def stop(self):
        self._stop_event.set()
        self._kill_process()
        logger.info("FFmpeg stopped")
