"""SLBPv1 -> sovereign-lib adapter.

Bridges Proteus1 SLBP packets into sovereign_motion sensor datatypes
(IMUTimeSeries, EnvironmentalData) for downstream ML pipelines.
"""

from __future__ import annotations

import numpy as np

from sovereign_motion.sensors.datatypes import EnvironmentalData, IMUTimeSeries

from app.slbp_protocol import SLBPPacket, parse_slbp_packet

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ensure_packet(packet_or_bytes: SLBPPacket | bytes) -> SLBPPacket:
    """Accept either raw bytes or a parsed SLBPPacket."""
    if isinstance(packet_or_bytes, (bytes, bytearray)):
        return parse_slbp_packet(packet_or_bytes)
    return packet_or_bytes


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def slbp_to_imu_timeseries(
    packet_or_bytes: SLBPPacket | bytes,
) -> tuple[IMUTimeSeries, IMUTimeSeries]:
    """Convert SLBPv1 packet to (gyro, accel) IMUTimeSeries.

    Parameters
    ----------
    packet_or_bytes : SLBPPacket or bytes
        Parsed packet or raw SLBP bytes.

    Returns
    -------
    gyro : IMUTimeSeries
        Gyroscope data in degrees-per-second (DPS).
    accel : IMUTimeSeries
        Accelerometer data in gravitational units (g).
    """
    pkt = _ensure_packet(packet_or_bytes)

    n_samples = pkt.header.imu_samples
    odr_hz = pkt.header.imu_odr
    time_s = np.arange(n_samples, dtype=np.float64) / odr_hz

    gyro_dps, accel_g = pkt.to_physical_imu()

    gyro = IMUTimeSeries(
        time_s=time_s,
        x=gyro_dps[:, 0],
        y=gyro_dps[:, 1],
        z=gyro_dps[:, 2],
        source="ISM330DHCX_GYRO",
    )

    accel = IMUTimeSeries(
        time_s=time_s.copy(),
        x=accel_g[:, 0],
        y=accel_g[:, 1],
        z=accel_g[:, 2],
        source="ISM330DHCX_ACCEL",
    )

    return gyro, accel


def slbp_to_vibrometry(
    packet_or_bytes: SLBPPacket | bytes,
) -> IMUTimeSeries:
    """Convert SLBPv1 vibrometer payload to IMUTimeSeries.

    Parameters
    ----------
    packet_or_bytes : SLBPPacket or bytes
        Parsed packet or raw SLBP bytes.

    Returns
    -------
    IMUTimeSeries
        IIS3DWB vibrometer data in gravitational units (g) at 26700 Hz.
    """
    pkt = _ensure_packet(packet_or_bytes)

    n_samples = pkt.header.vib_samples
    odr_hz = pkt.header.vib_odr
    time_s = np.arange(n_samples, dtype=np.float64) / odr_hz

    vib_g = pkt.to_physical_vib()

    return IMUTimeSeries(
        time_s=time_s,
        x=vib_g[:, 0],
        y=vib_g[:, 1],
        z=vib_g[:, 2],
        source="IIS3DWB_VIB",
    )


def slbp_to_env(
    packet_or_bytes: SLBPPacket | bytes,
) -> EnvironmentalData:
    """Convert SLBPv1 temperature field to EnvironmentalData.

    Parameters
    ----------
    packet_or_bytes : SLBPPacket or bytes
        Parsed packet or raw SLBP bytes.

    Returns
    -------
    EnvironmentalData
        Temperature in Fahrenheit; all other fields are empty arrays.
    """
    pkt = _ensure_packet(packet_or_bytes)

    # temp_mc is in centi-Celsius (hundredths of a degree):
    #   2200 -> 22.0 C -> 71.6 F
    celsius = pkt.header.temp_mc / 100.0
    fahrenheit = celsius * 9.0 / 5.0 + 32.0

    return EnvironmentalData(
        temperature_time_s=np.array([0.0]),
        temperature_f=np.array([fahrenheit]),
    )
