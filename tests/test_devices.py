from unittest.mock import patch, MagicMock
from devices import list_avfoundation_devices, find_iphone_device

SAMPLE_FFMPEG_OUTPUT = """[AVFoundation indev @ 0x1] AVFoundation video devices:
[AVFoundation indev @ 0x1] [0] FaceTime HD Camera
[AVFoundation indev @ 0x1] [1] iPhone de Iago
[AVFoundation indev @ 0x1] AVFoundation audio devices:
[AVFoundation indev @ 0x1] [0] MacBook Pro Microphone
[AVFoundation indev @ 0x1] [1] iPhone de Iago
"""


def test_list_devices_parses_output():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        video, audio = list_avfoundation_devices()
        assert ("1", "iPhone de Iago") in video
        assert ("0", "FaceTime HD Camera") in video
        assert ("1", "iPhone de Iago") in audio


def test_find_iphone_device():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        video_idx, audio_idx = find_iphone_device("iPhone")
        assert video_idx == "1"
        assert audio_idx == "1"


def test_find_iphone_not_found():
    with patch("devices.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stderr=SAMPLE_FFMPEG_OUTPUT)
        result = find_iphone_device("iPad")
        assert result is None
