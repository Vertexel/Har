#ifndef HAR_WINDOW_H
#define HAR_WINDOW_H

#include <stdint.h>

/* Material Design 3 shape & surface tokens for Har Compositor */
#define HAR_M3_CORNER_WINDOW_PX     28
#define HAR_M3_CORNER_DIALOG_PX     28
#define HAR_M3_CORNER_SHEET_PX      16
#define HAR_M3_PRIMARY_HEX          0xC2410CU /* Deep Orange M3 Primary */
#define HAR_M3_SURFACE_CONTAINER    0xFFF1EC  /* Warm Peach-Neutral Surface */

typedef enum {
    HAR_WIN_FLOATING = 0,
    HAR_WIN_MAXIMIZED = 1,
    HAR_WIN_MINIMIZED = 2,
    HAR_WIN_TILED_LEFT = 3,
    HAR_WIN_TILED_RIGHT = 4
} har_window_state_t;

typedef struct {
    uint32_t id;
    char title[64];
    int32_t x, y;
    uint32_t width, height;
    uint32_t elevation_dp;
    uint32_t corner_radius_px;
    har_window_state_t state;
    uint8_t is_debian_client;
    uint8_t focused;
} har_window_t;

int har_compositor_focus(har_window_t *wins, size_t count, uint32_t target_id);
void har_compositor_apply_m3_geometry(har_window_t *win);

#endif
