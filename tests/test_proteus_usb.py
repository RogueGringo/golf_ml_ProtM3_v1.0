"""Tests for USB fallback — file-based SLBP data loading/saving."""

import tempfile
from pathlib import Path

import numpy as np
import pytest

from app.slbp_protocol import build_slbp_packet, parse_slbp_packet
from app.proteus_usb import load_slbp_file, save_slbp_file, list_slbp_files


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_test_packet_bytes() -> bytes:
    """Build a small but valid SLBPv1 packet."""
    imu_raw = np.array([
        [100, -200, 300, 400, -500, 600],
        [110, -210, 310, 410, -510, 610],
    ], dtype=np.int16)
    vib_raw = np.array([
        [1000, -2000, 3000],
    ], dtype=np.int16)
    return build_slbp_packet(
        shot_id=7,
        timestamp_ms=1_700_000_000_000,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
        temp_mc=2500,
    )


# ===========================================================================
# Tests
# ===========================================================================


class TestLoadPacketFromFile:
    """test_load_packet_from_file — write a test packet to tempfile, load it."""

    def test_load_packet_from_file(self):
        packet_bytes = _make_test_packet_bytes()

        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = Path(tmpdir) / "test_shot.slbp"
            filepath.write_bytes(packet_bytes)

            pkt = load_slbp_file(filepath)

            assert pkt.header.magic == b"SLP1"
            assert pkt.header.shot_id == 7
            assert pkt.header.imu_samples == 2
            assert pkt.header.vib_samples == 1


class TestSavePacketToFile:
    """test_save_packet_to_file — save then load roundtrip."""

    def test_save_packet_to_file(self):
        packet_bytes = _make_test_packet_bytes()

        with tempfile.TemporaryDirectory() as tmpdir:
            # Use nested directory to test mkdir parents
            filepath = Path(tmpdir) / "sessions" / "2026" / "shot_0001.slbp"

            save_slbp_file(packet_bytes, filepath)

            assert filepath.exists()

            # Roundtrip: load what we saved
            pkt = load_slbp_file(filepath)
            assert pkt.header.shot_id == 7
            assert pkt.header.imu_samples == 2

            # Raw bytes should match exactly
            loaded_raw = filepath.read_bytes()
            assert loaded_raw == packet_bytes


class TestListSessionsInDirectory:
    """test_list_sessions_in_directory — create 3 .slbp + 1 .txt, verify
    only .slbp files returned, sorted."""

    def test_list_sessions_in_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            d = Path(tmpdir)

            # Create 3 .slbp files
            (d / "shot_0001.slbp").write_bytes(b"fake1")
            (d / "shot_0002.slbp").write_bytes(b"fake2")
            (d / "shot_0003.slbp").write_bytes(b"fake3")

            # Create 1 non-.slbp file
            (d / "notes.txt").write_text("some notes")

            result = list_slbp_files(d)

            assert len(result) == 3
            # Should be sorted
            names = [p.name for p in result]
            assert names == ["shot_0001.slbp", "shot_0002.slbp", "shot_0003.slbp"]

            # Verify all are Path objects
            for p in result:
                assert isinstance(p, Path)
                assert p.suffix == ".slbp"
