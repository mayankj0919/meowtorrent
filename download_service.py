"""High-level download service for the BitTorrent client.

This module is the boundary between the user interface and the low-level
torrent/peer code. A caller supplies a torrent path, an output path, and an
``on_progress`` callback; it never needs to know about trackers or peer
protocol messages.

The entry point, :func:`download_torrent`, is synchronous and blocking. When
wired up to a GUI, call it from a background thread so the window remains
responsive. Progress callbacks are invoked from that same worker thread, so
the GUI must marshal them to its main thread before updating widgets.

Progress events are plain dictionaries. For example::

    {
        "phase": "downloading",
        "completed_pieces": 42,
        "total_pieces": 200,
        "connected_peers": 8,
    }

The possible phases are ``"contacting_tracker"``, ``"downloading"``,
``"saving"``, ``"complete"``, and ``"error"``.
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Callable, Optional, Union

from connect_to_peer_async import download_from_peers_async
from get_peers import get_peers_from_tracker
from parser import bdecode

logger = logging.getLogger(__name__)

PathLike = Union[str, os.PathLike]
ProgressCallback = Callable[[dict], None]


class DownloadError(Exception):
    """User-facing error for invalid inputs or failed downloads."""


def _emit(on_progress: Optional[ProgressCallback], event: dict) -> None:
    if on_progress is None:
        return
    try:
        on_progress(event)
    except Exception:
        # A broken progress callback should not abort an otherwise valid download.
        logger.exception("Progress callback raised an exception")


def _validate_torrent(torrent_path: str) -> dict:
    """Check that the torrent is readable, complete, and single-file."""
    if not os.path.exists(torrent_path):
        raise DownloadError(f"Torrent file not found: {torrent_path}")
    if not os.path.isfile(torrent_path):
        raise DownloadError(f"Torrent path is not a file: {torrent_path}")

    try:
        with open(torrent_path, "rb") as f:
            raw = f.read()
    except OSError as exc:
        raise DownloadError(
            f"Could not read torrent file '{torrent_path}': {exc}"
        ) from exc

    if not raw:
        raise DownloadError(f"Torrent file is empty: {torrent_path}")

    try:
        decoded = bdecode(raw)
    except Exception as exc:
        raise DownloadError(f"Invalid torrent file '{torrent_path}': {exc}") from exc

    if not isinstance(decoded, dict):
        raise DownloadError(
            f"Invalid torrent file '{torrent_path}': expected a dictionary"
        )

    announce = decoded.get(b"announce")
    if not isinstance(announce, bytes):
        raise DownloadError("Torrent file is missing a valid 'announce' tracker URL.")
    try:
        announce.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DownloadError(
            "Torrent file has an invalid 'announce' tracker URL."
        ) from exc

    info = decoded.get(b"info")
    if not isinstance(info, dict):
        raise DownloadError("Torrent file is missing the 'info' metadata.")

    if b"files" in info:
        raise DownloadError(
            "Multi-file torrents are not supported yet. "
            "Please choose a single-file torrent."
        )

    if b"length" not in info:
        raise DownloadError(
            "Torrent metadata is missing the file length ('length')."
        )
    length = info[b"length"]
    if not isinstance(length, int) or isinstance(length, bool) or length < 0:
        raise DownloadError("Torrent metadata has an invalid file length.")

    piece_length = info.get(b"piece length")
    if (
        not isinstance(piece_length, int)
        or isinstance(piece_length, bool)
        or piece_length <= 0
    ):
        raise DownloadError(
            "Torrent metadata is missing a valid 'piece length'."
        )

    pieces = info.get(b"pieces")
    if not isinstance(pieces, bytes) or not pieces:
        raise DownloadError(
            "Torrent metadata is missing the piece hashes ('pieces')."
        )
    if len(pieces) % 20 != 0:
        raise DownloadError(
            "Torrent metadata has invalid piece hashes ('pieces')."
        )

    return {
        "num_pieces": len(pieces) // 20,
        "total_length": length,
        "piece_length": piece_length,
    }


def _validate_output(output_path: str, torrent_path: str) -> str:
    """Check that the destination can be written without touching the disk."""
    if not output_path:
        raise DownloadError("Output path is empty.")
    if os.path.isdir(output_path):
        raise DownloadError(
            f"Output path is a directory, not a file: {output_path}"
        )

    parent = os.path.dirname(os.path.abspath(output_path))
    if not os.path.isdir(parent):
        raise DownloadError(f"Output directory does not exist: {parent}")
    if not os.access(parent, os.W_OK):
        raise DownloadError(f"Output directory is not writable: {parent}")
    if os.path.abspath(output_path) == os.path.abspath(torrent_path):
        raise DownloadError("Output path must not be the same as the torrent file.")
    return output_path


def download_torrent(
    torrent_path: PathLike,
    output_path: PathLike,
    on_progress: Optional[ProgressCallback] = None,
    max_peers: int = 50,
) -> dict:
    """Download a single-file torrent and save it to ``output_path``.

    This function blocks until the download finishes. Call it from a worker
    thread in a GUI application; ``on_progress`` runs on that worker thread.

    Args:
        torrent_path: Path to the ``.torrent`` file.
        output_path: Destination file path for the downloaded data.
        on_progress: Optional callback receiving structured progress dicts.
        max_peers: Maximum number of concurrent peer connections.

    Returns:
        A dictionary ``{"success": bool, "output_path": str | None,
        "error": str | None}``. Expected failures (bad input, tracker
        problems, incomplete downloads) are reported through this result and
        an ``"error"`` progress event instead of raising an exception.
    """
    if on_progress is not None and not callable(on_progress):
        raise TypeError("on_progress must be callable or None")

    torrent_path = os.fspath(torrent_path)
    output_path = os.fspath(output_path)

    result = {"success": False, "output_path": None, "error": None}
    total_pieces = None

    try:
        metadata = _validate_torrent(torrent_path)
        output_path = _validate_output(output_path, torrent_path)
        total_pieces = metadata["num_pieces"]

        _emit(
            on_progress,
            {
                "phase": "contacting_tracker",
                "completed_pieces": 0,
                "total_pieces": total_pieces,
                "connected_peers": 0,
            },
        )

        try:
            peers = get_peers_from_tracker(torrent_path)
        except Exception as exc:
            raise DownloadError(f"Could not contact tracker: {exc}") from exc

        if not peers:
            raise DownloadError("No peers were returned by the tracker.")

        success = asyncio.run(
            download_from_peers_async(
                torrent_path,
                peers,
                output_path,
                max_peers=max_peers,
                on_progress=lambda event: _emit(on_progress, event),
            )
        )

        if not success:
            raise DownloadError(
                "Download did not complete: not all pieces were received."
            )

        result["success"] = True
        result["output_path"] = output_path
        _emit(
            on_progress,
            {
                "phase": "complete",
                "completed_pieces": total_pieces,
                "total_pieces": total_pieces,
                "connected_peers": 0,
                "output_path": output_path,
            },
        )

    except DownloadError as exc:
        result["error"] = str(exc)
        _emit(on_progress, {"phase": "error", "message": str(exc)})
    except Exception as exc:
        logger.exception("Unexpected error while downloading torrent")
        message = f"Download failed unexpectedly: {exc}"
        result["error"] = message
        _emit(on_progress, {"phase": "error", "message": message})

    return result
