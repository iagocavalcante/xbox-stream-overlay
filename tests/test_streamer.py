from unittest.mock import patch, MagicMock
from streamer import build_ffmpeg_command, StreamPipeline


def test_build_ffmpeg_command_top_right():
    cmd = build_ffmpeg_command(
        video_device="1",
        audio_device="1",
        overlay_path="/tmp/qr.png",
        rtmp_url="rtmp://live.twitch.tv/app/live_abc",
        fps=30,
        bitrate="4500k",
        overlay_size=150,
        overlay_margin=20,
        overlay_position="top-right",
    )
    assert "avfoundation" in cmd
    assert "1:1" in cmd
    assert "/tmp/qr.png" in cmd
    assert "rtmp://live.twitch.tv/app/live_abc" in cmd
    assert "overlay=" in " ".join(cmd)


def test_build_ffmpeg_command_bottom_right():
    cmd = build_ffmpeg_command(
        video_device="0",
        audio_device="0",
        overlay_path="/tmp/qr.png",
        rtmp_url="rtmp://live.twitch.tv/app/live_abc",
        fps=30,
        bitrate="4500k",
        overlay_size=150,
        overlay_margin=20,
        overlay_position="bottom-right",
    )
    joined = " ".join(cmd)
    assert "main_h-overlay_h" in joined


def test_stream_pipeline_start_stop():
    with patch("streamer.subprocess.Popen") as mock_popen:
        mock_proc = MagicMock()
        mock_proc.poll.return_value = None
        mock_popen.return_value = mock_proc

        pipeline = StreamPipeline(
            video_device="1",
            audio_device="1",
            overlay_path="/tmp/qr.png",
            rtmp_url="rtmp://live.twitch.tv/app/live_abc",
            fps=30,
            bitrate="4500k",
            overlay_size=150,
            overlay_margin=20,
            overlay_position="top-right",
        )
        pipeline.start()
        assert pipeline.is_running()
        pipeline.stop()
        mock_proc.terminate.assert_called_once()
