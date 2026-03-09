# proteus1_golfML_v0.1

## Project
SwingLogic microsim3 — Golf swing detection on STEVAL-PROTEUS1 with ATFT ML pipeline.

## Constraints
- NO synthetic data. All data in data/ must come from real Proteus1 hardware.
- NO hallucinated outputs. Predictions from validated ATFT pipeline only.
- Ground truth required for any accuracy claims.

## Dependencies
- sovereign-lib at C:\Claude\sovereign-lib (editable install)
- STEVAL-PROTEUS1 firmware base at C:\Claude\STM_Proteus1_Dev_Kit\Software_and_Firmware\

## Architecture
Hybrid Wake/Log/Burst. See docs/plans/2026-03-09-proteus1-golfml-design.md

## Commands
- Tests: `pytest tests/ -v`
- Install: `pip install -e . && pip install -e C:\Claude\sovereign-lib`
