"""Tests for BLE client stub — Proteus1 swing data reception."""

import numpy as np
import pytest

from app.slbp_protocol import build_slbp_packet
from app.proteus_ble import (
    BLEConnectionState,
    is_proteus_device,
    reassemble_chunks,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_test_packet() -> bytes:
    """Build a realistic SLBPv1 packet for chunking tests."""
    rng = np.random.default_rng(99)
    imu_raw = rng.integers(-5000, 5000, size=(200, 6), dtype=np.int16)
    vib_raw = rng.integers(-5000, 5000, size=(400, 3), dtype=np.int16)
    return build_slbp_packet(
        shot_id=1,
        timestamp_ms=1_700_000_000_000,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
    )


# ===========================================================================
# Tests
# ===========================================================================


class TestReassembleChunkedPacket:
    """test_reassemble_chunked_packet — split a real SLBPv1 packet into
    244-byte BLE MTU chunks, reassemble, and verify identical."""

    def test_reassemble_chunked_packet(self):
        original = _make_test_packet()
        assert len(original) > 244, "Packet must be larger than one MTU chunk"

        # Split into 244-byte chunks (simulating BLE MTU fragmentation)
        mtu = 244
        chunks = [original[i : i + mtu] for i in range(0, len(original), mtu)]
        assert len(chunks) > 1, "Should produce multiple chunks"

        reassembled = reassemble_chunks(chunks)
        assert reassembled == original


class TestDeviceNameFilter:
    """test_device_name_filter — verify PROTEUS1, SWINGLOGIC, MICROSIM3
    prefixes are accepted and others rejected."""

    def test_device_name_filter(self):
        # Accepted names
        assert is_proteus_device("PROTEUS1_GOLF") is True
        assert is_proteus_device("PROTEUS1") is True
        assert is_proteus_device("proteus1_something") is True
        assert is_proteus_device("SwingLogic_v2") is True
        assert is_proteus_device("SWINGLOGIC") is True
        assert is_proteus_device("microsim3_dev") is True
        assert is_proteus_device("MICROSIM3") is True

        # Rejected names
        assert is_proteus_device("SomeOtherDevice") is False
        assert is_proteus_device("") is False
        assert is_proteus_device(None) is False


class TestConnectionStateMachine:
    """test_connection_state_machine — verify state transitions through
    connect, chunk receive, transfer complete, and disconnect."""

    def test_connection_state_machine(self):
        state = BLEConnectionState()

        # Initial state
        assert state.connected is False
        assert state.receiving is False
        assert len(state.chunks) == 0

        # Connect
        state.on_connect()
        assert state.connected is True
        assert state.receiving is False

        # Receive chunks
        state.on_chunk_received(b"\x01\x02\x03")
        assert state.receiving is True
        assert len(state.chunks) == 1

        state.on_chunk_received(b"\x04\x05\x06")
        assert len(state.chunks) == 2

        # Transfer complete
        data = state.on_transfer_complete()
        assert data == b"\x01\x02\x03\x04\x05\x06"
        assert state.receiving is False
        assert len(state.chunks) == 0

        # Disconnect
        state.on_disconnect()
        assert state.connected is False
        assert state.receiving is False
