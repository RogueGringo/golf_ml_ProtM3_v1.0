"""Tests for terminal dashboard formatters — plain string output."""

import pytest

from app.dashboard import format_kinematics, format_predictions, format_status


# ===========================================================================
# Tests
# ===========================================================================


class TestFormatKinematicsTable:
    """test_format_kinematics_table — verify key values appear in output."""

    def test_format_kinematics_table(self):
        kin = {
            "peak_gyro_z_dps": 2200.0,
            "peak_gyro_mag_dps": 2400.0,
            "integrated_gy_deg": 90.0,
            "integrated_gz_deg": 180.0,
            "peak_accel_g": 12.5,
            "rms_vib_post_impact": 3.7,
            "phase_address_ms": 200,
            "phase_backswing_ms": 800,
            "phase_downswing_ms": 250,
            "phase_followthru_ms": 600,
        }
        output = format_kinematics(kin)

        # All key values should appear in the formatted string
        assert "2200" in output
        assert "2400" in output
        assert "90" in output
        assert "180" in output
        assert "12.5" in output
        assert "3.7" in output
        assert "200" in output
        assert "800" in output
        assert "250" in output
        assert "600" in output

        # Should contain some label text
        assert "peak_gyro_z_dps" in output or "Peak Gyro Z" in output
        assert isinstance(output, str)
        assert len(output) > 0


class TestFormatPredictionsTable:
    """test_format_predictions_table — verify prediction values appear."""

    def test_format_predictions_table(self):
        predictions = {
            "club_speed_mph": 105.3,
            "ball_speed_mph": 155.7,
            "launch_angle_deg": 12.4,
            "spin_rate_rpm": 2800,
        }
        confidence = {
            "club_speed_mph": 0.92,
            "ball_speed_mph": 0.88,
            "launch_angle_deg": 0.95,
            "spin_rate_rpm": 0.85,
        }
        output = format_predictions(predictions, confidence)

        assert "105.3" in output
        assert "155.7" in output
        assert "12.4" in output
        assert "2800" in output
        # Confidence values should appear
        assert "0.92" in output or "92" in output
        assert isinstance(output, str)

    def test_format_predictions_without_confidence(self):
        predictions = {
            "club_speed_mph": 105.3,
            "ball_speed_mph": 155.7,
        }
        output = format_predictions(predictions)
        assert "105.3" in output
        assert "155.7" in output
        assert isinstance(output, str)


class TestFormatConnectionStatus:
    """test_format_connection_status — connected with device name."""

    def test_format_connection_status(self):
        output = format_status(connected=True, device_name="PROTEUS1_GOLF", shot_count=5)

        assert "PROTEUS1_GOLF" in output
        assert "5" in output
        # Should indicate connected state
        assert "connected" in output.lower() or "Connected" in output
        assert isinstance(output, str)


class TestFormatDisconnected:
    """test_format_disconnected — disconnected state."""

    def test_format_disconnected(self):
        output = format_status(connected=False, device_name=None)

        # Should indicate disconnected state
        assert "disconnected" in output.lower() or "Disconnected" in output
        # Should NOT contain a device name
        assert "PROTEUS1" not in output
        assert isinstance(output, str)
