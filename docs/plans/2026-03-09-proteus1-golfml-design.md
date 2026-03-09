# Proteus1 GolfML v0.1 — System Design

**Date**: 2026-03-09
**Product**: SwingLogic microsim3
**Hardware**: STEVAL-PROTEUS1 (STM32WB5MMG)
**ML Backend**: sovereign-lib v1.1.0 (ATFT pipeline)

## 1. System Overview

A golf swing detection and analysis system built on the STEVAL-PROTEUS1 evaluation board,
mounted on a club shaft below the grip via a 3D-printed modular chassis (microsim3).
The system captures high-rate IMU + vibrometry data during the swing, computes on-chip
kinematics, and exports data over BLE to a Python dev workbench that runs the full
Adaptive Topological Field Theory (ATFT) pipeline to predict 18 GCQuad-equivalent
launch monitor outputs.

## 2. Architecture: Hybrid Wake/Log/Burst

### 2.1 Sensor Suite (All Three Active)

| Sensor | Type | ODR | Range | Role |
|--------|------|-----|-------|------|
| IIS2DLPC | 3-axis accel | 1.6 kHz | +/-16g | Wake sentinel (~1uA) |
| ISM330DHCX | 6-axis IMU | 6.66 kHz | +/-4000 DPS, +/-16g | Primary motion data |
| IIS3DWB | 3-axis accel vibrometer | 26.7 kHz | +/-16g | Post-impact fractal features |
| STTS22H | Temperature | On-demand | -40 to +125C | Environmental compensation |

### 2.2 Firmware State Machine (6 States)

```
SLEEP --> WAKE --> ADDRESS --> SWING_ACTIVE --> IMPACT_DETECTED --> EXPORT --> SLEEP
  ^                                                                    |
  |____________________________________________________________________|
```

1. **SLEEP**: IIS2DLPC sentinel only. Board in STOP mode. ~1uA total.
2. **WAKE**: IIS2DLPC threshold crossed. Power up ISM330DHCX + IIS3DWB. Start 500ms pre-trigger ring buffer. BLE advertising.
3. **ADDRESS**: Gyro magnitude < 50 DPS for >200ms. All sensors at max rate. Ring buffer active.
4. **SWING_ACTIVE**: Gyro magnitude crossed 50 DPS. Lock ring buffer start point. Max rate logging. No BLE data transfer.
5. **IMPACT_DETECTED**: Peak |gyro_z| found. Continue 200ms post-impact capture. Compute on-chip kinematics.
6. **EXPORT**: Stop high-rate sensors. Package SLBPv1 binary. Burst over BLE. Archive to NOR flash. Return to SLEEP.

### 2.3 On-Chip Kinematics (Cortex-M4)

Computed in IMPACT_DETECTED state before export:
- Phase durations (address, backswing, downswing, follow-through) in ms
- Peak |omega_z| and |omega_mag| in DPS
- Integrated gy and gz (takeaway alarm: first 200ms)
- Peak acceleration magnitude
- IIS3DWB RMS in 10ms post-impact window

## 3. Binary Protocol: SLBPv1

### 3.1 Packet Structure

| Section | Size | Contents |
|---------|------|----------|
| HEADER | 32 B | Magic "SLP1", version, shot ID, timestamp, ODRs, sample counts, temperature |
| KINEMATICS | 64 B | impact_index, phase durations, peak omega, integrals, post-impact RMS |
| IMU PAYLOAD | ~200 KB | ISM330DHCX frames: int16[6] per sample (gx,gy,gz,ax,ay,az) |
| VIB PAYLOAD | ~400 KB | IIS3DWB frames: int16[3] per sample (vx,vy,vz) |
| CRC32 | 4 B | Integrity check |

### 3.2 Size Per Swing

~600 KB total for a 2.5s active window.
BLE 5.2 2M PHY transfer: ~3.5 seconds.

### 3.3 Raw-to-Physical Conversion

- ISM330DHCX gyro: raw LSB x 8.75 mdps/LSB (at +/-4000 DPS FS)
- ISM330DHCX accel: raw LSB x 0.488 mg/LSB (at +/-16g FS)
- IIS3DWB accel: raw LSB x 0.488 mg/LSB (at +/-16g FS)

## 4. Project Structure

