"""SLBPv1 (Swing-Log Binary Protocol v1) parser and builder.

Packet layout:
    HEADER (32 B) | KINEMATICS (64 B) | IMU_PAYLOAD (N*12 B) | VIB_PAYLOAD (M*6 B) | CRC32 (4 B)

All multi-byte fields are little-endian.
"""

from __future__ import annotations

import binascii
import struct
from dataclasses import dataclass

import numpy as np

# ---------------------------------------------------------------------------
# Physical conversion constants
# ---------------------------------------------------------------------------

GYRO_DPS_PER_LSB: float = 0.140         # 140 mdps/LSB   (ISM330DHCX FS=4000 DPS)
ACCEL_G_PER_LSB: float = 0.000488      # 0.488 mg/LSB   (ISM330DHCX FS=16 g)

# ---------------------------------------------------------------------------
# Struct formats
# ---------------------------------------------------------------------------

MAGIC = b"SLP1"
VERSION = 1

HEADER_FMT = "<4s B I Q HHH II h 3x"
HEADER_SIZE = struct.calcsize(HEADER_FMT)  # 32

KINEM_FMT = "<I HHHH ffffff 24x"
KINEM_SIZE = struct.calcsize(KINEM_FMT)    # 64

CRC_SIZE = 4  # uint32

IMU_FRAME_BYTES = 6 * 2   # 6 x int16 = 12 bytes
VIB_FRAME_BYTES = 3 * 2   # 3 x int16 = 6 bytes

# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------


@dataclass
class SLBPHeader:
    """32-byte packet header."""
    magic: bytes
    version: int
    shot_id: int
    timestamp_ms: int
    imu_odr: int
    vib_odr: int
    lp_odr: int
    imu_samples: int
    vib_samples: int
    temp_mc: int


@dataclass
class SLBPKinematics:
    """64-byte kinematics block."""
    impact_index: int
    phase_address_ms: int
    phase_backswing_ms: int
    phase_downswing_ms: int
    phase_followthru_ms: int
    peak_gyro_z_dps: float
    peak_gyro_mag_dps: float
    integrated_gy_deg: float
    integrated_gz_deg: float
    peak_accel_g: float
    rms_vib_post_impact: float


