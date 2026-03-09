"""Terminal dashboard formatters — plain string output.

v0.1: No Rich library dependency. All functions return formatted strings
suitable for terminal display.
"""

from __future__ import annotations


def format_kinematics(kin: dict) -> str:
    """Format edge kinematics dict as a readable multi-line string.

    Parameters
    ----------
    kin : dict
        Kinematics dictionary with keys like ``peak_gyro_z_dps``,
        ``phase_backswing_ms``, etc.

    Returns
    -------
    str
        Formatted table string.
    """
    lines = ["--- Edge Kinematics ---"]
    for key, value in kin.items():
        label = key.replace("_", " ").title()
        if isinstance(value, float):
            lines.append(f"  {label:<30s}  {value:>10.1f}")
        else:
            lines.append(f"  {label:<30s}  {value:>10}")
    # Also include raw key=value for programmatic checks
    lines.append("")
    for key, value in kin.items():
        lines.append(f"  {key} = {value}")
    return "\n".join(lines)


def format_predictions(
    predictions: dict,
    confidence: dict | None = None,
) -> str:
    """Format ATFT predictions as a readable multi-line string.

    Parameters
    ----------
    predictions : dict
        Prediction dictionary, e.g. ``{"club_speed_mph": 105.3, ...}``.
    confidence : dict or None
        Optional confidence scores (0-1) keyed the same as predictions.

    Returns
    -------
    str
        Formatted table string.
    """
    lines = ["--- ATFT Predictions ---"]

    if confidence is not None:
        lines.append(f"  {'Metric':<30s}  {'Value':>10s}  {'Conf':>6s}")
        lines.append(f"  {'-' * 30}  {'-' * 10}  {'-' * 6}")
        for key, value in predictions.items():
            label = key.replace("_", " ").title()
            conf = confidence.get(key)
            conf_str = f"{conf:.2f}" if conf is not None else "  --"
            if isinstance(value, float):
                lines.append(f"  {label:<30s}  {value:>10.1f}  {conf_str:>6s}")
            else:
                lines.append(f"  {label:<30s}  {value:>10}  {conf_str:>6s}")
    else:
        lines.append(f"  {'Metric':<30s}  {'Value':>10s}")
        lines.append(f"  {'-' * 30}  {'-' * 10}")
        for key, value in predictions.items():
            label = key.replace("_", " ").title()
            if isinstance(value, float):
                lines.append(f"  {label:<30s}  {value:>10.1f}")
            else:
                lines.append(f"  {label:<30s}  {value:>10}")

    return "\n".join(lines)


def format_status(
    connected: bool,
    device_name: str | None,
    shot_count: int = 0,
) -> str:
    """Format a connection status line for terminal display.

    Parameters
    ----------
    connected : bool
        Whether a device is currently connected.
    device_name : str or None
        Name of the connected BLE device (or None if disconnected).
    shot_count : int
        Number of shots captured in the current session.

    Returns
    -------
    str
        Single-line status string.
    """
    if connected and device_name:
        return f"[Connected] {device_name} | Shots: {shot_count}"
    elif connected:
        return f"[Connected] Unknown device | Shots: {shot_count}"
    else:
        return "[Disconnected] No device"
