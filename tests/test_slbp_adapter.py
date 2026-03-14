"""Tests for SLBPv1 -> sovereign-lib adapter."""

import numpy as np
import pytest

from sovereign_motion.sensors.datatypes import EnvironmentalData, IMUTimeSeries

from app.slbp_protocol import (
    ACCEL_G_PER_LSB,
    GYRO_DPS_PER_LSB,
    build_slbp_packet,
)
from app.slbp_adapter import (
    slbp_to_env,
    slbp_to_imu_timeseries,
    slbp_to_vibrometry,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

N_IMU = 100
N_VIB = 200
IMU_ODR = 6660
VIB_ODR = 26700


@pytest.fixture()
def sample_packet_bytes() -> bytes:
    """Build a deterministic SLBP packet for testing."""
    rng = np.random.default_rng(42)
    imu_raw = rng.integers(-1000, 1000, size=(N_IMU, 6), dtype=np.int16)
    vib_raw = rng.integers(-1000, 1000, size=(N_VIB, 3), dtype=np.int16)
    return build_slbp_packet(
        shot_id=1,
        timestamp_ms=1_700_000_000_000,
        imu_odr=IMU_ODR,
        vib_odr=VIB_ODR,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
        temp_mc=2200,
    )


# ===========================================================================
# IMU time-series tests
# ===========================================================================


class TestReturnsIMUTimeSeries:
    """test_returns_imu_timeseries -- isinstance checks for gyro and accel."""

    def test_returns_imu_timeseries(self, sample_packet_bytes: bytes) -> None:
        gyro, accel = slbp_to_imu_timeseries(sample_packet_bytes)
        assert isinstance(gyro, IMUTimeSeries)
        assert isinstance(accel, IMUTimeSeries)


class TestGyroSourceTag:
    """test_gyro_source_tag -- verify source strings."""

    def test_gyro_source_tag(self, sample_packet_bytes: bytes) -> None:
        gyro, accel = slbp_to_imu_timeseries(sample_packet_bytes)
        assert gyro.source == "ISM330DHCX_GYRO"
        assert accel.source == "ISM330DHCX_ACCEL"


class TestSampleCountMatches:
    """test_sample_count_matches -- verify n_samples equals N_IMU."""

    def test_sample_count_matches(self, sample_packet_bytes: bytes) -> None:
        gyro, accel = slbp_to_imu_timeseries(sample_packet_bytes)
        assert gyro.n_samples == N_IMU
        assert accel.n_samples == N_IMU


class TestTimeAxisMonotonic:
    """test_time_axis_monotonic -- np.all(np.diff(time_s) > 0)."""

    def test_time_axis_monotonic(self, sample_packet_bytes: bytes) -> None:
        gyro, accel = slbp_to_imu_timeseries(sample_packet_bytes)
        assert np.all(np.diff(gyro.time_s) > 0)
        assert np.all(np.diff(accel.time_s) > 0)


class TestSampleRateCorrect:
    """test_sample_rate_correct -- duration matches expected from ODR."""

    def test_sample_rate_correct(self, sample_packet_bytes: bytes) -> None:
        gyro, _ = slbp_to_imu_timeseries(sample_packet_bytes)
        expected_duration = (N_IMU - 1) / IMU_ODR
        actual_duration = float(gyro.time_s[-1] - gyro.time_s[0])
        assert pytest.approx(actual_duration, rel=1e-9) == expected_duration


class TestPhysicalUnitsCorrect:
    """test_physical_units_correct -- verify first sample conversion math."""

    def test_physical_units_correct(self) -> None:
        # Use a single known sample so we can verify exact values.
        imu_raw = np.array([[1000, -2000, 3000, 4000, -5000, 6000]], dtype=np.int16)
        vib_raw = np.array([[0, 0, 0]], dtype=np.int16)
        pkt_bytes = build_slbp_packet(
            shot_id=2,
            timestamp_ms=0,
            imu_raw=imu_raw,
            vib_raw=vib_raw,
        )
        gyro, accel = slbp_to_imu_timeseries(pkt_bytes)

        # Gyro: raw * 0.140 DPS (ISM330DHCX FS=4000)
        np.testing.assert_allclose(gyro.x[0], 1000 * GYRO_DPS_PER_LSB)
        np.testing.assert_allclose(gyro.y[0], -2000 * GYRO_DPS_PER_LSB)
        np.testing.assert_allclose(gyro.z[0], 3000 * GYRO_DPS_PER_LSB)

        # Accel: raw * 0.000488 g
        np.testing.assert_allclose(accel.x[0], 4000 * ACCEL_G_PER_LSB)
        np.testing.assert_allclose(accel.y[0], -5000 * ACCEL_G_PER_LSB)
        np.testing.assert_allclose(accel.z[0], 6000 * ACCEL_G_PER_LSB)


# ===========================================================================
# Vibrometry tests
# ===========================================================================


class TestVibrometryReturnsIMUTimeSeries:
    """test_vibrometry_returns_imu_timeseries -- isinstance and source."""

    def test_vibrometry_returns_imu_timeseries(
        self, sample_packet_bytes: bytes
    ) -> None:
        vib = slbp_to_vibrometry(sample_packet_bytes)
        assert isinstance(vib, IMUTimeSeries)
        assert vib.source == "IIS3DWB_VIB"
        assert vib.n_samples == N_VIB


class TestVibrometrySampleRate:
    """test_vibrometry_sample_rate -- verify 26700 Hz timing."""

    def test_vibrometry_sample_rate(self, sample_packet_bytes: bytes) -> None:
        vib = slbp_to_vibrometry(sample_packet_bytes)
        expected_duration = (N_VIB - 1) / VIB_ODR
        actual_duration = float(vib.time_s[-1] - vib.time_s[0])
        assert pytest.approx(actual_duration, rel=1e-9) == expected_duration
        assert np.all(np.diff(vib.time_s) > 0)


# ===========================================================================
# Environmental data tests
# ===========================================================================


class TestEnvironmentalData:
    """test_environmental_data -- temp conversion (2200 mc = 22.0C = 71.6F)."""

    def test_environmental_data(self) -> None:
        imu_raw = np.array([[0, 0, 0, 0, 0, 0]], dtype=np.int16)
        vib_raw = np.array([[0, 0, 0]], dtype=np.int16)
        pkt_bytes = build_slbp_packet(
            shot_id=3,
            timestamp_ms=0,
            imu_raw=imu_raw,
            vib_raw=vib_raw,
            temp_mc=2200,
        )
        env = slbp_to_env(pkt_bytes)
        assert isinstance(env, EnvironmentalData)

        # 2200 centi-Celsius -> 22.0 C -> 22.0 * 9/5 + 32 = 71.6 F
        expected_f = 71.6
        assert len(env.temperature_f) == 1
        assert pytest.approx(env.temperature_f[0], rel=1e-6) == expected_f

        # Temperature time is single-element at t=0
        assert len(env.temperature_time_s) == 1
        assert env.temperature_time_s[0] == 0.0

        # All other env fields are empty
        assert len(env.pressure_hpa) == 0
        assert len(env.pressure_time_s) == 0
        assert len(env.altitude_m) == 0
        assert len(env.altitude_time_s) == 0
        assert len(env.humidity_pct) == 0
        assert len(env.humidity_time_s) == 0


# ===========================================================================
# Raw bytes vs SLBPPacket input
# ===========================================================================


class TestAcceptsSLBPPacket:
    """Adapter functions accept both raw bytes and parsed SLBPPacket."""

    def test_accepts_slbp_packet(self, sample_packet_bytes: bytes) -> None:
        from app.slbp_protocol import parse_slbp_packet

        pkt = parse_slbp_packet(sample_packet_bytes)
        gyro, accel = slbp_to_imu_timeseries(pkt)
        assert isinstance(gyro, IMUTimeSeries)
        assert gyro.n_samples == N_IMU

        vib = slbp_to_vibrometry(pkt)
        assert isinstance(vib, IMUTimeSeries)

        env = slbp_to_env(pkt)
        assert isinstance(env, EnvironmentalData)
