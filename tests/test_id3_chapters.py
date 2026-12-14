import shutil
import subprocess
from pathlib import Path

import pytest
from mutagen.id3 import CTOC, CTOCFlags, ID3

from audiobookdl import AudiobookMetadata, Chapter
from audiobookdl.output.metadata import add_metadata
from audiobookdl.output.metadata.id3 import add_id3_chapters


def _mp3_with_tag(tmp_path: Path) -> bytes:
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg is not installed")
    path = tmp_path / "source.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
         "-t", "0.4", "-q:a", "9", str(path)],
        check=True, capture_output=True,
    )
    add_metadata(str(path), AudiobookMetadata("Book"))
    return path.read_bytes()


def _toc_leaves(audio: ID3) -> list[str]:
    frames = {frame.element_id: frame for frame in audio.getall("CTOC")}
    top = [frame for frame in frames.values() if int(frame.flags) & int(CTOCFlags.TOP_LEVEL)]
    assert len(top) == 1
    leaves: list[str] = []

    def walk(frame: CTOC) -> None:
        assert len(frame.child_element_ids) <= 255
        for child in frame.child_element_ids:
            nested = frames.get(child)
            if nested is not None:
                walk(nested)
            else:
                leaves.append(child)

    walk(top[0])
    return leaves


def test_single_ctoc_with_256_children_cannot_be_saved(tmp_path: Path):
    """Mutagen stores the child count in one byte (#19)."""
    path = tmp_path / "book.mp3"
    path.write_bytes(_mp3_with_tag(tmp_path))
    audio = ID3(path)
    audio.add(CTOC(
        element_id="toc",
        flags=CTOCFlags.TOP_LEVEL | CTOCFlags.ORDERED,
        child_element_ids=[f"chp{index}" for index in range(256)],
    ))
    with pytest.raises(ValueError, match="bytes must be in range"):
        audio.save()


@pytest.mark.parametrize("count", [3, 255, 256, 300])
def test_chapters_over_255_get_a_split_table_of_contents(tmp_path: Path, count: int):
    path = tmp_path / f"{count}.mp3"
    path.write_bytes(_mp3_with_tag(tmp_path))
    chapters = [Chapter(index * 10, f"Chapter {index}") for index in range(count)]
    add_id3_chapters(str(path), chapters)
    audio = ID3(path)
    assert len(audio.getall("CHAP")) == count
    assert _toc_leaves(audio) == [f"chp{index}" for index in range(1, count + 1)]
