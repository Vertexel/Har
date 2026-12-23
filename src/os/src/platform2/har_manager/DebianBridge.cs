namespace HarManager;

public sealed record DebianPackage(
    string Name,
    string Category,
    string Version,
    double DiskMb,
    int EstimatedRamMb,
    bool Installed
);

public sealed class DebianBridge
{
    private readonly List<DebianPackage> _catalog =
    [
        new("gcc",        "Development", "14.2.0-19",   48.2,  320, true),
        new("ghc",        "Development", "9.6.6-2",     92.4,  540, false),
        new("blender",    "Creative",    "4.2.1-3",    184.0, 2048, false),
        new("kicad",      "Engineering", "8.0.4-1",    142.6, 1280, false),
        new("postgresql", "Data",        "16.4-2",      36.5,  768, false),
        new("docker.io",  "Containers",  "27.3.1-1",    64.8,  512, true),
        new("python3",    "Development", "3.12.7-1",    28.4,   96, true),
        new("libreoffice","Personal",    "24.8.2-1",   168.0,  640, false)
    ];

    public IReadOnlyList<DebianPackage> ListPackages() => _catalog.AsReadOnly();

    public DebianPackage? SetInstalled(string packageName, bool installed)
    {
        var idx = _catalog.FindIndex(p => string.Equals(p.Name, packageName, StringComparison.OrdinalIgnoreCase));
        if (idx < 0) return null;
        var updated = _catalog[idx] with { Installed = installed };
        _catalog[idx] = updated;
        Console.WriteLine($"[HarManager] dpkg {(installed ? "install" : "remove")} {updated.Name} ({updated.Version})");
        return updated;
    }

    public double TotalUserDiskMb() => _catalog.Where(p => p.Installed).Sum(p => p.DiskMb);
}
