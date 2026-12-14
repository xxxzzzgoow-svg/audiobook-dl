import io
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from mutagen.easyid3 import EasyID3
from mutagen.easymp4 import EasyMP4
from mutagen.id3 import ID3
from mutagen.mp3 import HeaderNotFoundError, MP3
from mutagen.mp4 import MP4

from audiobookdl import AudiobookMetadata, Chapter, Cover
from audiobookdl.output.metadata import add_chapters, add_metadata, embed_cover


def _require_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not installed")


def _silent(path: Path, codec_args: list[str]) -> None:
    _require_ffmpeg()
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
         "-t", "0.4", *codec_args, str(path)],
        check=True, capture_output=True,
    )


def _jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 20, 30)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_mp3_tagger_rejects_mpeg4_bytes(tmp_path: Path):
    """The crash in #35: MP3() cannot sync to a frame in an MPEG-4 file."""
    source = tmp_path / "book.m4a"
    _silent(source, ["-c:a", "aac"])
    copied = tmp_path / "book.mp3"
    shutil.copy(source, copied)
    with pytest.raises(HeaderNotFoundError):
        MP3(copied)


def test_mp3_metadata_and_cover_without_existing_header(tmp_path: Path):
    path = tmp_path / "book.mp3"
    _silent(path, ["-q:a", "9"])
    add_metadata(str(path), AudiobookMetadata("Real MP3"))
    assert EasyID3(path)["title"] == ["Real MP3"]
    # Drop the tag metadata just wrote, then embed a cover into a headerless MP3 (#60).
    ID3(path).delete(path)
    embed_cover(str(path), Cover(_jpeg(), "jpg"))
    assert ID3(path).getall("APIC")


def test_mpeg4_file_named_mp3_is_tagged_as_mp4(tmp_path: Path):
    source = tmp_path / "book.m4a"
    _silent(source, ["-c:a", "aac"])
    copied = tmp_path / "book.mp3"
    shutil.copy(source, copied)
    add_metadata(str(copied), AudiobookMetadata("Not MPEG"))
    assert EasyMP4(copied)["title"] == ["Not MPEG"]
    embed_cover(str(copied), Cover(_jpeg(), "jpg"))
    assert MP4(copied).get("covr")


def test_unrecognized_mp3_does_not_raise(tmp_path: Path):
    path = tmp_path / "empty.mp3"
    path.write_bytes(b"not audio")
    add_metadata(str(path), AudiobookMetadata("Nope"))
    embed_cover(str(path), Cover(_jpeg(), "jpg"))


def test_real_mp3_chapters_stay_id3(tmp_path: Path, monkeypatch):
    path = tmp_path / "book.mp3"
    _silent(path, ["-q:a", "9"])
    add_metadata(str(path), AudiobookMetadata("Real MP3"))
    monkeypatch.chdir(tmp_path)
    add_chapters(str(path), [Chapter(0, "Start"), Chapter(200, "Next")])
    assert ID3(path).getall("CHAP")


def test_chapters_on_mpeg4_named_mp3_do_not_crash(tmp_path: Path, monkeypatch):
    source = tmp_path / "book.m4a"
    _silent(source, ["-c:a", "aac"])
    copied = tmp_path / "book.mp3"
    shutil.copy(source, copied)
    monkeypatch.chdir(tmp_path)
    add_chapters(str(copied), [Chapter(0, "Start"), Chapter(100, "Next")])
    assert copied.stat().st_size > 0
