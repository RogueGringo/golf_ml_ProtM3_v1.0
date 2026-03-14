#!/usr/bin/env python3
"""
golf_ml_ProtM3_v1.0 — Project Launcher & Resume Menu
SwingLogic microsim3 | STEVAL-PROTEUS1 | sovereign-lib ATFT

Run: python launcher.py
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.resolve()

# ---------------------------------------------------------------------------
# Menu items
# ---------------------------------------------------------------------------

MENU = """
========================================================================
  golf_ml_ProtM3_v1.0 — SwingLogic microsim3 Dev Kit
  STEVAL-PROTEUS1 | STM32WB5MMG | sovereign-lib ATFT Pipeline
========================================================================

  HARDWARE
    1) BLE scan — find Proteus1 board
    2) BLE connect — connect and enumerate services
    3) HW status — SWD + BLE diagnostics
    4) Flash firmware — program board via STLink

  DEVELOPMENT
    5) Run tests — pytest suite (61 tests)
    6) Dashboard — Rich terminal UI (stub)
    7) Session manager — manage swing capture sessions

  PIPELINE
    8) Parse SLBP packet — decode binary swing data
    9) ATFT runner — sovereign-lib ML inference

  PROJECT
   10) Project status — git log, file tree, test count
   11) Resume guide — where we left off, next steps
    q) Quit

========================================================================
"""

def run_cmd(cmd, cwd=None):
    """Run a shell command and return exit code."""
    return subprocess.call(cmd, shell=True, cwd=cwd or PROJECT_ROOT)

def ble_scan():
    print("\n--- BLE Scan for Proteus1 ---")
    run_cmd(f'"{sys.executable}" -m app.ble_monitor')

def ble_connect():
    print("\n--- BLE Connect & Enumerate ---")
    script = r'''
import asyncio
from bleak import BleakClient, BleakScanner

async def main():
    print("Scanning...")
    devices = await BleakScanner.discover(timeout=10, return_adv=True)
    target = None
    for addr, (dev, adv) in devices.items():
        if 48 in adv.manufacturer_data:
            print(f"  Found: {adv.local_name} ({addr}) RSSI={adv.rssi}")
            target = dev
            break
    if not target:
        print("No ST device found. Is the board powered?")
        return
    print(f"Connecting to {target.address}...")
    async with BleakClient(target, timeout=15) as client:
        print(f"Connected! MTU={client.mtu_size}")
        for svc in client.services:
            print(f"\n  Service: {svc.uuid}")
            for char in svc.characteristics:
                props = ", ".join(char.properties)
                print(f"    {char.uuid} [{props}]")
        print("\nConnection successful. Board is operational.")

asyncio.run(main())
'''
    subprocess.run([sys.executable, "-c", script], cwd=PROJECT_ROOT)

def hw_status():
    print("\n--- Hardware Status ---")
    run_cmd(f'"{sys.executable}" -m app.hw_status')

def flash_firmware():
    print("\n--- Flash Firmware ---")
    cli_path = r"C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe"
    if not os.path.exists(cli_path):
        print(f"STM32CubeProgrammer not found at:\n  {cli_path}")
        print("Install from: https://www.st.com/en/development-tools/stm32cubeprog.html")
        return

    print("""
  Flash options:
    a) FP-SNS-DATAPRO1 (working BLE + sensor logging)
    b) STSW-PROTEUS condition monitoring (needs HSE/1024 mod)
    c) Bootloader only (BLE OTA mode)
    d) Back
