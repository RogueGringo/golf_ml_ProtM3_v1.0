"""Device configuration and physical constants for Proteus1 sensors."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ISM330DHCX_Config:
    """ISM330DHCX 6-axis IMU configuration."""
    odr_hz: int = 6660
    gyro_fs_dps: int = 4000
    accel_fs_g: int = 16
    gyro_sensitivity_mdps_lsb: float = 140.0
    accel_sensitivity_mg_lsb: float = 0.488


@dataclass(frozen=True)
class IIS3DWB_Config:
    """IIS3DWB vibrometer configuration."""
    odr_hz: int = 26700
    accel_fs_g: int = 16
    accel_sensitivity_mg_lsb: float = 0.488


@dataclass(frozen=True)
class IIS2DLPC_Config:
    """IIS2DLPC ultra-low-power sentinel configuration."""
    odr_hz: int = 1600
    accel_fs_g: int = 16
    wake_threshold_mg: int = 200


@dataclass(frozen=True)
class SwingDetectionConfig:
    """Thresholds for on-device swing segmentation."""
    gyro_movement_threshold_dps: float = 50.0
    address_quiet_duration_ms: int = 200
    post_impact_capture_ms: int = 200
    pre_trigger_buffer_ms: int = 500


PROTEUS1_ISM330 = ISM330DHCX_Config()
PROTEUS1_IIS3DWB = IIS3DWB_Config()
PROTEUS1_IIS2DLPC = IIS2DLPC_Config()
SWING_DETECTION = SwingDetectionConfig()
