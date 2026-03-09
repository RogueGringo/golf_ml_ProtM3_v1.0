"""Tests for swing session manager — organizing captured swing data."""

import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

from app.slbp_protocol import build_slbp_packet
from app.swing_session import SwingSession


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_test_packet_bytes(shot_id: int = 1) -> bytes:
    """Build a small but valid SLBPv1 packet."""
    imu_raw = np.array([
        [100, -200, 300, 400, -500, 600],
        [110, -210, 310, 410, -510, 610],
    ], dtype=np.int16)
    vib_raw = np.array([
        [1000, -2000, 3000],
    ], dtype=np.int16)
    return build_slbp_packet(
        shot_id=shot_id,
        timestamp_ms=1_700_000_000_000 + shot_id * 1000,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
    )


# ===========================================================================
# Tests
# ===========================================================================


class TestCreateSession:
    """test_create_session — verify dir exists and shot_count=0."""

    def test_create_session(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "session_001"
            session = SwingSession.create(session_dir)

            assert session_dir.exists()
            assert session.shot_count == 0
            assert (session_dir / "session.json").exists()


class TestAddShot:
    """test_add_shot — add one shot, verify shot_count=1."""

    def test_add_shot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "session_001"
            session = SwingSession.create(session_dir)

            packet_bytes = _make_test_packet_bytes(shot_id=1)
            index = session.add_shot(packet_bytes)

            assert index == 0
            assert session.shot_count == 1


class TestRetrieveShot:
    """test_retrieve_shot — add then get, verify identical bytes."""

    def test_retrieve_shot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "session_001"
            session = SwingSession.create(session_dir)

            packet_bytes = _make_test_packet_bytes(shot_id=42)
            index = session.add_shot(packet_bytes)

            retrieved = session.get_shot(index)
            assert retrieved == packet_bytes


class TestMultipleShots:
    """test_multiple_shots — add 5 shots, verify count."""

    def test_multiple_shots(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "session_001"
            session = SwingSession.create(session_dir)

            for i in range(5):
                pkt = _make_test_packet_bytes(shot_id=i + 1)
                idx = session.add_shot(pkt)
                assert idx == i

            assert session.shot_count == 5


class TestReloadSession:
    """test_reload_session — create + add 2, reload from disk, verify count=2."""

    def test_reload_session(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "session_001"

            # Create and populate
            session = SwingSession.create(session_dir)
            pkt1 = _make_test_packet_bytes(shot_id=1)
            pkt2 = _make_test_packet_bytes(shot_id=2)
            session.add_shot(pkt1)
            session.add_shot(pkt2)
            assert session.shot_count == 2

            # Reload from disk (new instance)
            reloaded = SwingSession.load(session_dir)
            assert reloaded.shot_count == 2

            # Verify data integrity after reload
            assert reloaded.get_shot(0) == pkt1
            assert reloaded.get_shot(1) == pkt2
