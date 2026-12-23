#include "har_updater.h"

#include <stdio.h>
#include <string.h>
#include <time.h>

har_update_action_t har_updater_decide(
    const har_update_state_t *state,
    uint64_t now_unix,
    uint64_t *remaining_seconds_out
) {
    if (remaining_seconds_out) {
        *remaining_seconds_out = 0;
    }
    if (!state || !state->auto_update_enabled) {
        return HAR_UPDATE_DISABLED;
    }
    if (strcmp(state->installed_version, state->available_version) == 0 ||
        state->available_version[0] == '\0') {
        return HAR_UPDATE_UP_TO_DATE;
    }
    if (state->detected_at_unix == 0 || now_unix < state->detected_at_unix) {
        if (remaining_seconds_out) {
            *remaining_seconds_out = state->grace_seconds;
        }
        return HAR_UPDATE_WAITING_GRACE;
    }

    uint64_t elapsed = now_unix - state->detected_at_unix;
    if (elapsed >= state->grace_seconds) {
        return HAR_UPDATE_APPLY_NOW;
    }

    if (remaining_seconds_out) {
        *remaining_seconds_out = state->grace_seconds - elapsed;
    }
    return HAR_UPDATE_WAITING_GRACE;
}

static int run_self_test(void) {
    har_update_state_t st;
    memset(&st, 0, sizeof(st));
    st.auto_update_enabled = 1;
    st.grace_seconds = HAR_UPDATE_GRACE_SECONDS;
    st.detected_at_unix = 1000000ULL;
    snprintf(st.installed_version, sizeof(st.installed_version), "1.0.0");
    snprintf(st.available_version, sizeof(st.available_version), "1.0.1");

    uint64_t rem = 0;
    if (har_updater_decide(&st, 1000000ULL, &rem) != HAR_UPDATE_WAITING_GRACE || rem != 86400ULL) {
        return 1;
    }
    if (har_updater_decide(&st, 1000000ULL + 86399ULL, &rem) != HAR_UPDATE_WAITING_GRACE || rem != 1ULL) {
        return 2;
    }
    if (har_updater_decide(&st, 1000000ULL + 86400ULL, &rem) != HAR_UPDATE_APPLY_NOW || rem != 0ULL) {
        return 3;
    }
    st.auto_update_enabled = 0;
    if (har_updater_decide(&st, 1000000ULL + 99999ULL, &rem) != HAR_UPDATE_DISABLED) {
        return 4;
    }
    st.auto_update_enabled = 1;
    snprintf(st.available_version, sizeof(st.available_version), "1.0.0");
    if (har_updater_decide(&st, 1000000ULL + 99999ULL, &rem) != HAR_UPDATE_UP_TO_DATE) {
        return 5;
    }
    printf("[har_updater] self-test passed (grace=%llus / 1 day)\n",
           (unsigned long long)HAR_UPDATE_GRACE_SECONDS);
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "--self-test") == 0) {
        return run_self_test();
    }

    har_update_state_t state;
    memset(&state, 0, sizeof(state));
    state.auto_update_enabled = 1;
    state.grace_seconds = HAR_UPDATE_GRACE_SECONDS;
    state.detected_at_unix = (uint64_t)time(NULL);
    snprintf(state.installed_version, sizeof(state.installed_version), "1.0.0");
    snprintf(state.available_version, sizeof(state.available_version), "1.0.0");

    uint64_t rem = 0;
    har_update_action_t action = har_updater_decide(&state, state.detected_at_unix, &rem);
    printf("[har_updater] version=%s policy=auto-after-24h grace=%llus action=%d remaining=%llus\n",
           state.installed_version,
           (unsigned long long)state.grace_seconds,
           (int)action,
           (unsigned long long)rem);
    return 0;
}
