// m3_tokens.js - Material Design 3 orange tonal palette & typography tokens for Har OS Shell

export const HAR_M3_TOKENS = Object.freeze({
  brand: "Har",
  branding: {
    logoAsset: "assets/har_logo.png",
    installedPath: "/usr/share/har/branding/har_logo.png",
    scope: "non-boot-only",
    bootSplash: false,
    targets: ["apps-icon", "har-manager-about", "shell-topbar", "dock-launcher"]
  },
  fontFamily: "'Plus Jakarta Sans', sans-serif",
  iconFamily: "'Material Symbols Rounded'",
  monoFamily: "'JetBrains Mono', monospace",
  colors: {
    primary: "#B43C00",
    onPrimary: "#FFFFFF",
    primaryContainer: "#FFDBD0",
    onPrimaryContainer: "#3D0F00",
    secondary: "#77574B",
    secondaryContainer: "#FFDBD0",
    onSecondaryContainer: "#2C160D",
    surface: "#FFF8F6",
    surfaceContainerLowest: "#FFFFFF",
    surfaceContainerLow: "#FFF1EC",
    surfaceContainer: "#FDEAE3",
    surfaceContainerHigh: "#F7E4DD",
    surfaceContainerHighest: "#F1DFD7",
    onSurface: "#231916",
    onSurfaceVariant: "#53433E",
    outline: "#85736D",
    outlineVariant: "#D8C2BA"
  },
  shape: {
    windowRadius: 28,
    dialogRadius: 28,
    cardRadius: 16,
    buttonRadius: 9999
  },
  motion: {
    emphasizedDecel: "cubic-bezier(0.05, 0.7, 0.1, 1.0)",
    standard: "cubic-bezier(0.2, 0.0, 0.0, 1.0)"
  }
});