```
C:\Claude\proteus1_golfML_v0.1\
+-- firmware\           STM32 firmware (C, STM32CubeIDE)
|   +-- Core\Inc\       swing_state_machine.h, sensor_config.h, slbp_protocol.h,
|   |                   kinematics_edge.h, ble_export.h
|   +-- Core\Src\       Corresponding .c implementations
|   +-- Drivers\        BSP from DATAPRO1 function pack
|   +-- Middlewares\    FreeRTOS, BLE stack, FatFS
|   +-- proteus1_golfml.ioc
|
+-- app\                Python dev workbench
|   +-- proteus_ble.py  BLE client (bleak)
|   +-- proteus_usb.py  USB WCID fallback
|   +-- slbp_parser.py  SLBPv1 binary -> numpy
|   +-- swing_session.py Session management
|   +-- atft_runner.py  sovereign-lib pipeline wrapper
|   +-- dashboard.py    Rich terminal UI
|   +-- config.py       Device/threshold config
|
+-- mobile\             Android BLE companion (v0.1 stub)
+-- cad\                microsim3 pod + shaft mount STEPs
+-- theory\             ATFT paper, biomechanics reference
+-- data\               raw\ processed\ ground_truth\ (real data only)
+-- tests\              Parser, FSM, integration tests
+-- docs\plans\         Design documents
+-- pyproject.toml      Dependencies
+-- CLAUDE.md           Project conventions
```

## 5. Data Pipeline

```
Proteus1 (on-shaft)
  --> IIS2DLPC wake --> ISM330DHCX+IIS3DWB max rate
  --> Firmware phase detection + impact detection
  --> On-chip kinematics
  --> SLBPv1 binary packet
  --> BLE burst / NOR flash archive

Python Workbench
  --> slbp_parser.py: binary -> IMUTimeSeries + VibrometryTimeSeries
  --> sovereign_motion.features.extract_full_features():
      IMU(33) + Phase(16) + Kinematic(15) + Engine(9) + Topo(21)
      + Downswing(10) + Impact(9) + Firmware(38) + Fractal(6)
      = 157 features
  --> sovereign_motion.prediction.InferencePipeline:
      18 targets (CHS, BS, LA, LD, Smash, Spin, FTP, etc.)
  --> sovereign_motion.physics.golf.manifold_auditor:
      LOCKED / DIVERGENT verdict + per-dimension deviations
```

## 6. Dimensional Advantage

The Proteus1 sensor suite provides a significant upgrade over the BMI270 baseline:

| Metric | BMI270 (validated) | Proteus1 ISM330DHCX | Proteus1 IIS3DWB |
|--------|-------------------|---------------------|------------------|
| Gyro ODR | 1654 Hz | 6660 Hz | N/A (accel only) |
| Accel ODR | 1654 Hz | 6660 Hz | 26700 Hz |
| Gyro Nyquist | 827 Hz | 3330 Hz | N/A |
| Accel Nyquist | 827 Hz | 3330 Hz | 13350 Hz |
| Fractal resolution | ~400Hz torsional mode barely resolved | 8x oversampled | 33x oversampled |
| Gyro FS | +/-2000 DPS | +/-4000 DPS | N/A |

The IIS3DWB at 26.7kHz gives 33x oversampling of the ~400Hz post-impact torsional mode
that distinguishes center vs toe strikes. ATFT Schema II (Viscoelastic Harmonic) becomes
the strongest signal source rather than a marginal one.

## 7. Constraints

- **No synthetic data**: All data in data/ must come from real Proteus1 hardware captures.
  No mock/generated swing data in the production path.
- **No hallucinated outputs**: Predictions must come from the validated ATFT pipeline with
  real features. No fabricated confidence intervals or made-up accuracy claims.
- **Ground truth required for validation**: Any accuracy claims require simultaneous
  GCQuad/FSX PRO capture for comparison.
- **Theory grounded**: All mathematical claims trace to the ATFT paper and validated
  30-shot session results from sovereign-lib.

## 8. Hardware Integration

### 8.1 Physical Setup
- STEVAL-PROTEUS1 connected via STLINK-V3MINI for flashing/debug
- USB Micro-B for power + backup data transfer
- LiPo battery (3.7V 480mAh) for untethered operation
- microsim3 3D-printed chassis: modular pod (SoC+battery) docks into club-specific shaft mounts

### 8.2 Development Toolchain
- STM32CubeIDE for firmware development
- STM32CubeMX for peripheral configuration (.ioc file)
- Python 3.11+ with sovereign-lib for ML pipeline
- bleak library for BLE communication
- Rich library for terminal dashboard

## 9. Dependencies

### Firmware
- STM32CubeWB HAL drivers
- FreeRTOS
- STM32_WPAN (BLE stack)
- FatFS (NOR flash)
- BSP from FP-SNS-DATAPRO1 v1.1.0

### Python
- sovereign-lib >= 1.1.0 (local editable install)
- bleak >= 0.21.0 (BLE)
- rich >= 13.0 (terminal UI)
- numpy, scipy, scikit-learn (via sovereign-lib)
- h5py (data storage)
