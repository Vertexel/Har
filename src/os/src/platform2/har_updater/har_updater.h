#ifndef HAR_UPDATER_H
#define HAR_UPDATER_H

#include <stdint.h>

#define HAR_UPDATE_GRACE_SECONDS 86400ULL /* 1 day (24 hours) */

typedef enum {
    HAR_UPDATE_UP_TO_DATE = 0,
    HAR_UPDATE_WAITING_GRACE = 1,
    HAR_UPDATE_APPLY_NOW = 2,
    HAR_UPDATE_DISABLED = 3
} har_update_action_t;

typedef struct {
    int auto_update_enabled;
    uint64_t grace_seconds;
    uint64_t detected_at_unix;
    char installed_version[32];
    char available_version[32];
} har_update_state_t;

har_update_action_t har_updater_decide(
    const har_update_state_t *state,
    uint64_t now_unix,
    uint64_t *remaining_seconds_out
);

#endif