@dataclass
class SLBPPacket:
    """Parsed SLBPv1 packet."""
    header: SLBPHeader
    kinematics: SLBPKinematics
    imu_raw: np.ndarray   # (N, 6) int16 — [gx, gy, gz, ax, ay, az]
    vib_raw: np.ndarray   # (M, 3) int16 — [vx, vy, vz]

    def to_physical_imu(self) -> tuple[np.ndarray, np.ndarray]:
        """Convert raw IMU to physical units.

        Returns
        -------
        gyro_dps : ndarray (N, 3)  float64 — degrees per second
        accel_g  : ndarray (N, 3)  float64 — gravitational units
        """
        gyro_dps = self.imu_raw[:, :3].astype(np.float64) * GYRO_DPS_PER_LSB
        accel_g = self.imu_raw[:, 3:].astype(np.float64) * ACCEL_G_PER_LSB
        return gyro_dps, accel_g

    def to_physical_vib(self) -> np.ndarray:
        """Convert raw vibrometer data to physical units.

        Returns
        -------
        accel_g : ndarray (M, 3)  float64 — gravitational units
        """
        return self.vib_raw.astype(np.float64) * ACCEL_G_PER_LSB


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def parse_slbp_packet(data: bytes) -> SLBPPacket:
    """Parse a raw SLBPv1 packet.

    Validates CRC first, then magic, then unpacks header, kinematics,
    and payloads.

    Raises
    ------
    ValueError
        If CRC does not match or magic bytes are wrong.
    """
    if len(data) < HEADER_SIZE + KINEM_SIZE + CRC_SIZE:
        raise ValueError("Packet too short")

    # --- CRC validation (BEFORE any other parsing) ---
    body = data[:-CRC_SIZE]
    (crc_received,) = struct.unpack_from("<I", data, len(data) - CRC_SIZE)
    crc_computed = binascii.crc32(body) & 0xFFFFFFFF
    if crc_received != crc_computed:
        raise ValueError(
            f"CRC mismatch: received 0x{crc_received:08X}, "
            f"computed 0x{crc_computed:08X}"
        )

    # --- Header ---
    (
        magic, version, shot_id, timestamp_ms,
        imu_odr, vib_odr, lp_odr,
        imu_samples, vib_samples,
        temp_mc,
    ) = struct.unpack_from(HEADER_FMT, data, 0)

    if magic != MAGIC:
        raise ValueError(f"Bad magic: expected {MAGIC!r}, got {magic!r}")

    header = SLBPHeader(
        magic=magic,
        version=version,
        shot_id=shot_id,
        timestamp_ms=timestamp_ms,
        imu_odr=imu_odr,
        vib_odr=vib_odr,
        lp_odr=lp_odr,
        imu_samples=imu_samples,
        vib_samples=vib_samples,
        temp_mc=temp_mc,
    )

    # --- Kinematics ---
    (
        impact_index,
        phase_address_ms, phase_backswing_ms,
        phase_downswing_ms, phase_followthru_ms,
        peak_gyro_z_dps, peak_gyro_mag_dps,
        integrated_gy_deg, integrated_gz_deg,
        peak_accel_g, rms_vib_post_impact,
    ) = struct.unpack_from(KINEM_FMT, data, HEADER_SIZE)

    kinematics = SLBPKinematics(
        impact_index=impact_index,
        phase_address_ms=phase_address_ms,
        phase_backswing_ms=phase_backswing_ms,
        phase_downswing_ms=phase_downswing_ms,
        phase_followthru_ms=phase_followthru_ms,
        peak_gyro_z_dps=peak_gyro_z_dps,
        peak_gyro_mag_dps=peak_gyro_mag_dps,
        integrated_gy_deg=integrated_gy_deg,
        integrated_gz_deg=integrated_gz_deg,
        peak_accel_g=peak_accel_g,
        rms_vib_post_impact=rms_vib_post_impact,
    )

    # --- IMU payload ---
    imu_offset = HEADER_SIZE + KINEM_SIZE
    imu_byte_len = imu_samples * IMU_FRAME_BYTES
    imu_raw = np.frombuffer(
        data, dtype=np.dtype("<i2"), count=imu_samples * 6, offset=imu_offset
    ).copy().reshape(imu_samples, 6)

    # --- VIB payload ---
    vib_offset = imu_offset + imu_byte_len
    vib_byte_len = vib_samples * VIB_FRAME_BYTES
    vib_raw = np.frombuffer(
        data, dtype=np.dtype("<i2"), count=vib_samples * 3, offset=vib_offset
    ).copy().reshape(vib_samples, 3)

    # Sanity: payload + headers + CRC should equal total length
    expected_len = HEADER_SIZE + KINEM_SIZE + imu_byte_len + vib_byte_len + CRC_SIZE
    if len(data) != expected_len:
        raise ValueError(
            f"Packet length mismatch: expected {expected_len}, got {len(data)}"
        )

    return SLBPPacket(
        header=header,
        kinematics=kinematics,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
    )


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------


def build_slbp_packet(
    *,
    shot_id: int,
    timestamp_ms: int,
    imu_odr: int = 6660,
    vib_odr: int = 26700,
    lp_odr: int = 1600,
    imu_raw: np.ndarray,
    vib_raw: np.ndarray,
    temp_mc: int = 0,
    impact_index: int = 0,
    phase_address_ms: int = 0,
    phase_backswing_ms: int = 0,
    phase_downswing_ms: int = 0,
    phase_followthru_ms: int = 0,
    peak_gyro_z_dps: float = 0.0,
    peak_gyro_mag_dps: float = 0.0,
    integrated_gy_deg: float = 0.0,
    integrated_gz_deg: float = 0.0,
    peak_accel_g: float = 0.0,
    rms_vib_post_impact: float = 0.0,
) -> bytes:
    """Build a raw SLBPv1 packet from components.

    Parameters
    ----------
    imu_raw : ndarray (N, 6) int16
    vib_raw : ndarray (M, 3) int16

    Returns
    -------
    bytes — complete packet with CRC appended.
    """
    imu_raw = np.asarray(imu_raw, dtype=np.int16)
    vib_raw = np.asarray(vib_raw, dtype=np.int16)

    imu_samples = imu_raw.shape[0]
    vib_samples = vib_raw.shape[0]

    header = struct.pack(
        HEADER_FMT,
        MAGIC, VERSION, shot_id, timestamp_ms,
        imu_odr, vib_odr, lp_odr,
        imu_samples, vib_samples,
        temp_mc,
    )

    kinem = struct.pack(
        KINEM_FMT,
        impact_index,
        phase_address_ms, phase_backswing_ms,
        phase_downswing_ms, phase_followthru_ms,
        peak_gyro_z_dps, peak_gyro_mag_dps,
        integrated_gy_deg, integrated_gz_deg,
        peak_accel_g, rms_vib_post_impact,
    )

    body = header + kinem + imu_raw.tobytes() + vib_raw.tobytes()
    crc = binascii.crc32(body) & 0xFFFFFFFF
    return body + struct.pack("<I", crc)
