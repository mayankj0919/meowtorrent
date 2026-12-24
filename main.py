"""Console entry point for the BitTorrent download service."""

import argparse
import sys

from download_service import download_torrent


def _print_progress(event):
    phase = event.get("phase")
    if phase == "error":
        print(f"[error] {event.get('message')}", file=sys.stderr)
        return

    completed = event.get("completed_pieces")
    total = event.get("total_pieces")
    if phase == "downloading":
        peers = event.get("connected_peers", 0)
        print(f"[{phase}] {completed}/{total} pieces ({peers} peers connected)")
    elif phase == "complete":
        print(f"[{phase}] {completed}/{total} pieces")
    else:
        print(f"[{phase}] {completed}/{total} pieces")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download a single-file torrent.")
    parser.add_argument("torrent_path", help="Path to the .torrent file")
    parser.add_argument("output_path", help="Where to save the downloaded file")
    parser.add_argument("--max-peers", type=int, default=50)
    args = parser.parse_args(argv)

    try:
        result = download_torrent(
            args.torrent_path,
            args.output_path,
            on_progress=_print_progress,
            max_peers=args.max_peers,
        )
    except KeyboardInterrupt:
        print("\nDownload interrupted by user", file=sys.stderr)
        return 130

    if result["success"]:
        print(f"Saved to {result['output_path']}")
        return 0

    print(f"Download failed: {result['error']}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
