"""Hardware status checker for STEVAL-PROTEUS1.

Quick diagnostic: checks SWD connection, reads core state,
scans BLE for the device.

Usage:
    python -m app.hw_status
"""
from __future__ import annotations

import asyncio
import subprocess

STM32_CLI = (
    r"C:\Program Files\STMicroelectronics\STM32Cube"
    r"\STM32CubeProgrammer\bin\STM32_Programmer_CLI.exe"
)

PROTEUS_KEYWORDS = ["PROTEUS", "STEVAL", "SWINGLOGIC", "MICROSIM", "P2PSRV"]


def check_swd() -> dict:
    """Check SWD connection status."""
    result = {"connected": False, "voltage": None, "device": None, "state": "unknown"}

    try:
        proc = subprocess.run(
            [STM32_CLI, "-c", "port=SWD", "freq=4000", "mode=HOTPLUG", "-coreReg"],
            capture_output=True, text=True, timeout=10,
        )
        output = proc.stdout + proc.stderr

        if "Unable to get core ID" in output:
            result["state"] = "deep_sleep"
            for line in output.splitlines():
                if "Voltage" in line:
                    result["voltage"] = line.split(":")[-1].strip()
                    result["connected"] = True
            return result

        if "Device name" in output:
            result["connected"] = True
            for line in output.splitlines():
                if "Voltage" in line:
                    result["voltage"] = line.split(":")[-1].strip()
                if "Device name" in line:
                    result["device"] = line.split(":")[-1].strip()

        if "PC" in output:
            for line in output.splitlines():
                stripped = line.strip()
                if stripped.startswith("PC"):
                    pc = stripped.split("=")[-1].strip()
                    result["pc"] = pc
                if stripped.startswith("XPSR"):
                    xpsr = int(stripped.split("=")[-1].strip(), 16)
                    exc_num = xpsr & 0x1FF
                    if exc_num == 0:
                        result["state"] = "running"
                    elif exc_num == 3:
                        result["state"] = "hardfault"
                    else:
                        result["state"] = f"exception_{exc_num}"

    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        result["error"] = str(e)

    return result


async def check_ble(timeout: float = 5.0) -> list[dict]:
    """Quick BLE scan for Proteus devices."""
    from bleak import BleakScanner

    found = []
    devices = await BleakScanner.discover(timeout, return_adv=True)
    for addr, (dev, adv) in devices.items():
        name = dev.name or adv.local_name or ""
        if any(k in name.upper() for k in PROTEUS_KEYWORDS):
            found.append({
                "address": addr,
                "name": name,
                "rssi": adv.rssi,
                "uuids": adv.service_uuids,
            })
    return found


def main():
    print("=== STEVAL-PROTEUS1 Hardware Status ===\n")

    # SWD check
    print("[SWD] Checking ST-LINK connection...")
    swd = check_swd()
    if swd["connected"]:
        print(f"  Connected: Yes ({swd.get('voltage', 'N/A')})")
        print(f"  Device:    {swd.get('device', 'N/A')}")
        print(f"  State:     {swd['state']}")
        if "pc" in swd:
            print(f"  PC:        {swd['pc']}")
    else:
        print(f"  Connected: No")
        if "error" in swd:
            print(f"  Error:     {swd['error']}")
    print()

    # BLE check
    print("[BLE] Scanning for Proteus devices (5s)...")
    ble_devices = asyncio.run(check_ble(5.0))
    if ble_devices:
        for d in ble_devices:
            print(f"  Found: {d['name']} ({d['address']}) RSSI: {d['rssi']}")
    else:
        print("  No Proteus BLE devices found")
        if swd["state"] == "deep_sleep":
            print("  (Board is in deep sleep - tap/move it to wake)")
    print()

    # Summary
    if swd["state"] == "deep_sleep" and not ble_devices:
        print("STATUS: Board powered, in deep sleep. Move the board to wake it.")
    elif swd["state"] == "hardfault":
        print("STATUS: HARDFAULT! Firmware crashed. Reflash needed.")
    elif swd["state"] == "running" and not ble_devices:
        print("STATUS: CPU running but no BLE advertising. Check BLE stack.")
    elif ble_devices:
        print("STATUS: Board awake and advertising over BLE!")


if __name__ == "__main__":
    main()
