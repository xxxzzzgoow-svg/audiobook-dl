from . import id3, mp4, ffmpeg
from audiobookdl import logging, Chapter, AudiobookMetadata, Cover
from audiobookdl.utils import program_in_path

import os
from typing import Sequence

from mutagen import File as MutagenFile
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4

def _tag_kind(filepath: str) -> str:
    """Return ``id3`` or ``mp4`` from file contents, or ``""`` if unknown.

    A ``.mp3`` name is not treated as MPEG. ``MP3()`` raises
    ``HeaderNotFoundError`` when the container is something else (#35).
    """
    try:
        audio = MutagenFile(filepath)
    except Exception:
        audio = None
    if isinstance(audio, MP3):
        return "id3"
    if isinstance(audio, MP4):
        return "mp4"
    # Keep the extension fallback for mp4 containers mutagen could not open.
    if mp4.is_mp4_file(filepath):
        return "mp4"
    return ""


def add_metadata(filepath: str, metadata: AudiobookMetadata):
    """Adds metadata to the given audio file"""
    kind = _tag_kind(filepath)
    if kind == "id3":
        id3.add_id3_metadata(filepath, metadata)
    elif kind == "mp4":
        mp4.add_mp4_metadata(filepath, metadata)
    else:
        logging.debug("Could not add any metadata")


def embed_cover(filepath: str, cover: Cover):
    """Embeds an image into the given audio file"""
    kind = _tag_kind(filepath)
    if kind == "id3":
        id3.embed_id3_cover(filepath, cover)
    elif kind == "mp4":
        mp4.embed_mp4_cover(filepath, cover)
    else:
        logging.debug("Could not embed cover")


def add_chapters(filepath: str, chapters: Sequence[Chapter]):
    """Adds chapters to the given audio file"""
    if _tag_kind(filepath) == "id3":
        id3.add_id3_chapters(filepath, chapters)
    elif program_in_path("ffmpeg"):
        ffmpeg.add_chapters_ffmpeg(filepath, chapters)
    else:
        if logging.debug_mode:
            logging.debug("Could not add chapters")
        else:
            filetype = os.path.splitext(filepath)[1][1:]
            logging.print_error_file("chapters_add", filetype=filetype)
