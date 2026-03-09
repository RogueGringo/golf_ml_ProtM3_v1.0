"""Integration tests — full pipeline from SLBPv1 binary to extracted features.

Test 1: test_packet_to_features
    Build binary packet -> parse -> adapt -> extract features (end-to-end).

Test 2: test_session_workflow
    Create session -> add shot -> retrieve -> process with ATFT runner.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import pytest

from app.slbp_protocol import (
    MAGIC,
    build_slbp_packet,
    parse_slbp_packet,
)
from app.slbp_adapter import slbp_to_imu_timeseries, slbp_to_vibrometry
from app.atft_runner import extract_features, process_swing, SwingResult
from app.swing_session import SwingSession

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

N_IMU = 16650       # 2.5 s at 6660 Hz
N_VIB = 66750       # 2.5 s at 26700 Hz
IMU_ODR = 6660
VIB_ODR = 26700

# Gravity bias: ~1g in raw int16 at 0.488 mg/LSB -> 1.0/0.000488 ~ 2048
GRAVITY_BIAS_RAW = 2048


# ---------------------------------------------------------------------------
# Helpers — structured swing signal generation
# ---------------------------------------------------------------------------


def _build_swing_imu(n: int = N_IMU) -> np.ndarray:
    """Generate structured IMU data mimicking a real golf swing.

    Layout: (n, 6) int16 — [gx, gy, gz, ax, ay, az]

    Signal structure on gyro Z (swing plane):
      - Address / quiet  : samples 0-5000       — near zero (small noise)
      - Backswing ramp   : samples 5000-8000    — linear ramp 0 -> 400
      - Downswing ramp   : samples 8000-10000   — accelerating ramp 400 -> 2500
      - Impact spike     : samples 9990-10010   — sharp spike to 3500
      - Follow-through   : samples 10000+       — exponential decay back to ~200

    Accel Z carries ~1g gravity bias (~2048 raw) throughout.
    """
    imu = np.zeros((n, 6), dtype=np.int16)

    # --- Gyro Z: primary swing signal ---
    gz = np.zeros(n, dtype=np.float64)

    # Address: quiet phase with tiny noise
    gz[:5000] = np.random.default_rng(42).normal(0, 3, size=5000)

    # Backswing: linear ramp from ~0 to 400 LSB
    gz[5000:8000] = np.linspace(0, 400, 3000)

    # Downswing: accelerating ramp from 400 to 2500 LSB (quadratic)
    t_ds = np.linspace(0, 1, 2000)
    gz[8000:10000] = 400 + 2100 * t_ds ** 2

    # Impact spike: sharp peak at ~10000
    gz[9990:10010] = 3500

    # Follow-through: exponential decay from 2500 back to ~200
    n_follow = n - 10000
    gz[10000:] = 200 + 2300 * np.exp(-np.linspace(0, 5, n_follow))

    imu[:, 2] = np.clip(gz, -32768, 32767).astype(np.int16)

    # --- Gyro X / Y: smaller secondary signals ---
    rng = np.random.default_rng(7)
    imu[:, 0] = (gz * 0.15 + rng.normal(0, 5, n)).clip(-32768, 32767).astype(np.int16)
    imu[:, 1] = (gz * 0.10 + rng.normal(0, 5, n)).clip(-32768, 32767).astype(np.int16)

    # --- Accel Z: gravity bias (~2048 raw = ~1g) + small swing component ---
    az = np.full(n, GRAVITY_BIAS_RAW, dtype=np.float64)
    # Impact shock on accel
    az[9980:10020] += 3000
    imu[:, 5] = np.clip(az + rng.normal(0, 10, n), -32768, 32767).astype(np.int16)

    # --- Accel X / Y: small cross-axis ---
    imu[:, 3] = rng.integers(-50, 50, size=n, dtype=np.int16)
    imu[:, 4] = rng.integers(-50, 50, size=n, dtype=np.int16)

    return imu


def _build_swing_vib(n: int = N_VIB) -> np.ndarray:
    """Generate structured vibrometer data.

    Mostly quiet with a burst around impact (scaled to VIB ODR timeline).
    Impact at IMU sample 10000 / 6660 Hz = ~1.5015 s
    At VIB 26700 Hz that is sample ~40090.
    """
    rng = np.random.default_rng(13)
    vib = rng.integers(-10, 10, size=(n, 3), dtype=np.int16)

    # Impact burst in vibrometer
    vib_impact_start = 40000
    vib_impact_end = min(40200, n)
    vib[vib_impact_start:vib_impact_end, :] = rng.integers(
        -2000, 2000, size=(vib_impact_end - vib_impact_start, 3), dtype=np.int16
    )
    return vib


def _build_full_packet() -> bytes:
    """Build a complete SLBPv1 packet with structured swing data."""
    imu_raw = _build_swing_imu()
    vib_raw = _build_swing_vib()

    return build_slbp_packet(
        shot_id=100,
        timestamp_ms=1_700_000_000_000,
        imu_odr=IMU_ODR,
        vib_odr=VIB_ODR,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
        temp_mc=2200,
        impact_index=10000,
        phase_address_ms=750,
        phase_backswing_ms=450,
        phase_downswing_ms=300,
        phase_followthru_ms=500,
        peak_gyro_z_dps=30.625,
        peak_gyro_mag_dps=35.0,
        integrated_gy_deg=90.0,
        integrated_gz_deg=180.0,
        peak_accel_g=2.464,
        rms_vib_post_impact=0.8,
    )


# ===========================================================================
# Test 1: Full pipeline — packet to features
# ===========================================================================


class TestPacketToFeatures:
    """End-to-end: build SLBPv1 binary -> parse -> adapt -> extract features."""

    @pytest.fixture()
    def packet_bytes(self) -> bytes:
        return _build_full_packet()

    # --- Parse stage ---

    def test_parse_header_magic(self, packet_bytes: bytes) -> None:
        """Parsed header has correct magic bytes."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.magic == MAGIC

    def test_parse_header_version(self, packet_bytes: bytes) -> None:
        """Parsed header has version 1."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.version == 1

    def test_parse_header_shot_id(self, packet_bytes: bytes) -> None:
        """Parsed header preserves shot_id."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.shot_id == 100

    def test_parse_header_odr(self, packet_bytes: bytes) -> None:
        """Parsed header has correct sample rates."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.imu_odr == IMU_ODR
        assert pkt.header.vib_odr == VIB_ODR

    def test_parse_imu_shape(self, packet_bytes: bytes) -> None:
        """Parsed IMU raw array has expected shape."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.imu_raw.shape == (N_IMU, 6)

    def test_parse_vib_shape(self, packet_bytes: bytes) -> None:
        """Parsed VIB raw array has expected shape."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.vib_raw.shape == (N_VIB, 3)

    def test_parse_imu_sample_count(self, packet_bytes: bytes) -> None:
        """Header imu_samples matches actual payload rows."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.imu_samples == N_IMU

    def test_parse_vib_sample_count(self, packet_bytes: bytes) -> None:
        """Header vib_samples matches actual payload rows."""
        pkt = parse_slbp_packet(packet_bytes)
        assert pkt.header.vib_samples == N_VIB

    # --- Adapter stage ---

    def test_adapter_gyro_sample_count(self, packet_bytes: bytes) -> None:
        """Adapter produces gyro IMUTimeSeries with correct n_samples."""
        gyro, accel = slbp_to_imu_timeseries(packet_bytes)
        assert gyro.n_samples == N_IMU
        assert accel.n_samples == N_IMU

    def test_adapter_gyro_sample_rate(self, packet_bytes: bytes) -> None:
        """Adapter time axis implies correct sample rate."""
        gyro, _ = slbp_to_imu_timeseries(packet_bytes)
        expected_duration = (N_IMU - 1) / IMU_ODR
        actual_duration = float(gyro.time_s[-1] - gyro.time_s[0])
        assert pytest.approx(actual_duration, rel=1e-9) == expected_duration

    def test_adapter_vib_sample_count(self, packet_bytes: bytes) -> None:
        """Adapter produces vibrometry IMUTimeSeries with correct n_samples."""
        vib = slbp_to_vibrometry(packet_bytes)
        assert vib.n_samples == N_VIB

    def test_adapter_vib_sample_rate(self, packet_bytes: bytes) -> None:
        """Adapter vibrometry time axis implies correct sample rate."""
        vib = slbp_to_vibrometry(packet_bytes)
        expected_duration = (N_VIB - 1) / VIB_ODR
        actual_duration = float(vib.time_s[-1] - vib.time_s[0])
        assert pytest.approx(actual_duration, rel=1e-9) == expected_duration

    def test_adapter_accel_z_gravity_bias(self, packet_bytes: bytes) -> None:
        """Accel Z channel carries ~1g gravity bias in physical units.

        Raw value ~2048 * 0.000488 g/LSB ~ 1.0 g.
        The quiet region (samples 0-5000) should average near 1g.
        """
        _, accel = slbp_to_imu_timeseries(packet_bytes)
        mean_az_quiet = float(np.mean(accel.z[:5000]))
        assert 0.9 < mean_az_quiet < 1.1, (
            f"Expected ~1.0g, got {mean_az_quiet:.4f}g"
        )

    # --- Feature extraction stage ---

    def test_features_non_empty(self, packet_bytes: bytes) -> None:
        """Feature extraction produces a non-empty dict."""
        features = extract_features(packet_bytes, include_topo=False)
        assert isinstance(features, dict)
        assert len(features) > 0

    def test_features_have_imu_group(self, packet_bytes: bytes) -> None:
        """Features contain the 'imu' group prefix."""
        features = extract_features(packet_bytes, include_topo=False)
        groups = {k.split("__")[0] for k in features if "__" in k}
        assert "imu" in groups, f"Missing 'imu' group; got {groups}"

    def test_features_values_finite(self, packet_bytes: bytes) -> None:
        """All extracted feature values are finite."""
        features = extract_features(packet_bytes, include_topo=False)
        for key, val in features.items():
            assert np.isfinite(val), f"Non-finite value for {key}: {val}"

    def test_features_gyro_z_peak_nonzero(self, packet_bytes: bytes) -> None:
        """Gyro Z peak feature should be non-zero given the structured signal."""
        features = extract_features(packet_bytes, include_topo=False)
        gz_keys = [k for k in features if "gyro_z" in k.lower()]
        assert len(gz_keys) > 0, "No gyro_z features found"
        # At least one gyro_z feature should be substantially non-zero
        gz_vals = [abs(features[k]) for k in gz_keys]
        assert max(gz_vals) > 0.01, (
            f"All gyro_z features are near zero: {dict(zip(gz_keys, gz_vals))}"
        )


