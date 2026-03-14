"""BLE Monitor for STEVAL-PROTEUS1 board.

Continuously scans for the Proteus1 board's BLE advertisements.
The STSW-PROTEUS LP firmware wakes on accelerometer motion —
tap or move the board to trigger BLE advertising.

Usage:
    python -m app.ble_monitor [--timeout 60]
"""
from __future__ import annotations

import argparse
import asyncio
import time

from bleak import BleakScanner

PROTEUS_KEYWORDS = ["PROTEUS", "STEVAL", "SWINGLOGIC", "MICROSIM", "STM32", "P2PSRV"]


def is_proteus(name: str) -> bool:
    upper = name.upper()
    return any(k in upper for k in PROTEUS_KEYWORDS)


async def monitor(timeout: float = 60.0) -> str | None:
    """Scan BLE until a Proteus device is found or timeout."""
    print(f"BLE monitor active ({timeout}s timeout)")
    print("Tap or move the Proteus1 board to trigger wake + BLE advertising...")
    print()

    start = time.time()
    result_addr = None

    def callback(device, adv_data):
        nonlocal result_addr
        name = device.name or adv_data.local_name or ""
        elapsed = time.time() - start
        if is_proteus(name):
            print(f"  >>> PROTEUS FOUND at {elapsed:.1f}s:")
            print(f"      Address: {device.address}")
            print(f"      Name:    {name}")
            print(f"      RSSI:    {adv_data.rssi} dBm")
            if adv_data.service_uuids:
                print(f"      UUIDs:   {adv_data.service_uuids}")
            result_addr = device.address
        elif name and elapsed < 5:
            print(f"  [{elapsed:.1f}s] {device.address} - {name} (RSSI: {adv_data.rssi})")

    scanner = BleakScanner(detection_callback=callback)
    await scanner.start()

    end_time = start + timeout
    while time.time() < end_time:
        if result_addr:
            break
        await asyncio.sleep(0.5)

    await scanner.stop()

    if result_addr:
        print(f"\nProteus1 detected at {result_addr}")
    else:
        print(f"\nNo Proteus device found within {timeout}s")
        print("Ensure the board is powered and try moving it")

    return result_addr


def main():
    parser = argparse.ArgumentParser(description="BLE Monitor for STEVAL-PROTEUS1")
    parser.add_argument("--timeout", type=float, default=60.0, help="Scan timeout in seconds")
    args = parser.parse_args()
    asyncio.run(monitor(args.timeout))


if __name__ == "__main__":
    main()
