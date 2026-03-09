"""USB fallback — file-based SLBP data loading and saving.

When BLE is unavailable, Proteus1 exposes a USB mass storage interface.
This module provides helpers for loading/saving SLBPv1 binary files
from the filesystem.
"""

from __future__ import annotations

from pathlib import Path

from app.slbp_protocol import SLBPPacket, parse_slbp_packet


def load_slbp_file(path: Path) -> SLBPPacket:
    """Read and parse a .slbp file from disk.

    Parameters
    ----------
    path : Path
        Path to the .slbp binary file.

    Returns
    -------
    SLBPPacket
        Parsed packet.

    Raises
    ------
    FileNotFoundError
        If the file does not exist.
    ValueError
        If the file contents are not a valid SLBPv1 packet.
    """
    raw = Path(path).read_bytes()
    return parse_slbp_packet(raw)


def save_slbp_file(packet_bytes: bytes, path: Path) -> None:
    """Write raw SLBP packet bytes to a file.

    Creates parent directories if they do not exist.

    Parameters
    ----------
    packet_bytes : bytes
        Raw SLBPv1 packet bytes (including CRC).
    path : Path
        Destination file path.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(packet_bytes)


def list_slbp_files(directory: Path) -> list[Path]:
    """List all .slbp files in a directory, sorted by name.

    Parameters
    ----------
    directory : Path
        Directory to scan.

    Returns
    -------
    list[Path]
        Sorted list of .slbp file paths.
    """
    directory = Path(directory)
    return sorted(directory.glob("*.slbp"))
