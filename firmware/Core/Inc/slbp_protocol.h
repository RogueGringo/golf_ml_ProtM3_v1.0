#ifndef SLBP_PROTOCOL_H
#define SLBP_PROTOCOL_H

#include <stdint.h>

#define SLBP_MAGIC          "SLP1"
#define SLBP_VERSION        1
#define SLBP_HEADER_SIZE    32
#define SLBP_KIN_SIZE       64
#define BLE_CHUNK_SIZE      244

#pragma pack(push, 1)

typedef struct {
    uint8_t  magic[4];
    uint8_t  version;
    uint32_t shot_id;
    uint64_t timestamp_ms;
    uint16_t imu_odr;
    uint16_t vib_odr;
    uint16_t lp_odr;
    uint32_t imu_samples;
    uint32_t vib_samples;
    int16_t  temp_mc;
    uint8_t  _reserved[3];
} slbp_header_t;

typedef struct {
    uint32_t impact_index;
    uint16_t phase_address_ms;
    uint16_t phase_backswing_ms;
    uint16_t phase_downswing_ms;
    uint16_t phase_followthru_ms;
    float    peak_gyro_z_dps;
    float    peak_gyro_mag_dps;
    float    integrated_gy_deg;
    float    integrated_gz_deg;
    float    peak_accel_g;
    float    rms_vib_post_impact;
    uint8_t  _reserved[24];
} slbp_kinematics_t;

typedef struct {
    int16_t gx, gy, gz, ax, ay, az;
} slbp_imu_frame_t;

typedef struct {
    int16_t vx, vy, vz;
} slbp_vib_frame_t;

#pragma pack(pop)

uint32_t slbp_build_packet(
    uint8_t *buf, uint32_t buf_size,
    const slbp_header_t *header,
    const slbp_kinematics_t *kin,
    const slbp_imu_frame_t *imu_frames,
    const slbp_vib_frame_t *vib_frames
);

#endif
