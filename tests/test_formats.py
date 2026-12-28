import pytest

from reels_downloader.formats import frame_size, needs_probe, select, short_side
from reels_downloader.models import MediaInfo

# What ffprobe reports for Facebook's unlabelled files in the captured lists.
REEL = {"sd": MediaInfo(360, 640, "h264", True), "hd": MediaInfo(720, 1280, "h264", True)}
SILENT = {"sd": MediaInfo(360, 636, "h264", False), "hd": MediaInfo(480, 848, "h264", False)}


def fmt(format_id, width=720, height=1280, **extra):
    base = {"format_id": format_id, "width": width, "height": height, "protocol": "https"}
    return {**base, "vcodec": "avc1", "acodec": "none", **extra}


def track(format_id, **extra):
    base = {"format_id": format_id, "vcodec": "none", "acodec": "mp4a.40.2", "protocol": "https"}
    return {**base, "abr": 128, **extra}


@pytest.mark.parametrize(
    ("quality", "size", "video_id"),
    [(480, (480, 854), "135"), (720, (720, 1280), "136"), (1080, (1080, 1920), "137")],
)
def test_youtube_sample(load_formats, quality, size, video_id):
    chosen = select(load_formats("youtube_default"), quality)
    assert (chosen.width, chosen.height) == size
    assert chosen.video["format_id"] == video_id
    assert (chosen.codec, chosen.language) == ("H.264", "en-US")


@pytest.mark.parametrize(
    ("quality", "size", "video_id"),
    [(480, (854, 364), "135"), (720, (1280, 546), "136"), (1080, (1920, 818), "137")],
)
def test_wide_film_gives_the_size_youtube_uses_that_name_for(load_formats, quality, size, video_id):
    chosen = select(load_formats("youtube_wide"), quality, measure=frame_size)
    assert (chosen.width, chosen.height) == size
    assert (chosen.video["format_id"], chosen.codec) == (video_id, "H.264")
    assert chosen.quality == quality


@pytest.mark.parametrize(
    ("width", "height", "size"),
    [
        (1920, 1080, 1080),
        (854, 480, 480),
        (426, 240, 240),
        (426, 182, 240),
        (1280, 534, 720),
        (1440, 1080, 1080),
        (320, 240, 240),
        (1080, 1080, 1080),
        (1080, 1920, 1080),
        (480, 854, 480),
        (608, 1080, 608),
        (864, 1920, 1080),
    ],
)
def test_frame_size_matches_the_names_youtube_uses(width, height, size):
    assert frame_size(width, height) == size


def test_size_is_the_short_side_unless_told_otherwise():
    formats = [fmt("tall", 720, 1600), fmt("small", 540, 1200), track("a")]
    assert select(formats, 720).quality == short_side(720, 1600) == 720


def test_youtube_ignores_volume_compressed_audio(load_formats):
    chosen = select(load_formats("youtube_default"), 720)
    assert "drc" not in chosen.audio["format_id"]
    assert chosen.audio["acodec"].startswith("mp4a")


@pytest.mark.parametrize("quality", [480, 720, 1080])
def test_combined_files_use_the_original_language(load_formats, quality):
    chosen = select(load_formats("youtube_web_embedded"), quality)
    assert chosen.audio is None
    assert chosen.language == "en-US"
    assert chosen.quality == quality


@pytest.mark.parametrize(
    ("quality", "size", "codec"),
    [(480, (540, 960), "AV1"), (720, (720, 1280), "H.264"), (1080, (1080, 1920), "AV1")],
)
def test_facebook_sample(load_formats, quality, size, codec):
    chosen = select(load_formats("facebook_reel"), quality, REEL)
    assert (chosen.width, chosen.height) == size
    assert chosen.codec == codec
    assert chosen.has_audio


def test_facebook_works_when_probing_fails(load_formats):
    chosen = select(load_formats("facebook_reel"), 720)
    assert (chosen.quality, chosen.codec, chosen.has_audio) == (720, "AV1", True)


def test_facebook_only_unlabelled_files_need_probing(load_formats):
    names = [f["format_id"] for f in load_formats("facebook_reel") if needs_probe(f)]
    assert names == ["sd", "hd"]


def test_silent_reel_is_selected_without_audio(load_formats):
    chosen = select(load_formats("facebook_silent"), 720, SILENT)
    assert (chosen.quality, chosen.has_audio, chosen.audio) == (480, False, None)


def test_sound_is_kept_when_only_combined_files_have_it():
    formats = [fmt("silent", 1080, 1920), fmt("sound", acodec="mp4a")]
    chosen = select(formats, 1080)
    assert (chosen.video["format_id"], chosen.has_audio) == ("sound", True)


def test_size_beats_codec():
    formats = [fmt("h264-720"), fmt("av1-1080", 1080, 1920, vcodec="av01"), track("a")]
    assert select(formats, 1080).video["format_id"] == "av1-1080"


def test_square_and_landscape_use_the_short_side():
    formats = [fmt("square", 720, 720), fmt("wide", 1920, 1080), track("a")]
    assert select(formats, 720).video["format_id"] == "square"
    assert select(formats, 1080).video["format_id"] == "wide"


def test_never_goes_far_above_the_request():
    formats = [fmt("360", 360, 640), fmt("720"), track("a")]
    assert select(formats, 480).video["format_id"] == "360"


def test_smallest_is_used_when_everything_is_larger():
    formats = [fmt("1080", 1080, 1920), fmt("720"), track("a")]
    assert select(formats, 480).video["format_id"] == "720"


def test_sdr_and_https_are_preferred():
    formats = [
        fmt("hdr", dynamic_range="HDR10", tbr=9000),
        fmt("hls", protocol="m3u8_native", tbr=5000),
        fmt("best", tbr=2000),
        fmt("low", tbr=1000),
        track("a"),
    ]
    assert select(formats, 720).video["format_id"] == "best"


def test_original_language_beats_codec_and_bitrate():
    formats = [
        fmt("video"),
        track("dub", language="ar", language_preference=-1, abr=256),
        track("original", acodec="opus", language="en", language_preference=10, abr=64),
    ]
    assert select(formats, 720).audio["format_id"] == "original"


@pytest.mark.parametrize(
    ("ranks", "confirmed"), [((-1, -1), False), ((5, -1), False), ((10, -1), True)]
)
def test_unmarked_languages_are_flagged(ranks, confirmed):
    tracks = [
        track(str(i), language=name, language_preference=rank)
        for i, (name, rank) in enumerate(zip(("en", "ar"), ranks, strict=True))
    ]
    assert select([fmt("v"), *tracks], 720).language_confirmed is confirmed


def test_a_single_language_needs_no_marker():
    assert select([fmt("v"), track("a", language="en")], 720).language_confirmed


def test_nothing_to_select():
    assert select([], 720) is None
    assert select([track("a")], 720) is None


def test_merged_format_for_ytdlp():
    chosen = select([fmt("v"), track("a")], 720)
    merged = chosen.as_format()
    assert merged["format_id"] == "v+a"
    assert merged["requested_formats"] == [chosen.video, chosen.audio]
