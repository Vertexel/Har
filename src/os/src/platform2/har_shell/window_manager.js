// window_manager.js - Pure window geometry & focus state machine for Har OS M3 Shell

export function createWindowState(entries) {
  return entries.map((entry, idx) => ({
    ...entry,
    zIndex: idx + 1,
    minimized: Boolean(entry.minimized),
    maximized: Boolean(entry.maximized),
    focused: idx === entries.length - 1
  }));
}

export function focusWindow(windows, targetId) {
  const maxZ = windows.reduce((m, w) => Math.max(m, w.zIndex), 0);
  return windows.map((w) =>
    w.id === targetId
      ? { ...w, minimized: false, focused: true, zIndex: maxZ + 1 }
      : { ...w, focused: false }
  );
}

export function toggleMinimize(windows, targetId) {
  return windows.map((w) =>
    w.id === targetId
      ? { ...w, minimized: !w.minimized, focused: w.minimized ? true : false }
      : w
  );
}

export function toggleMaximize(windows, targetId) {
  return windows.map((w) =>
    w.id === targetId ? { ...w, maximized: !w.maximized, focused: true } : w
  );
}

export function moveWindow(windows, targetId, nextX, nextY, bounds = { w: 1280, h: 720 }) {
  return windows.map((w) => {
    if (w.id !== targetId || w.maximized) return w;
    return {
      ...w,
      x: Math.max(0, Math.min(nextX, bounds.w - 160)),
      y: Math.max(0, Math.min(nextY, bounds.h - 100))
    };
  });
}
