using HarManager;

var bridge = new DebianBridge();
var broker = new MemoryBroker();

var report = broker.Compute(16384, bridge.ListPackages());
Console.WriteLine(
    $"[HarManager] Har OS Manager ready | base_os={report.BaseOsReserveMb}MB | " +
    $"apps={report.UserAppsEstimatedMb}MB | free={report.AvailableHeadroomMb}MB | " +
    $"zram={report.ZramCapMb}MB | debian_pkgs={bridge.ListPackages().Count(p => p.Installed)} installed | " +
    $"logo=/usr/share/har/branding/har_logo.png (non-boot)"
);
