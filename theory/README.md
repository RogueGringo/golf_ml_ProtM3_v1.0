# Theory — ATFT Framework & Biomechanics References

## ATFT Paper

The Adaptive Temporal Fusion Transformer (ATFT) architecture underpins the
swing-quality prediction pipeline. See the sovereign-lib package for the
reference implementation.

## Biomechanics Reference

Swing segmentation and phase labeling follow the five-phase model:
Address, Backswing, Downswing, Impact, Follow-through.

## Validated Data

The 30-shot validation dataset (lab-collected, Proteus1 hardware) is used
for regression testing the full pipeline from SLBPv1 ingest through ATFT
prediction output.

## ATFT Schema Catalog

The five core ATFT schemas used in proteus1_golfML:

1. **IMUTimeSeries** — Raw 6-axis + 3-axis vibrometer time-series envelope
2. **SwingSegment** — Phase-labeled temporal windows with boundary indices
3. **KinematicFeatures** — Derived scalars (peak gyro, integrated angles, RMS vib)
4. **FusionInput** — Combined multi-rate tensor ready for ATFT encoder
5. **PredictionOutput** — Model output: swing quality score + confidence intervals

## Links

- sovereign-lib: ATFT reference implementation (Python package)
- SLBPv1 spec: `docs/` directory in this repository
- Sensor datasheets: ISM330DHCX, IIS3DWB, IIS2DLPC (ST Microelectronics)
