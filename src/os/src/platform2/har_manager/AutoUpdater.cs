namespace HarManager;

public sealed record UpdateEvaluation(
    string Status,
    string InstalledVersion,
    string AvailableVersion,
    TimeSpan RemainingGrace,
    bool ShouldAutoApply
);

public sealed class AutoUpdater
{
    public static readonly TimeSpan GracePeriod = TimeSpan.FromDays(1); // 24 hours (86,400 s)

    public bool Enabled { get; set; } = true;

    public UpdateEvaluation Evaluate(
        string installedVersion,
        string availableVersion,
        DateTimeOffset? detectedAtUtc,
        DateTimeOffset nowUtc)
    {
        if (!Enabled)
            return new UpdateEvaluation("disabled", installedVersion, availableVersion, TimeSpan.Zero, false);

        if (string.Equals(installedVersion, availableVersion, StringComparison.OrdinalIgnoreCase))
            return new UpdateEvaluation("up-to-date", installedVersion, availableVersion, TimeSpan.Zero, false);

        if (detectedAtUtc is null)
            return new UpdateEvaluation("waiting-grace", installedVersion, availableVersion, GracePeriod, false);

        var elapsed = nowUtc - detectedAtUtc.Value;
        if (elapsed >= GracePeriod)
            return new UpdateEvaluation("apply-now", installedVersion, availableVersion, TimeSpan.Zero, true);

        return new UpdateEvaluation("waiting-grace", installedVersion, availableVersion, GracePeriod - elapsed, false);
    }
}