""")
    choice = input("  Choice: ").strip().lower()

    # Base paths — adjust if your firmware is elsewhere
    fw_base = r"C:\Claude\STM_Proteus1_Dev_Kit\Software_and_Firmware\Firmware"
    bootloader = os.path.join(fw_base,
        r"FW_FunctionPacks\STM32CubeFunctionPack_PDMWBSOC2_v2.0.0\Projects\STM32WB5MMG-PROTEUS\Applications\BLE_FUOTA\Binary\PROTEUS_BLE_FUOTA_RFWKPCLK_HSE_DIV1024.bin")
    datapro_app = os.path.join(fw_base,
        r"FW_FunctionPacks\STM32CubeFunctionPack_PDMWBSOC2_v2.0.0\Utilities\SwUtilities\HS_Datalog\FP-SNS-DATAPRO1_1_1_0.bin")
    proteus_app = os.path.join(fw_base,
        r"FW_Builds\stsw-proteus\STSW-PROTEUS_v1.1.1\Projects\STEVAL-PROTEUS\Applications\BLE\BLE_CbM_LP_PLL_ota\Binary\STSW-PROTEUS_1_1_1.bin")

    def flash(bl, app=None):
        q = lambda p: f'"{p}"'
        print("  Erasing user flash...")
        subprocess.run(f'{q(cli_path)} -c port=SWD mode=UR -e [0 207]', shell=True)
        print(f"  Flashing bootloader...")
        subprocess.run(f'{q(cli_path)} -c port=SWD mode=UR -d {q(bl)} 0x08000000 -v', shell=True)
        if app:
            print(f"  Flashing app...")
            subprocess.run(f'{q(cli_path)} -c port=SWD mode=UR -d {q(app)} 0x08007000 -v', shell=True)
        print("  Resetting...")
        subprocess.run(f'{q(cli_path)} -c port=SWD mode=UR -hardRst', shell=True)
        print("  Done!")

    if choice == 'a':
        flash(bootloader, datapro_app)
    elif choice == 'b':
        print("  WARNING: STSW-PROTEUS uses LSE clock — BLE will NOT work without source mod.")
        if input("  Continue? (y/n): ").strip().lower() == 'y':
            flash(bootloader, proteus_app)
    elif choice == 'c':
        flash(bootloader)
        print("  Board is in BLE OTA mode — use STBLESensor app to upload firmware.")
    else:
        return

def run_tests():
    print("\n--- Running Tests ---")
    run_cmd(f'"{sys.executable}" -m pytest tests/ -v')

def dashboard():
    print("\n--- Dashboard ---")
    run_cmd(f'"{sys.executable}" -m app.dashboard')

def session_manager():
    print("\n--- Session Manager ---")
    print("  (Interactive session management — not yet wired to live hardware)")
    run_cmd(f'"{sys.executable}" -c "from app.swing_session import SwingSessionManager; print(SwingSessionManager.__doc__)"')

def parse_slbp():
    print("\n--- Parse SLBP Packet ---")
    print("  Provide a .slbp binary file to decode:")
    path = input("  File path (or Enter to skip): ").strip()
    if not path:
        return
    if not os.path.exists(path):
        print(f"  File not found: {path}")
        return
    script = f'''
from app.slbp_protocol import parse_slbp_packet
with open(r"{path}", "rb") as f:
    raw = f.read()
pkt = parse_slbp_packet(raw)
h = pkt.header
print(f"Shot ID: {{h.shot_id}}")
print(f"Timestamp: {{h.timestamp_ms}} ms")
print(f"IMU samples: {{h.imu_samples}} @ {{h.imu_odr}} Hz")
print(f"VIB samples: {{h.vib_samples}} @ {{h.vib_odr}} Hz")
print(f"Temp: {{h.temp_mc/100:.1f}} C")
k = pkt.kinematics
print(f"Peak gyro Z: {{k.peak_gyro_z_dps:.1f}} DPS")
print(f"Peak accel: {{k.peak_accel_g:.1f}} g")
print(f"IMU shape: {{pkt.imu_raw.shape}}, VIB shape: {{pkt.vib_raw.shape}}")
'''
    subprocess.run([sys.executable, "-c", script], cwd=PROJECT_ROOT)

def atft_runner():
    print("\n--- ATFT Pipeline Runner ---")
    print("  Requires: sovereign-lib >= 1.1.0 (editable install)")
    try:
        import sovereign_motion
        print(f"  sovereign-lib found: {sovereign_motion.__file__}")
    except ImportError:
        print("  sovereign-lib NOT installed. Install with:")
        print('    pip install -e "C:\\Claude\\sovereign-lib"')
        return
    print("  Pipeline ready. Provide SLBP data to run inference.")

def project_status():
    print("\n--- Project Status ---")
    run_cmd('git log --oneline -10', cwd=PROJECT_ROOT)
    print()
    run_cmd(f'"{sys.executable}" -m pytest tests/ --co -q 2>nul | tail -1', cwd=PROJECT_ROOT)
    print()
    print("  Key paths:")
    print(f"    Project:   {PROJECT_ROOT}")
    print(f"    Firmware:  C:\\Claude\\STM_Proteus1_Dev_Kit\\Software_and_Firmware\\Firmware\\")
    print(f"    ML lib:    C:\\Claude\\sovereign-lib\\")
    print(f"    Docs:      C:\\Claude\\STM_Proteus1_Dev_Kit\\Documentation\\")

def resume_guide():
    print("""
