namespace HarManager;

public sealed record MemoryReport(
    int HostRamMb,
    int BaseOsReserveMb,
    int UserAppsEstimatedMb,
    int AvailableHeadroomMb,
    int ZramCapMb
);

public sealed class MemoryBroker
{
    public const int BaseOsFootprintMb = 220;

    public MemoryReport Compute(int hostRamMb, IEnumerable<DebianPackage> activePackages)
    {
        var appsMb = activePackages.Where(p => p.Installed).Sum(p => p.EstimatedRamMb);
        var headroom = Math.Max(0, hostRamMb - BaseOsFootprintMb - appsMb);
        return new MemoryReport(
            HostRamMb: hostRamMb,
            BaseOsReserveMb: BaseOsFootprintMb,
            UserAppsEstimatedMb: appsMb,
            AvailableHeadroomMb: headroom,
            ZramCapMb: hostRamMb / 2
        );
    }
}