# ===========================================================================
# Test 2: Full session workflow
# ===========================================================================


class TestSessionWorkflow:
    """Create session -> add shot -> retrieve -> process with ATFT runner."""

    def test_session_create_add_retrieve(self) -> None:
        """Session workflow: create, add shot, retrieve identical bytes."""
        packet_bytes = _build_full_packet()

        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "test_session"
            session = SwingSession.create(session_dir)
            assert session.shot_count == 0

            idx = session.add_shot(packet_bytes)
            assert idx == 0
            assert session.shot_count == 1

            retrieved = session.get_shot(0)
            assert retrieved == packet_bytes

    def test_session_shot_id_from_retrieved(self) -> None:
        """Retrieved packet can be parsed and shot_id matches."""
        packet_bytes = _build_full_packet()

        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "test_session"
            session = SwingSession.create(session_dir)
            session.add_shot(packet_bytes)

            retrieved = session.get_shot(0)
            pkt = parse_slbp_packet(retrieved)
            assert pkt.header.shot_id == 100

    def test_session_edge_kinematics(self) -> None:
        """Processing a retrieved shot populates edge_kinematics."""
        packet_bytes = _build_full_packet()

        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "test_session"
            session = SwingSession.create(session_dir)
            session.add_shot(packet_bytes)

            retrieved = session.get_shot(0)
            result = process_swing(retrieved, include_topo=False)

            assert isinstance(result, SwingResult)
            assert isinstance(result.edge_kinematics, dict)
            assert "impact_index" in result.edge_kinematics
            assert result.edge_kinematics["impact_index"] == 10000
            assert "peak_gyro_z_dps" in result.edge_kinematics
            assert result.edge_kinematics["peak_gyro_z_dps"] == pytest.approx(30.625)

    def test_session_features_extracted(self) -> None:
        """Processing a retrieved shot produces non-empty features."""
        packet_bytes = _build_full_packet()

        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "test_session"
            session = SwingSession.create(session_dir)
            session.add_shot(packet_bytes)

            retrieved = session.get_shot(0)
            result = process_swing(retrieved, include_topo=False)

            assert isinstance(result.features, dict)
            assert len(result.features) > 0
            assert result.shot_id == 100
            assert result.timestamp_ms == 1_700_000_000_000

    def test_session_reload_and_process(self) -> None:
        """Reload session from disk, retrieve shot, and process successfully."""
        packet_bytes = _build_full_packet()

        with tempfile.TemporaryDirectory() as tmpdir:
            session_dir = Path(tmpdir) / "test_session"

            # Create and add
            session = SwingSession.create(session_dir)
            session.add_shot(packet_bytes)

            # Reload from disk
            reloaded = SwingSession.load(session_dir)
            assert reloaded.shot_count == 1

            # Process the reloaded shot
            retrieved = reloaded.get_shot(0)
            result = process_swing(retrieved, include_topo=False)
            assert isinstance(result, SwingResult)
            assert len(result.features) > 0
            assert result.shot_id == 100
