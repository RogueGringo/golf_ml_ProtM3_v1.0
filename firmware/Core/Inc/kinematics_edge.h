#ifndef KINEMATICS_EDGE_H
#define KINEMATICS_EDGE_H

#include <stdint.h>
#include "slbp_protocol.h"
#include "swing_state_machine.h"

/**
 * @brief Populate an slbp_kinematics_t from the FSM's accumulated state.
 *
 * @param[out] kin       Kinematics struct to fill.
 * @param[in]  fsm       Swing FSM after reaching EXPORT state.
 * @param[in]  phase_addr_ms    Duration of ADDRESS phase (ms).
 * @param[in]  phase_back_ms    Duration of backswing phase (ms).
 * @param[in]  phase_down_ms    Duration of downswing phase (ms).
 * @param[in]  phase_follow_ms  Duration of follow-through phase (ms).
 */
void kinematics_compute(slbp_kinematics_t *kin,
                         const swing_fsm_t *fsm,
                         uint16_t phase_addr_ms,
                         uint16_t phase_back_ms,
                         uint16_t phase_down_ms,
                         uint16_t phase_follow_ms);

/**
 * @brief Compute RMS acceleration magnitude over a window of IIS3DWB frames.
 *
 * @param[in] frames     Array of vibrometer frames.
 * @param[in] n_frames   Number of frames in the window.
 * @param[in] sens_mg    Sensitivity in milli-g per LSB.
 * @return RMS value in g.
 */
float compute_vib_rms(const slbp_vib_frame_t *frames,
                       uint32_t n_frames,
                       float sens_mg);

#endif
