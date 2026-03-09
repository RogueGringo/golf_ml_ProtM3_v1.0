/**
 * @file swing_state_machine.c
 * @brief Golf swing finite state machine for Proteus1 STM32U5 firmware.
 *
 * States: SLEEP -> WAKE -> ADDRESS -> SWING_ACTIVE -> IMPACT_DETECTED -> EXPORT
 *
 * The FSM tracks peak gyro/accel values, integrates angular velocity for
 * Y and Z axes, and detects impact via gyro-Z dropout heuristic.
 */

#include "swing_state_machine.h"
#include "sensor_config.h"
#include <math.h>
#include <string.h>

/* Internal thresholds */
#define WAKE_TO_ADDRESS_QUIET_MS    100
#define IMPACT_PEAK_MIN_DPS         500.0f
#define IMPACT_DROPOUT_RATIO        0.50f

/* Integration timestep: 1 / ISM330_ODR_HZ in seconds */
#define DT_S  (1.0f / (float)ISM330_ODR_HZ)

/* ------------------------------------------------------------------ */

static float vec3_mag(float x, float y, float z)
{
    return sqrtf(x * x + y * y + z * z);
}

static float fabsf_safe(float v)
{
    return v < 0.0f ? -v : v;
}

/* ------------------------------------------------------------------ */

void swing_fsm_init(swing_fsm_t *fsm)
{
    memset(fsm, 0, sizeof(*fsm));
    fsm->state = SWING_STATE_SLEEP;
}

/* ------------------------------------------------------------------ */

static void enter_state(swing_fsm_t *fsm, swing_state_t new_state, uint32_t tick_ms)
{
    fsm->state = new_state;
    fsm->state_enter_tick = tick_ms;
}

static void reset_swing_stats(swing_fsm_t *fsm)
{
    fsm->peak_gyro_z_dps  = 0.0f;
    fsm->peak_gyro_mag_dps = 0.0f;
    fsm->integrated_gy_deg = 0.0f;
    fsm->integrated_gz_deg = 0.0f;
    fsm->peak_accel_g      = 0.0f;
    fsm->impact_confirmed  = false;
    fsm->impact_index      = 0;
    fsm->ring_lock_index   = 0;
}

/* ------------------------------------------------------------------ */

