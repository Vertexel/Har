// shell.js - Har OS Shell coordinator connecting har_compositor (C), har_core (Haskell), and HarManager (C#)
import { HAR_M3_TOKENS } from "./m3_tokens.js";
import { createWindowState, focusWindow, moveWindow, toggleMaximize, toggleMinimize } from "./window_manager.js";

export class HarShell {
  constructor(initialWindows = []) {
    this.tokens = HAR_M3_TOKENS;
    this.windows = createWindowState(initialWindows);
  }

  getBranding() {
    return this.tokens.branding;
  }

  dispatch(action, payload) {
    switch (action) {
      case "FOCUS":
        this.windows = focusWindow(this.windows, payload.id);
        break;
      case "MINIMIZE":
        this.windows = toggleMinimize(this.windows, payload.id);
        break;
      case "MAXIMIZE":
        this.windows = toggleMaximize(this.windows, payload.id);
        break;
      case "MOVE":
        this.windows = moveWindow(this.windows, payload.id, payload.x, payload.y, payload.bounds);
        break;
      default:
        break;
    }
    return this.windows;
  }
}
