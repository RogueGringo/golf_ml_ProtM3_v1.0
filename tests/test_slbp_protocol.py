"""Comprehensive tests for SLBPv1 binary protocol parser and builder."""

import struct
import binascii
import numpy as np
import pytest

from app.slbp_protocol import (
    SLBPHeader,
    SLBPKinematics,
    SLBPPacket,
    parse_slbp_packet,
    build_slbp_packet,
    GYRO_DPS_PER_LSB,
    ACCEL_G_PER_LSB,
)

# ---------------------------------------------------------------------------
# Helper: build a valid raw packet from scratch for testing
# ---------------------------------------------------------------------------

HEADER_FMT = "<4s B I Q HHH II h 3x"
KINEM_FMT = "<I HHHH ffffff 24x"

HEADER_SIZE = struct.calcsize(HEADER_FMT)  # 32
KINEM_SIZE = struct.calcsize(KINEM_FMT)    # 64


def _make_raw_packet(
    *,
    magic: bytes = b"SLP1",
    version: int = 1,
    shot_id: int = 42,
    timestamp_ms: int = 1_700_000_000_000,
    imu_odr: int = 6660,
    vib_odr: int = 26700,
    lp_odr: int = 1600,
    imu_samples: int = 3,
    vib_samples: int = 2,
    temp_mc: int = 2500,
    # kinematics
    impact_index: int = 100,
    phase_address_ms: int = 200,
    phase_backswing_ms: int = 800,
    phase_downswing_ms: int = 250,
    phase_followthru_ms: int = 600,
    peak_gyro_z_dps: float = 2200.0,
    peak_gyro_mag_dps: float = 2400.0,
    integrated_gy_deg: float = 90.0,
    integrated_gz_deg: float = 180.0,
    peak_accel_g: float = 12.5,
    rms_vib_post_impact: float = 3.7,
    # payloads — raw int16 values
    imu_frames: np.ndarray | None = None,
    vib_frames: np.ndarray | None = None,
) -> bytes:
    """Build a raw SLBPv1 packet (bytes) for testing."""

    header = struct.pack(
        HEADER_FMT,
        magic, version, shot_id, timestamp_ms,
        imu_odr, vib_odr, lp_odr,
        imu_samples, vib_samples,
        temp_mc,
    )
    assert len(header) == HEADER_SIZE

    kinem = struct.pack(
        KINEM_FMT,
        impact_index,
        phase_address_ms, phase_backswing_ms, phase_downswing_ms, phase_followthru_ms,
        peak_gyro_z_dps, peak_gyro_mag_dps,
        integrated_gy_deg, integrated_gz_deg,
        peak_accel_g, rms_vib_post_impact,
    )
    assert len(kinem) == KINEM_SIZE

    if imu_frames is None:
        imu_frames = np.array([
            [100, -200, 300, 400, -500, 600],
            [110, -210, 310, 410, -510, 610],
            [120, -220, 320, 420, -520, 620],
        ], dtype=np.int16)
    if vib_frames is None:
        vib_frames = np.array([
            [1000, -2000, 3000],
            [1100, -2100, 3100],
        ], dtype=np.int16)

    assert imu_frames.shape == (imu_samples, 6)
    assert vib_frames.shape == (vib_samples, 3)

    imu_bytes = imu_frames.tobytes()
    vib_bytes = vib_frames.tobytes()

    body = header + kinem + imu_bytes + vib_bytes
    crc = binascii.crc32(body) & 0xFFFFFFFF
    return body + struct.pack("<I", crc)


# ===========================================================================
# Tests
# ===========================================================================


class TestParseHeader:
    """test_parse_header — verify all header fields."""

    def test_parse_header(self):
        raw = _make_raw_packet()
        pkt = parse_slbp_packet(raw)
        h = pkt.header

        assert h.magic == b"SLP1"
        assert h.version == 1
        assert h.shot_id == 42
        assert h.timestamp_ms == 1_700_000_000_000
        assert h.imu_odr == 6660
        assert h.vib_odr == 26700
        assert h.lp_odr == 1600
        assert h.imu_samples == 3
        assert h.vib_samples == 2
        assert h.temp_mc == 2500


class TestParseKinematics:
    """test_parse_kinematics — verify all kinematics fields."""

    def test_parse_kinematics(self):
        raw = _make_raw_packet()
        pkt = parse_slbp_packet(raw)
        k = pkt.kinematics

        assert k.impact_index == 100
        assert k.phase_address_ms == 200
        assert k.phase_backswing_ms == 800
        assert k.phase_downswing_ms == 250
        assert k.phase_followthru_ms == 600
        assert pytest.approx(k.peak_gyro_z_dps) == 2200.0
        assert pytest.approx(k.peak_gyro_mag_dps) == 2400.0
        assert pytest.approx(k.integrated_gy_deg) == 90.0
        assert pytest.approx(k.integrated_gz_deg) == 180.0
        assert pytest.approx(k.peak_accel_g) == 12.5
        assert pytest.approx(k.rms_vib_post_impact) == 3.7


class TestIMUPayload:
    """test_parse_imu_payload_raw — verify int16 arrays match."""

    def test_parse_imu_payload_raw(self):
        imu = np.array([
            [100, -200, 300, 400, -500, 600],
            [110, -210, 310, 410, -510, 610],
            [120, -220, 320, 420, -520, 620],
        ], dtype=np.int16)

        raw = _make_raw_packet(imu_frames=imu)
        pkt = parse_slbp_packet(raw)

        np.testing.assert_array_equal(pkt.imu_raw, imu)
        assert pkt.imu_raw.dtype == np.int16
        assert pkt.imu_raw.shape == (3, 6)


