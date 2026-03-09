#ifndef SWING_STATE_MACHINE_H
#define SWING_STATE_MACHINE_H

#include <stdint.h>
#include <stdbool.h>

typedef enum {
    SWING_STATE_SLEEP = 0,
    SWING_STATE_WAKE,
    SWING_STATE_ADDRESS,
    SWING_STATE_SWING_ACTIVE,
    SWING_STATE_IMPACT_DETECTED,
    SWING_STATE_EXPORT,
} swing_state_t;

typedef struct {
    swing_state_t state;
    uint32_t state_enter_tick;
    uint32_t ring_lock_index;
    uint32_t impact_index;
    float peak_gyro_z_dps;
    float peak_gyro_mag_dps;
    float integrated_gy_deg;
    float integrated_gz_deg;
    float peak_accel_g;
    bool impact_confirmed;
    uint32_t shot_counter;
} swing_fsm_t;

void swing_fsm_init(swing_fsm_t *fsm);
void swing_fsm_update(swing_fsm_t *fsm, float gx, float gy, float gz, float ax, float ay, float az, uint32_t tick_ms);
swing_state_t swing_fsm_get_state(const swing_fsm_t *fsm);
bool swing_fsm_export_ready(const swing_fsm_t *fsm);

#endif
