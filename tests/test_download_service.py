import hashlib
import os
import tempfile
import unittest
from unittest import mock

from parser import bencode
from download_service import download_torrent
from connect_to_peer_async import TorrentDownloader


def make_torrent_bytes(info=None, announce=b"http://tracker.example/announce"):
    if info is None:
        data = b"hello world, this is test data"
        info = {
            b"length": len(data),
            b"name": b"sample.bin",
            b"piece length": len(data),
            b"pieces": hashlib.sha1(data).digest(),
        }
    torrent = {b"announce": announce, b"info": info}
    return bencode(torrent)


class DownloadServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.torrent_path = os.path.join(self.tmp.name, "sample.torrent")
        self.output_path = os.path.join(self.tmp.name, "sample.bin")
        with open(self.torrent_path, "wb") as f:
            f.write(make_torrent_bytes())

    def write_torrent(self, raw):
        with open(self.torrent_path, "wb") as f:
            f.write(raw)

    def test_successful_download_reports_phases(self):
        events = []

        async def fake_download(torrent_file, peers, output_file, max_peers=5, on_progress=None):
            on_progress({
                "phase": "downloading",
                "completed_pieces": 0,
                "total_pieces": 1,
                "connected_peers": 1,
            })
            with open(output_file, "wb") as f:
                f.write(b"hello world, this is test data")
            on_progress({
                "phase": "saving",
                "completed_pieces": 1,
                "total_pieces": 1,
                "connected_peers": 0,
            })
            return True

        with mock.patch("download_service.get_peers_from_tracker",
                        return_value=[("127.0.0.1", 6881)]) as tracker, \
                mock.patch("download_service.download_from_peers_async",
                           side_effect=fake_download):
            result = download_torrent(
                self.torrent_path, self.output_path, on_progress=events.append
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["output_path"], self.output_path)
        self.assertIsNone(result["error"])
        self.assertEqual(
            [e["phase"] for e in events],
            ["contacting_tracker", "downloading", "saving", "complete"],
        )
        tracker.assert_called_once_with(self.torrent_path)
        self.assertTrue(os.path.exists(self.output_path))

    def test_missing_torrent_reports_friendly_error(self):
        events = []
        missing = os.path.join(self.tmp.name, "missing.torrent")
        result = download_torrent(missing, self.output_path, on_progress=events.append)
        self.assertFalse(result["success"])
        self.assertIn("not found", result["error"])
        self.assertEqual(events[-1]["phase"], "error")
        self.assertIn("not found", events[-1]["message"])

    def test_invalid_bencode_rejected(self):
        self.write_torrent(b"not a torrent")
        result = download_torrent(self.torrent_path, self.output_path)
        self.assertFalse(result["success"])
        self.assertIn("Invalid torrent", result["error"])

    def test_missing_info_rejected(self):
        self.write_torrent(bencode({b"announce": b"http://tracker.example/announce"}))
        result = download_torrent(self.torrent_path, self.output_path)
        self.assertFalse(result["success"])
        self.assertIn("info", result["error"])

    def test_multi_file_rejected(self):
        info = {
            b"name": b"folder",
            b"piece length": 16,
            b"pieces": hashlib.sha1(b"x" * 16).digest(),
            b"files": [{b"length": 16, b"path": [b"file.bin"]}],
        }
        self.write_torrent(make_torrent_bytes(info=info))
        events = []
        result = download_torrent(self.torrent_path, self.output_path, on_progress=events.append)
        self.assertFalse(result["success"])
        self.assertIn("Multi-file", result["error"])
        self.assertEqual(events[-1]["phase"], "error")

    def test_missing_output_directory_rejected(self):
        bad_output = os.path.join(self.tmp.name, "nope", "file.bin")
        result = download_torrent(self.torrent_path, bad_output)
        self.assertFalse(result["success"])
        self.assertIn("Output directory", result["error"])

    def test_no_peers_reports_error(self):
        events = []
        with mock.patch("download_service.get_peers_from_tracker", return_value=[]):
            result = download_torrent(
                self.torrent_path, self.output_path, on_progress=events.append
            )
        self.assertFalse(result["success"])
        self.assertIn("No peers", result["error"])
        self.assertEqual([e["phase"] for e in events], ["contacting_tracker", "error"])

    def test_tracker_exception_reports_error(self):
        events = []
        with mock.patch(
            "download_service.get_peers_from_tracker",
            side_effect=ValueError("tracker down"),
        ):
            result = download_torrent(
                self.torrent_path, self.output_path, on_progress=events.append
            )
        self.assertFalse(result["success"])
        self.assertIn("tracker down", result["error"])
        self.assertEqual(events[-1]["phase"], "error")

    def test_downloader_progress_dict(self):
        events = []
        with open(self.torrent_path, "rb") as f:
            raw = f.read()
        downloader = TorrentDownloader(
            self.torrent_path, [], on_progress=events.append
        )
        downloader.downloaded_pieces[0] = b"data"
        downloader._report_progress()
        self.assertEqual(
            events[-1],
            {
                "phase": "downloading",
                "completed_pieces": 1,
                "total_pieces": 1,
                "connected_peers": 0,
            },
        )


if __name__ == "__main__":
    unittest.main()