========================================================================
  RESUME GUIDE — Where We Left Off
========================================================================

  STATUS (2026-03-14):
    - BLE WORKING on STEVAL-PROTEUS1 board
    - FP-SNS-DATAPRO1 firmware running (sensor logging + BLE)
    - Python workbench complete: SLBPv1 parser, sovereign-lib adapter,
      ATFT runner, BLE client, session manager, dashboard
    - 15 commits, 61 tests passing

  ROOT CAUSE FOUND:
    Board requires HSE/1024 RF wakeup clock, NOT LSE.
    - CORRECT bootloader: PROTEUS_BLE_FUOTA_RFWKPCLK_HSE_DIV1024.bin
    - BROKEN bootloader:  BLE_Ota_RFWKPCLK_LSE.bin (silent BLE failure)
    - STSW-PROTEUS app hardcodes LSE in SystemClock_Config() — won't work
    - FP-SNS-DATAPRO1 uses HSE/1024 throughout — works perfectly

  BLE DEVICE INFO:
    Address:  00:80:E1:26:30:65
    Name:     DATAPRO
    Manuf:    0x0030 (STMicroelectronics)
    MTU:      251
    Services: HW (0x0001), Config (0x000F), Console (0x000E)

  NEXT STEPS (priority order):
    1. Decode PnPL/BlueST sensor data format from BLE notifications
    2. Install STM32CubeIDE for custom firmware compilation
    3. Build custom firmware with:
       - HSE/1024 clock config (not LSE!)
       - Multi-sensor burst capture (all 3 accels + gyro)
       - Golf swing FSM from our design doc
       - SLBPv1 binary export over BLE
    4. Capture first real swing data
    5. Validate ATFT pipeline end-to-end with Proteus1 data
    6. microsim3 chassis 3D CAD design

  KEY DOCS:
    - UM3000: STEVAL-PROTEUS1 getting started (power, assembly, BLE)
    - UM3396: FP-SNS-DATAPRO1 function pack (sensor logging, BLE, USB)
    - Design: docs/plans/2026-03-09-proteus1-golfml-design.md

  FLASHING PROCEDURE (from UM3396):
    1. Erase pages [0 207]
    2. Flash HSE_DIV1024 bootloader at 0x08000000
    3. Flash app at 0x08007000
    4. Hard reset
========================================================================
""")

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main():
    actions = {
        '1': ble_scan,
        '2': ble_connect,
        '3': hw_status,
        '4': flash_firmware,
        '5': run_tests,
        '6': dashboard,
        '7': session_manager,
        '8': parse_slbp,
        '9': atft_runner,
        '10': project_status,
        '11': resume_guide,
    }

    while True:
        print(MENU)
        choice = input("  Select: ").strip().lower()
        if choice in ('q', 'quit', 'exit'):
            print("\n  Goodbye.\n")
            break
        action = actions.get(choice)
        if action:
            try:
                action()
            except KeyboardInterrupt:
                print("\n  (Interrupted)")
            except Exception as e:
                print(f"\n  Error: {e}")
            input("\n  Press Enter to continue...")
        else:
            print(f"  Unknown option: {choice}")

if __name__ == "__main__":
    main()
