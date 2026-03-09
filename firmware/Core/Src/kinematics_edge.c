/**
 * @file kinematics_edge.c
 * @brief On-chip kinematics extraction for Proteus1 swing data.
 *
 * Populates the SLBPv1 kinematics block from the swing FSM state and
 * computes vibrometer RMS for impact quality assessment.
 */

#include "kinematics_edge.h"
#include <math.h>
#include <string.h>

/* ------------------------------------------------------------------ */

void kinematics_compute(slbp_kinematics_t *kin,
                         const swing_fsm_t *fsm,
                         uint16_t phase_addr_ms,
                         uint16_t phase_back_ms,
                         uint16_t phase_down_ms,
                         uint16_t phase_follow_ms)
{
    memset(kin, 0, sizeof(*kin));

    kin->impact_index       = fsm->impact_index;
    kin->phase_address_ms   = phase_addr_ms;
    kin->phase_backswing_ms = phase_back_ms;
    kin->phase_downswing_ms = phase_down_ms;
    kin->phase_followthru_ms = phase_follow_ms;

    kin->peak_gyro_z_dps    = fsm->peak_gyro_z_dps;
    kin->peak_gyro_mag_dps  = fsm->peak_gyro_mag_dps;
    kin->integrated_gy_deg  = fsm->integrated_gy_deg;
    kin->integrated_gz_deg  = fsm->integrated_gz_deg;
    kin->peak_accel_g       = fsm->peak_accel_g;

    /* rms_vib_post_impact is filled separately by compute_vib_rms() */
    kin->rms_vib_post_impact = 0.0f;
}

/* ------------------------------------------------------------------ */

float compute_vib_rms(const slbp_vib_frame_t *frames,
                       uint32_t n_frames,
                       float sens_mg)
{
    if (frames == NULL || n_frames == 0) {
        return 0.0f;
    }

    /*
     * Convert each frame to g, compute magnitude squared, accumulate,
     * then take sqrt of the mean — standard RMS.
     *
     * sens_mg converts raw LSB to milli-g.  Divide by 1000 to get g.
     */
    float scale = sens_mg / 1000.0f;
    double sum_sq = 0.0;

    for (uint32_t i = 0; i < n_frames; i++) {
        float vx = (float)frames[i].vx * scale;
        float vy = (float)frames[i].vy * scale;
        float vz = (float)frames[i].vz * scale;
        float mag = vx * vx + vy * vy + vz * vz;
        sum_sq += (double)mag;
    }

    return sqrtf((float)(sum_sq / (double)n_frames));
}
