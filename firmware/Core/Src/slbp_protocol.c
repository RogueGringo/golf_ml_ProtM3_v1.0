/**
 * @file slbp_protocol.c
 * @brief SLBPv1 packet builder for Proteus1 firmware.
 *
 * Assembles a binary packet: header(32B) + kinematics(64B) + IMU frames
 * + VIB frames + CRC32(4B).
 *
 * CRC32 uses the standard reflected polynomial 0xEDB88320, producing
 * results identical to Python's binascii.crc32().
 */

#include "slbp_protocol.h"
#include <string.h>

/* ------------------------------------------------------------------ */
/* CRC32 — standard reflected (ISO 3309 / ITU-T V.42)                */
/* Polynomial: 0xEDB88320 (bit-reversed 0x04C11DB7)                  */
/* ------------------------------------------------------------------ */

static uint32_t crc32_update(uint32_t crc, const uint8_t *data, uint32_t len)
{
    crc = ~crc;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; bit++) {
            if (crc & 1) {
                crc = (crc >> 1) ^ 0xEDB88320u;
            } else {
                crc >>= 1;
            }
        }
    }
    return ~crc;
}

/* ------------------------------------------------------------------ */
/* Public API                                                         */
/* ------------------------------------------------------------------ */

uint32_t slbp_build_packet(
    uint8_t *buf, uint32_t buf_size,
    const slbp_header_t *header,
    const slbp_kinematics_t *kin,
    const slbp_imu_frame_t *imu_frames,
    const slbp_vib_frame_t *vib_frames)
{
    /* Compute total size */
    uint32_t imu_payload = header->imu_samples * (uint32_t)sizeof(slbp_imu_frame_t);
    uint32_t vib_payload = header->vib_samples * (uint32_t)sizeof(slbp_vib_frame_t);
    uint32_t total = (uint32_t)sizeof(slbp_header_t)
                   + (uint32_t)sizeof(slbp_kinematics_t)
                   + imu_payload
                   + vib_payload
                   + 4u;  /* CRC32 trailer */

    if (buf == NULL || buf_size < total) {
        return 0;  /* buffer too small */
    }

    uint32_t offset = 0;

    /* 1. Header */
    memcpy(buf + offset, header, sizeof(slbp_header_t));
    offset += (uint32_t)sizeof(slbp_header_t);

    /* 2. Kinematics */
    memcpy(buf + offset, kin, sizeof(slbp_kinematics_t));
    offset += (uint32_t)sizeof(slbp_kinematics_t);

    /* 3. IMU frames */
    if (imu_payload > 0 && imu_frames != NULL) {
        memcpy(buf + offset, imu_frames, imu_payload);
    }
    offset += imu_payload;

    /* 4. VIB frames */
    if (vib_payload > 0 && vib_frames != NULL) {
        memcpy(buf + offset, vib_frames, vib_payload);
    }
    offset += vib_payload;

    /* 5. CRC32 over everything preceding */
    uint32_t crc = crc32_update(0, buf, offset);
    buf[offset + 0] = (uint8_t)(crc & 0xFF);
    buf[offset + 1] = (uint8_t)((crc >> 8) & 0xFF);
    buf[offset + 2] = (uint8_t)((crc >> 16) & 0xFF);
    buf[offset + 3] = (uint8_t)((crc >> 24) & 0xFF);
    offset += 4;

    return offset;
}
