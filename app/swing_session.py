"""Swing session manager — organizes captured swing data on disk.

Each session is a directory containing:
    session.json   — metadata (shot count, creation time)
    shot_0000.slbp — raw SLBPv1 packet for shot 0
    shot_0001.slbp — raw SLBPv1 packet for shot 1
    ...
"""

from __future__ import annotations

import json
import time
from pathlib import Path


class SwingSession:
    """Manages a directory of swing captures.

    Use the classmethods ``create`` and ``load`` to instantiate.
    """

    def __init__(self, session_dir: Path, metadata: dict) -> None:
        self._dir = Path(session_dir)
        self._metadata = metadata

    # ------------------------------------------------------------------
    # Factory methods
    # ------------------------------------------------------------------

    @classmethod
    def create(cls, session_dir: Path) -> SwingSession:
        """Create a new session directory with an empty session.json.

        Parameters
        ----------
        session_dir : Path
            Directory to create for this session.

        Returns
        -------
        SwingSession
        """
        session_dir = Path(session_dir)
        session_dir.mkdir(parents=True, exist_ok=True)

        metadata = {
            "created_at": time.time(),
            "shot_count": 0,
        }
        cls._write_metadata(session_dir, metadata)
        return cls(session_dir, metadata)

    @classmethod
    def load(cls, session_dir: Path) -> SwingSession:
        """Load an existing session from disk.

        Parameters
        ----------
        session_dir : Path
            Existing session directory with session.json.

        Returns
        -------
        SwingSession

        Raises
        ------
        FileNotFoundError
            If session.json does not exist.
        """
        session_dir = Path(session_dir)
        meta_path = session_dir / "session.json"
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        return cls(session_dir, metadata)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def shot_count(self) -> int:
        """Number of shots recorded in this session."""
        return self._metadata["shot_count"]

    @property
    def session_dir(self) -> Path:
        """Path to the session directory."""
        return self._dir

    # ------------------------------------------------------------------
    # Shot management
    # ------------------------------------------------------------------

    def add_shot(self, packet_bytes: bytes) -> int:
        """Save a raw SLBP packet as a new shot.

        Parameters
        ----------
        packet_bytes : bytes
            Complete SLBPv1 packet bytes.

        Returns
        -------
        int
            Zero-based index of the new shot.
        """
        index = self._metadata["shot_count"]
        shot_path = self._shot_path(index)
        shot_path.write_bytes(packet_bytes)

        self._metadata["shot_count"] = index + 1
        self._write_metadata(self._dir, self._metadata)

        return index

    def get_shot(self, index: int) -> bytes:
        """Retrieve raw bytes for a shot by index.

        Parameters
        ----------
        index : int
            Zero-based shot index.

        Returns
        -------
        bytes
            Raw SLBPv1 packet bytes.

        Raises
        ------
        IndexError
            If the index is out of range.
        FileNotFoundError
            If the shot file is missing on disk.
        """
        if index < 0 or index >= self._metadata["shot_count"]:
            raise IndexError(
                f"Shot index {index} out of range "
                f"(session has {self._metadata['shot_count']} shots)"
            )
        shot_path = self._shot_path(index)
        return shot_path.read_bytes()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _shot_path(self, index: int) -> Path:
        """Return the file path for a shot by index."""
        return self._dir / f"shot_{index:04d}.slbp"

    @staticmethod
    def _write_metadata(session_dir: Path, metadata: dict) -> None:
        """Write metadata dict to session.json."""
        meta_path = session_dir / "session.json"
        meta_path.write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )
