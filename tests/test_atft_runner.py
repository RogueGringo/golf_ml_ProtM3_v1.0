"""Tests for ATFT pipeline runner."""

import numpy as np
import pytest

from app.slbp_protocol import build_slbp_packet
from app.atft_runner import SwingResult, extract_features, process_swing

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

N_IMU = 16650       # ~2.5 s at 6660 Hz
N_VIB = 66750       # ~2.5 s at 26700 Hz
IMU_ODR = 6660
VIB_ODR = 26700

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def swing_packet_bytes() -> bytes:
    """Build a test SLBP packet with plausible-ish swing signal.

    Gyro Z has a gentle ramp then a sharp spike near sample 10000
    so that phase detection has something to work with.
    """
    rng = np.random.default_rng(99)

    # IMU: (N_IMU, 6) int16  [gx, gy, gz, ax, ay, az]
    imu_raw = rng.integers(-50, 50, size=(N_IMU, 6), dtype=np.int16)

    # Gyro Z ramp: linearly increase from 0 to 500 over first 10000 samples
    gz_ramp = np.linspace(0, 500, 10000, dtype=np.float64)
    imu_raw[:10000, 2] = gz_ramp.astype(np.int16)

    # Gyro Z spike at sample 10000: simulate impact region
    imu_raw[9900:10100, 2] = 2000

    # Accel Z: small baseline with a bump near impact
    imu_raw[:, 5] = rng.integers(100, 200, size=N_IMU, dtype=np.int16)
    imu_raw[9900:10100, 5] = 3000

    # VIB
    vib_raw = rng.integers(-20, 20, size=(N_VIB, 3), dtype=np.int16)

    return build_slbp_packet(
        shot_id=42,
        timestamp_ms=1_700_000_000_000,
        imu_odr=IMU_ODR,
        vib_odr=VIB_ODR,
        imu_raw=imu_raw,
        vib_raw=vib_raw,
        temp_mc=2200,
        impact_index=10000,
        phase_address_ms=300,
        phase_backswing_ms=800,
        phase_downswing_ms=250,
        phase_followthru_ms=600,
        peak_gyro_z_dps=17.5,
        peak_gyro_mag_dps=20.0,
        integrated_gy_deg=90.0,
        integrated_gz_deg=180.0,
        peak_accel_g=1.464,
        rms_vib_post_impact=0.5,
    )


# ===========================================================================
# Feature extraction tests
# ===========================================================================


class TestExtractFeaturesReturnsDict:
    """test_extract_features_returns_dict -- non-empty dict from packet."""

    def test_extract_features_returns_dict(
        self, swing_packet_bytes: bytes
    ) -> None:
        features = extract_features(swing_packet_bytes, include_topo=False)
        assert isinstance(features, dict)
        assert len(features) > 0


class TestFeaturesHaveGroupPrefixes:
    """test_features_have_group_prefixes -- at least 'imu' and 'phase' groups."""

    def test_features_have_group_prefixes(
        self, swing_packet_bytes: bytes
    ) -> None:
        features = extract_features(swing_packet_bytes, include_topo=False)
        groups = {k.split("__")[0] for k in features.keys() if "__" in k}
        assert "imu" in groups, f"Missing 'imu' group; got {groups}"
        assert "phase" in groups, f"Missing 'phase' group; got {groups}"


class TestFeatureValuesAreFinite:
    """test_feature_values_are_finite -- all values np.isfinite."""

    def test_feature_values_are_finite(
        self, swing_packet_bytes: bytes
    ) -> None:
        features = extract_features(swing_packet_bytes, include_topo=False)
        for key, val in features.items():
            assert np.isfinite(val), f"Non-finite value for {key}: {val}"


class TestProcessSwingReturnsResult:
    """test_process_swing_returns_result -- SwingResult with features and edge_kinematics."""

    def test_process_swing_returns_result(
        self, swing_packet_bytes: bytes
    ) -> None:
        result = process_swing(swing_packet_bytes, include_topo=False)
        assert isinstance(result, SwingResult)

        # Features populated
        assert isinstance(result.features, dict)
        assert len(result.features) > 0

        # edge_kinematics populated from SLBPPacket.kinematics
        assert isinstance(result.edge_kinematics, dict)
        assert "peak_gyro_z_dps" in result.edge_kinematics
        assert "impact_index" in result.edge_kinematics
        assert result.edge_kinematics["peak_gyro_z_dps"] == pytest.approx(17.5)

        # shot_id and timestamp_ms from header
        assert result.shot_id == 42
        assert result.timestamp_ms == 1_700_000_000_000

        # predictions/confidence are dicts (possibly empty if no model)
        assert isinstance(result.predictions, dict)
        assert isinstance(result.confidence, dict)

        # manifold_status is a string
        assert isinstance(result.manifold_status, str)
