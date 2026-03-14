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

_KNOWN_PREFIXES = ("proteus1", "swinglogic", "microsim3", "steval-proteus", "p2psrv", "datapro", "proteus")


def is_proteus_device(name: str | None) -> bool:
    """Check if a BLE device name belongs to a Proteus1 / SwingLogic device.

    Matches names starting with "PROTEUS1", "SWINGLOGIC", "MICROSIM3",
    "STEVAL-PROTEUS", or "P2PSRV" (case-insensitive).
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

# BlueST SDK v2 BLE Service UUIDs (from FP-SNS-DATAPRO1 / STSW-PROTEUS)
# Base: 00000000-000X-11e1-XXXX-0002a5d5c51b
# ST Manufacturer ID: 0x0030
ST_MANUFACTURER_ID = 0x0030
PROTEUS_BLE_ADDRESS = "00:80:E1:26:30:65"

_HW_SERVICE_UUID = "00000000-0001-11e1-9ab4-0002a5d5c51b"
_HW_PNP_CHAR_UUID = "00000014-0002-11e1-ac36-0002a5d5c51b"  # PnP-like commands
_HW_ENV_CHAR_UUID = "00020000-0001-11e1-ac36-0002a5d5c51b"   # Environmental
_HW_CMTP_CHAR_UUID = "0000001b-0002-11e1-ac36-0002a5d5c51b"  # CMTP data
_HW_HIDP_CHAR_UUID = "00000011-0002-11e1-ac36-0002a5d5c51b"  # HIDP data
_HW_EXTRA_CHAR_UUID = "00000022-0002-11e1-ac36-0002a5d5c51b"
_HW_WRITE_CHAR_UUID = "0000fe11-8e22-4541-9d4c-21edae82ed19"  # Write-only command

_CONFIG_SERVICE_UUID = "00000000-000f-11e1-9ab4-0002a5d5c51b"
_CONFIG_CHAR_UUID = "00000002-000f-11e1-ac36-0002a5d5c51b"

_CONSOLE_SERVICE_UUID = "00000000-000e-11e1-9ab4-0002a5d5c51b"
_CONSOLE_TERM_CHAR_UUID = "00000001-000e-11e1-ac36-0002a5d5c51b"
_CONSOLE_STDERR_CHAR_UUID = "00000002-000e-11e1-ac36-0002a5d5c51b"

# Custom SLBPv1 burst transfer (to be added in custom firmware)
_SWING_DATA_CHAR_UUID = _HW_MOTION_CHAR_UUID  # Use motion char for now
_SWING_CTRL_CHAR_UUID = _CONFIG_CHAR_UUID  # Use config char for control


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
