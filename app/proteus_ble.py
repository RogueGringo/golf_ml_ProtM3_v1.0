"""BLE client stub for Proteus1 swing data reception.

Uses the bleak library for BLE communication. Tests use mocks — no hardware needed.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from bleak import BleakClient, BleakScanner

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Device name filtering
# ---------------------------------------------------------------------------

_KNOWN_PREFIXES = ("proteus1", "swinglogic", "microsim3")


def is_proteus_device(name: str | None) -> bool:
    """Check if a BLE device name belongs to a Proteus1 / SwingLogic device.

    Matches names starting with "PROTEUS1", "SWINGLOGIC", or "MICROSIM3"
    (case-insensitive).
    """
    if not name:
        return False
    lower = name.lower()
    return any(lower.startswith(prefix) for prefix in _KNOWN_PREFIXES)


# ---------------------------------------------------------------------------
# Chunk reassembly
# ---------------------------------------------------------------------------


def reassemble_chunks(chunks: list[bytes]) -> bytes:
    """Join BLE MTU chunks into a complete packet."""
    return b"".join(chunks)


# ---------------------------------------------------------------------------
# Connection state machine
# ---------------------------------------------------------------------------


@dataclass
class BLEConnectionState:
    """Tracks BLE connection lifecycle for chunk-based data reception."""

    connected: bool = False
    receiving: bool = False
    chunks: list[bytes] = field(default_factory=list)

    def on_connect(self) -> None:
        """Transition to connected state."""
        self.connected = True
        self.receiving = False
        self.chunks.clear()

    def on_disconnect(self) -> None:
        """Transition to disconnected state."""
        self.connected = False
        self.receiving = False
        self.chunks.clear()

    def on_chunk_received(self, chunk: bytes) -> None:
        """Record an incoming BLE MTU chunk."""
        self.receiving = True
        self.chunks.append(chunk)

    def on_transfer_complete(self) -> bytes:
        """Reassemble all received chunks and reset for next transfer.

        Returns
        -------
        bytes
            The complete reassembled payload.
        """
        data = reassemble_chunks(self.chunks)
        self.chunks.clear()
        self.receiving = False
        return data


# ---------------------------------------------------------------------------
# BLE Client (requires real hardware — async stubs for integration)
# ---------------------------------------------------------------------------

# Proteus1 GATT service / characteristic UUIDs (placeholder)
_SWING_SERVICE_UUID = "0000ff00-0000-1000-8000-00805f9b34fb"
_SWING_DATA_CHAR_UUID = "0000ff01-0000-1000-8000-00805f9b34fb"
_SWING_CTRL_CHAR_UUID = "0000ff02-0000-1000-8000-00805f9b34fb"


class ProteusBLEClient:
    """Async BLE client for Proteus1 swing data reception.

    This is a stub for v0.1 — full integration requires real hardware.
    All public methods are async to match the bleak API surface.
    """

    def __init__(self) -> None:
        self._state = BLEConnectionState()
        self._client: BleakClient | None = None
        self._swing_event: asyncio.Event = asyncio.Event()

    @property
    def state(self) -> BLEConnectionState:
        return self._state

    async def scan_and_connect(self, timeout: float = 10.0) -> str:
        """Scan for a Proteus1 device and connect.

        Returns
        -------
        str
            The name of the connected device.

        Raises
        ------
        TimeoutError
            If no Proteus1 device is found within the timeout.
        """
        logger.info("Scanning for Proteus1 devices (timeout=%.1fs)...", timeout)
        devices = await BleakScanner.discover(timeout=timeout)
        target = None
        for dev in devices:
            if is_proteus_device(dev.name):
                target = dev
                break

        if target is None:
            raise TimeoutError("No Proteus1 device found")

        logger.info("Connecting to %s (%s)...", target.name, target.address)
        self._client = BleakClient(target.address)
        await self._client.connect()
        self._state.on_connect()
        logger.info("Connected to %s", target.name)
        return target.name or "PROTEUS1"

    async def wait_for_swing(self) -> bytes:
        """Wait for a complete swing data transfer.

        Subscribes to the swing data characteristic and collects chunks
        until the transfer-complete signal is received.

        Returns
        -------
        bytes
            Complete SLBP packet bytes.
        """
        if self._client is None or not self._state.connected:
            raise RuntimeError("Not connected to a Proteus1 device")

        self._swing_event.clear()

        def _notification_handler(
            _characteristic: int, data: bytearray
        ) -> None:
            # Check for end-of-transfer marker (single zero byte)
            if data == b"\x00":
                self._swing_event.set()
            else:
                self._state.on_chunk_received(bytes(data))

        await self._client.start_notify(
            _SWING_DATA_CHAR_UUID, _notification_handler
        )
        logger.info("Waiting for swing data...")
        await self._swing_event.wait()
        await self._client.stop_notify(_SWING_DATA_CHAR_UUID)

        return self._state.on_transfer_complete()

    async def disconnect(self) -> None:
        """Disconnect from the BLE device."""
        if self._client is not None:
            await self._client.disconnect()
            self._client = None
        self._state.on_disconnect()
        logger.info("Disconnected")
