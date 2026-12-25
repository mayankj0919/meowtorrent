# BitTorrent-Client (Educational Implementation)
From my YouTube Guide of how to build a BitTorrent Client

A lightweight, educational BitTorrent client written in Python. This project demonstrates the core mechanics of the BitTorrent protocol, including:

- Parsing `.torrent` files using **bencoding**
- Computing the **info_hash**
- Communicating with **trackers** to get peer lists
- Performing **handshakes** with peers
- Downloading **pieces** via block requests
- **Synchronous** and **asynchronous** peer connection models

> **Note**: This is not a production-ready client. It is designed for learning and experimentation.

---

## Files Overview

| File | Purpose |
|------|---------|
| **`parser.py`** | Implements **bencode** decoding (`bdecode`) and encoding (`bencode`) functions to parse `.torrent` files. Includes helper parsers for integers, strings, lists, and dictionaries. |
| **`calc_hash.py`** | Standalone script to compute and print the **SHA-1 info_hash** of the `info` dictionary in a `.torrent` file. Useful for debugging and verification. |
| **`get_peers.py`** | Contacts the **tracker** using HTTP GET to retrieve a list of peers. Supports compact peer format. Generates a random `peer_id` and properly URL-encodes binary data like `info_hash`. |
| **`connect_to_peer.py`** | **Synchronous** implementation of peer connection. Performs handshake, sends `interested`, requests blocks, receives `piece` messages, verifies piece hashes, and assembles files. Includes a full single-threaded downloader. |
| **`connect_to_peer_async.py`** | **Asynchronous** version using `asyncio`. Supports concurrent connections to multiple peers, piece scheduling, bitfield tracking, and efficient block downloading. More scalable and realistic. |

---

## Prerequisites

- Python 3.6+ for the core scripts
- Python 3.10+ for the Windows build process
- Standard-library modules for the core client (`socket`, `struct`, `hashlib`, `urllib`, `asyncio`, etc.)
- Tkinter, normally included with standard Python installers, for `gui.py` (`tkinter` may need to be selected or installed separately on some distributions)

No third-party runtime dependencies are required. PyInstaller is required only for building Windows executables.

---

## Usage

Place a `.torrent` file somewhere and pass paths explicitly:

```bash
# Download (recommended, uses the download service)
python main.py path/to/file.torrent path/to/output.bin

# Get peers from tracker
python get_peers.py path/to/file.torrent

# Download (sync version)
python connect_to_peer.py path/to/file.torrent path/to/output.bin

# Download (async version)
python connect_to_peer_async.py path/to/file.torrent path/to/output.bin

# Calculate info hash
python calc_hash.py path/to/file.torrent
```

### Desktop interface

The cat-themed interface shell can be opened with Python's built-in Tkinter:

```bash
python gui.py
```

The GUI supports choosing a torrent and output path, starting a download,
viewing piece progress and peer counts, and switching between dark and light
themes. Downloads run in a background worker so the window remains responsive.
The sidebar mascot uses the named idle, sleep, walking, falling, and dragging
GIF actions bundled under `assets/mascot/tmpydlakwwy`; the EXE build includes
these files automatically.

The mascot GIFs are from
[`akitak1290/desktop-pets`](https://github.com/akitak1290/desktop-pets/tree/main/pets/tmpydlakwwy)
and are kept with their original filenames. See
[`assets/mascot/README.md`](assets/mascot/README.md) for the asset note.
A prebuilt Windows executable is tracked in [`app/MeowTorrent.exe`](app/MeowTorrent.exe).

### Build for Windows

Builds must be made on Windows with Python 3.10 or newer installed, including
Tk/Tcl support. Install the packaging tool and build a folder bundle first:

```powershell
py -m pip install -r requirements-build.txt
.\build_windows.ps1
```

The folder bundle is created at `dist\MeowTorrent\`. Share the whole folder.
After confirming that build works, create a single-file executable with:

```powershell
.\build_windows.ps1 -OneFile
```

The single-file build is created at `dist\MeowTorrent.exe`. PyInstaller builds
for the operating system and Python environment it runs on, so make separate
builds on Windows, macOS, and Linux for those platforms.

### Using the download service

`download_service.download_torrent(torrent_path, output_path, on_progress=...)`
is the entry point intended for the GUI. It is synchronous and blocking, so
call it from a background thread; `on_progress` is called on that worker
thread. Progress events are dictionaries such as:

```python
{
    "phase": "downloading",
    "completed_pieces": 42,
    "total_pieces": 200,
    "connected_peers": 8,
}
```

Phases are `contacting_tracker`, `downloading`, `saving`, `complete`, and
`error` (with a `message`). The function returns
`{"success": bool, "output_path": str | None, "error": str | None}`.
Only single-file torrents are supported for now; multi-file torrents are
rejected with a clear error.

No automated test suite is currently checked into this repository.

---

## Learning Goals Achieved

- Understand bencoding format
- Parse real `.torrent` files
- Implement tracker HTTP protocol
- Master BitTorrent handshake & message format
- Handle piece verification with SHA-1
- Build both sync and async peer clients

---

**Happy torrenting (for science)!**
