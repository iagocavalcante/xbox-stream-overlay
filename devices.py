import re
import subprocess


def list_avfoundation_devices() -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    result = subprocess.run(
        ["ffmpeg", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
        capture_output=True,
        text=True,
    )
    output = result.stderr

    video_devices = []
    audio_devices = []
    current = None

    for line in output.splitlines():
        if "video devices" in line.lower():
            current = video_devices
        elif "audio devices" in line.lower():
            current = audio_devices
        elif current is not None:
            match = re.search(r"\[(\d+)\]\s+(.+)", line)
            if match:
                current.append((match.group(1), match.group(2)))

    return video_devices, audio_devices


def find_iphone_device(name: str) -> tuple[str, str] | None:
    video_devices, audio_devices = list_avfoundation_devices()

    video_idx = None
    audio_idx = None

    for idx, dev_name in video_devices:
        if name.lower() in dev_name.lower():
            video_idx = idx
            break

    for idx, dev_name in audio_devices:
        if name.lower() in dev_name.lower():
            audio_idx = idx
            break

    if video_idx is None:
        return None

    return video_idx, audio_idx