void swing_fsm_update(swing_fsm_t *fsm,
                       float gx, float gy, float gz,
                       float ax, float ay, float az,
                       uint32_t tick_ms)
{
    float gyro_mag  = vec3_mag(gx, gy, gz);
    float accel_mag = vec3_mag(ax, ay, az);

    switch (fsm->state) {

    /* --------------------------------------------------------------- */
    case SWING_STATE_SLEEP:
        /*
         * Transition to WAKE on any motion interrupt (IIS2DLPC sentinel).
         * In this software model we transition when gyro_mag exceeds noise
         * floor — the actual wake comes from the hardware interrupt.
         */
        if (gyro_mag > GYRO_MOVEMENT_TH_DPS) {
            reset_swing_stats(fsm);
            enter_state(fsm, SWING_STATE_WAKE, tick_ms);
        }
        break;

    /* --------------------------------------------------------------- */
    case SWING_STATE_WAKE:
        /*
         * WAKE -> ADDRESS: gyro magnitude stays below threshold for
         * WAKE_TO_ADDRESS_QUIET_MS.  This filters spurious wake events.
         */
        if (gyro_mag >= GYRO_MOVEMENT_TH_DPS) {
            /* Still moving — reset the quiet timer */
            fsm->state_enter_tick = tick_ms;
        }

        if ((tick_ms - fsm->state_enter_tick) >= WAKE_TO_ADDRESS_QUIET_MS) {
            enter_state(fsm, SWING_STATE_ADDRESS, tick_ms);
        }
        break;

    /* --------------------------------------------------------------- */
    case SWING_STATE_ADDRESS:
        /*
         * ADDRESS -> SWING_ACTIVE: deliberate club motion detected
         * (gyro_mag exceeds movement threshold).
         */
        if (gyro_mag >= GYRO_MOVEMENT_TH_DPS) {
            enter_state(fsm, SWING_STATE_SWING_ACTIVE, tick_ms);
        }

        /* If golfer stays quiet too long (10 s), go back to sleep */
        if ((tick_ms - fsm->state_enter_tick) > 10000) {
            enter_state(fsm, SWING_STATE_SLEEP, tick_ms);
        }
        break;

    /* --------------------------------------------------------------- */
    case SWING_STATE_SWING_ACTIVE:
        /* Track peak values */
        if (fabsf_safe(gz) > fabsf_safe(fsm->peak_gyro_z_dps)) {
            fsm->peak_gyro_z_dps = gz;
        }
        if (gyro_mag > fsm->peak_gyro_mag_dps) {
            fsm->peak_gyro_mag_dps = gyro_mag;
        }
        if (accel_mag > fsm->peak_accel_g) {
            fsm->peak_accel_g = accel_mag;
        }

        /* Integrate angular velocity for Y and Z axes (trapezoidal approx
         * simplified to rectangular at high ODR). */
        fsm->integrated_gy_deg += gy * DT_S;
        fsm->integrated_gz_deg += gz * DT_S;

        /*
         * Impact detection heuristic:
         *   - peak_gyro_z must exceed IMPACT_PEAK_MIN_DPS
         *   - current |gyro_z| drops below 50 % of peak  =>  impact moment
         */
        if (fabsf_safe(fsm->peak_gyro_z_dps) > IMPACT_PEAK_MIN_DPS) {
            if (fabsf_safe(gz) < fabsf_safe(fsm->peak_gyro_z_dps) * IMPACT_DROPOUT_RATIO) {
                fsm->impact_confirmed = true;
                /* Record approximate ring-buffer position (tick-based) */
                fsm->impact_index = tick_ms;
                enter_state(fsm, SWING_STATE_IMPACT_DETECTED, tick_ms);
            }
        }

        /* Safety timeout: if swing lasts > 5 s with no impact, abort */
        if ((tick_ms - fsm->state_enter_tick) > 5000) {
            enter_state(fsm, SWING_STATE_SLEEP, tick_ms);
        }
        break;

    /* --------------------------------------------------------------- */
    case SWING_STATE_IMPACT_DETECTED:
        /*
         * Continue capturing POST_IMPACT_CAPTURE_MS of follow-through data,
         * still tracking peaks.
         */
        if (fabsf_safe(gz) > fabsf_safe(fsm->peak_gyro_z_dps)) {
            fsm->peak_gyro_z_dps = gz;
        }
        if (gyro_mag > fsm->peak_gyro_mag_dps) {
            fsm->peak_gyro_mag_dps = gyro_mag;
        }
        if (accel_mag > fsm->peak_accel_g) {
            fsm->peak_accel_g = accel_mag;
        }
        fsm->integrated_gy_deg += gy * DT_S;
        fsm->integrated_gz_deg += gz * DT_S;

        if ((tick_ms - fsm->state_enter_tick) >= POST_IMPACT_CAPTURE_MS) {
            fsm->shot_counter++;
            enter_state(fsm, SWING_STATE_EXPORT, tick_ms);
        }
        break;

    /* --------------------------------------------------------------- */
    case SWING_STATE_EXPORT:
        /*
         * The export state is a terminal latch.  The application layer
         * reads swing_fsm_export_ready(), builds the SLBPv1 packet,
         * sends over BLE / USB, then calls swing_fsm_init() to reset.
         */
        break;
    }
}

/* ------------------------------------------------------------------ */

swing_state_t swing_fsm_get_state(const swing_fsm_t *fsm)
{
    return fsm->state;
}

bool swing_fsm_export_ready(const swing_fsm_t *fsm)
{
    return fsm->state == SWING_STATE_EXPORT;
}