class TestVIBPayload:
    """test_parse_vib_payload_raw — verify int16 arrays match."""

    def test_parse_vib_payload_raw(self):
        vib = np.array([
            [1000, -2000, 3000],
            [1100, -2100, 3100],
        ], dtype=np.int16)

        raw = _make_raw_packet(vib_frames=vib)
        pkt = parse_slbp_packet(raw)

        np.testing.assert_array_equal(pkt.vib_raw, vib)
        assert pkt.vib_raw.dtype == np.int16
        assert pkt.vib_raw.shape == (2, 3)


class TestCRCValidation:
    """test_crc_validation — corrupt a byte, expect ValueError with 'CRC'."""

    def test_crc_validation(self):
        raw = bytearray(_make_raw_packet())
        # Corrupt a byte in the body (not the CRC itself)
        raw[10] ^= 0xFF
        with pytest.raises(ValueError, match="CRC"):
            parse_slbp_packet(bytes(raw))


class TestBadMagic:
    """test_bad_magic_rejected — wrong magic bytes, expect ValueError with 'magic'."""

    def test_bad_magic_rejected(self):
        raw = _make_raw_packet(magic=b"XXXX")
        # Fix CRC so it passes CRC check — magic validation should still fail
        body = raw[:-4]
        # Recompute CRC with bad magic
        crc = binascii.crc32(body) & 0xFFFFFFFF
        raw_fixed = body + struct.pack("<I", crc)

        with pytest.raises(ValueError, match="magic"):
            parse_slbp_packet(raw_fixed)


class TestConvertIMUToPhysical:
    """test_convert_imu_to_physical — verify gyro/accel conversion math."""

    def test_convert_imu_to_physical(self):
        imu = np.array([
            [1000, -2000, 3000, 4000, -5000, 6000],
        ], dtype=np.int16)
        vib = np.array([[0, 0, 0], [0, 0, 0]], dtype=np.int16)

        raw = _make_raw_packet(imu_samples=1, vib_samples=2, imu_frames=imu, vib_frames=vib)
        pkt = parse_slbp_packet(raw)

        gyro_dps, accel_g = pkt.to_physical_imu()

        # Gyro columns 0-2 * 0.140 (ISM330DHCX FS=4000)
        expected_gyro = imu[:, :3].astype(np.float64) * GYRO_DPS_PER_LSB
        np.testing.assert_allclose(gyro_dps, expected_gyro)

        # Accel columns 3-5 * 0.000488
        expected_accel = imu[:, 3:].astype(np.float64) * ACCEL_G_PER_LSB
        np.testing.assert_allclose(accel_g, expected_accel)


class TestConvertVIBToPhysical:
    """test_convert_vib_to_physical — verify vibrometer conversion math."""

    def test_convert_vib_to_physical(self):
        vib = np.array([
            [1000, -2000, 3000],
            [1100, -2100, 3100],
        ], dtype=np.int16)

        raw = _make_raw_packet(vib_frames=vib)
        pkt = parse_slbp_packet(raw)

        accel_g = pkt.to_physical_vib()

        expected = vib.astype(np.float64) * ACCEL_G_PER_LSB
        np.testing.assert_allclose(accel_g, expected)


class TestRoundtrip:
    """test_roundtrip — build_slbp_packet then parse_slbp_packet, verify identity."""

    def test_roundtrip(self):
        imu = np.array([
            [100, -200, 300, 400, -500, 600],
            [110, -210, 310, 410, -510, 610],
        ], dtype=np.int16)
        vib = np.array([
            [1000, -2000, 3000],
        ], dtype=np.int16)

        raw = build_slbp_packet(
            shot_id=99,
            timestamp_ms=1_800_000_000_000,
            imu_odr=6660,
            vib_odr=26700,
            lp_odr=1600,
            imu_raw=imu,
            vib_raw=vib,
            temp_mc=2300,
            impact_index=50,
            phase_address_ms=150,
            phase_backswing_ms=700,
            phase_downswing_ms=200,
            phase_followthru_ms=500,
            peak_gyro_z_dps=1800.0,
            peak_gyro_mag_dps=2000.0,
            integrated_gy_deg=85.0,
            integrated_gz_deg=170.0,
            peak_accel_g=11.0,
            rms_vib_post_impact=2.9,
        )

        pkt = parse_slbp_packet(raw)

        assert pkt.header.magic == b"SLP1"
        assert pkt.header.version == 1
        assert pkt.header.shot_id == 99
        assert pkt.header.timestamp_ms == 1_800_000_000_000
        assert pkt.header.imu_odr == 6660
        assert pkt.header.vib_odr == 26700
        assert pkt.header.lp_odr == 1600
        assert pkt.header.imu_samples == 2
        assert pkt.header.vib_samples == 1
        assert pkt.header.temp_mc == 2300

        assert pkt.kinematics.impact_index == 50
        assert pkt.kinematics.phase_address_ms == 150
        assert pkt.kinematics.phase_backswing_ms == 700
        assert pkt.kinematics.phase_downswing_ms == 200
        assert pkt.kinematics.phase_followthru_ms == 500
        assert pytest.approx(pkt.kinematics.peak_gyro_z_dps) == 1800.0
        assert pytest.approx(pkt.kinematics.peak_gyro_mag_dps) == 2000.0
        assert pytest.approx(pkt.kinematics.integrated_gy_deg) == 85.0
        assert pytest.approx(pkt.kinematics.integrated_gz_deg) == 170.0
        assert pytest.approx(pkt.kinematics.peak_accel_g) == 11.0
        assert pytest.approx(pkt.kinematics.rms_vib_post_impact) == 2.9

        np.testing.assert_array_equal(pkt.imu_raw, imu)
        np.testing.assert_array_equal(pkt.vib_raw, vib)
