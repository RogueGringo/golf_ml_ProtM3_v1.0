"""ATFT (Adapt-Transform-Feature-Test) pipeline runner.

Bridges SLBPv1 packets through sovereign-lib feature extraction and
optional inference, producing a SwingResult for downstream consumption.
"""

from __future__ import annotations

import dataclasses
import logging
from dataclasses import dataclass, field
from typing import Any

from sovereign_motion.features.pipeline import extract_full_features

from app.slbp_adapter import slbp_to_env, slbp_to_imu_timeseries
from app.slbp_protocol import SLBPPacket, parse_slbp_packet

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass
class SwingResult:
    """Full pipeline result for a single swing."""

    features: dict[str, float]
    predictions: dict[str, float]
    confidence: dict[str, float]
    manifold_status: str
    edge_kinematics: dict[str, Any]
    shot_id: int
    timestamp_ms: int


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ensure_packet(packet_or_bytes: SLBPPacket | bytes) -> SLBPPacket:
    """Accept either raw bytes or a parsed SLBPPacket."""
    if isinstance(packet_or_bytes, (bytes, bytearray)):
        return parse_slbp_packet(packet_or_bytes)
    return packet_or_bytes


def _kinematics_to_dict(pkt: SLBPPacket) -> dict[str, Any]:
    """Extract edge-computed kinematics from the SLBP kinematics block."""
    return dataclasses.asdict(pkt.kinematics)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def extract_features(
    packet_or_bytes: SLBPPacket | bytes,
    include_topo: bool = True,
) -> dict[str, float]:
    """Parse an SLBPv1 packet and extract sovereign-lib features.

    Parameters
    ----------
    packet_or_bytes : SLBPPacket or bytes
        Parsed packet or raw SLBP bytes.
    include_topo : bool
        Whether to compute topology features (slower).

    Returns
    -------
    dict[str, float]
        Group-prefixed feature dictionary.
    """
    pkt = _ensure_packet(packet_or_bytes)
    gyro, accel = slbp_to_imu_timeseries(pkt)
    env = slbp_to_env(pkt)
    return extract_full_features(
        gyro, accel, env=env, include_topo=include_topo,
    )


def process_swing(
    packet_or_bytes: SLBPPacket | bytes,
    include_topo: bool = True,
) -> SwingResult:
    """Full pipeline: parse -> adapt -> extract features -> optionally predict.

    Parameters
    ----------
    packet_or_bytes : SLBPPacket or bytes
        Parsed packet or raw SLBP bytes.
    include_topo : bool
        Whether to compute topology features (slower).

    Returns
    -------
    SwingResult
        Contains features, optional predictions, edge kinematics, and metadata.
    """
    pkt = _ensure_packet(packet_or_bytes)

    # --- Feature extraction ---
    gyro, accel = slbp_to_imu_timeseries(pkt)
    env = slbp_to_env(pkt)
    features = extract_full_features(
        gyro, accel, env=env, include_topo=include_topo,
    )

    # --- Optional inference ---
    predictions: dict[str, float] = {}
    confidence: dict[str, float] = {}
    manifold_status: str = "no_model"

    try:
        from sovereign_motion.prediction.inference import InferencePipeline

        pipeline = InferencePipeline.load()
        result = pipeline.predict_from_features(features)
        predictions = result.predictions
        confidence = result.confidence
        manifold_status = result.manifold_status
    except Exception as exc:
        logger.debug("Inference unavailable, features-only mode: %s", exc)

    return SwingResult(
        features=features,
        predictions=predictions,
        confidence=confidence,
        manifold_status=manifold_status,
        edge_kinematics=_kinematics_to_dict(pkt),
        shot_id=pkt.header.shot_id,
        timestamp_ms=pkt.header.timestamp_ms,
    )
