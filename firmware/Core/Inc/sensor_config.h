#ifndef SENSOR_CONFIG_H
#define SENSOR_CONFIG_H

#include <stdint.h>

/* ISM330DHCX 6-axis IMU */
#define ISM330_ODR_HZ           6660
#define ISM330_GYRO_FS_DPS      4000
#define ISM330_ACCEL_FS_G       16
#define ISM330_GYRO_SENS_MDPS   140.0f
#define ISM330_ACCEL_SENS_MG    0.488f

/* IIS3DWB vibrometer */
#define IIS3DWB_ODR_HZ          26700
#define IIS3DWB_ACCEL_FS_G      16
#define IIS3DWB_ACCEL_SENS_MG   0.488f

/* IIS2DLPC sentinel */
#define IIS2DLPC_ODR_HZ         1600
#define IIS2DLPC_ACCEL_FS_G     16
#define IIS2DLPC_WAKE_TH_MG     200

/* Swing detection */
#define GYRO_MOVEMENT_TH_DPS    50.0f
#define ADDRESS_QUIET_MS        200
#define POST_IMPACT_CAPTURE_MS  200
#define PRE_TRIGGER_BUFFER_MS   500

/* Ring buffer sizing: ISM330 at 6660Hz * 3.5s max = ~24000 frames */
#define ISM330_RING_FRAMES      24000
#define ISM330_FRAME_BYTES      12
/* IIS3DWB at 26700Hz * 3.5s = ~94000 frames */
#define IIS3DWB_RING_FRAMES     94000
#define IIS3DWB_FRAME_BYTES     6

#endif
