#ifndef HAR_MEMD_H
#define HAR_MEMD_H

#include <stdint.h>

#define HAR_ISO_BUDGET_MB        200U
#define HAR_OS_RESERVE_MB        220U
#define HAR_KSM_PAGES_TO_SCAN    2048U
#define HAR_ZRAM_RATIO_PERCENT   50U

typedef struct {
    uint64_t total_ram_mb;
    uint64_t os_resident_mb;
    uint64_t available_app_mb;
    uint64_t zram_pool_mb;
    int      ksm_enabled;
    int      thp_enabled;
} har_mem_state_t;

int har_memd_read_total_mb(uint64_t *out_mb);
int har_memd_configure_ksm(void);
int har_memd_apply_cgroup_quota(const char *slice_name, uint64_t max_mb);
void har_memd_compute_state(uint64_t total_ram_mb, uint64_t os_used_mb, har_mem_state_t *out);

#endif
