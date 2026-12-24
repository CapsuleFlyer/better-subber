from lookahead_subs.audio import SAMPLE_RATE, build_ffmpeg_cmd


def test_ffmpeg_command_shape():
    cmd = build_ffmpeg_cmd("/v/a.mkv", 12.5, 30, 1)
    assert cmd[0] == "ffmpeg"
    assert cmd[cmd.index("-ss") + 1] == "12.500"
    assert cmd[cmd.index("-t") + 1] == "30.000"
    assert cmd[cmd.index("-i") + 1] == "/v/a.mkv"
    assert cmd[cmd.index("-map") + 1] == "0:a:1"
    assert cmd[cmd.index("-ar") + 1] == str(SAMPLE_RATE)
    assert cmd[-3:] == ["-f", "s16le", "-"]


def test_seek_is_before_input_for_fast_seeking():
    cmd = build_ffmpeg_cmd("v.mkv", 5, 10, 0)
    assert cmd.index("-ss") < cmd.index("-i")
