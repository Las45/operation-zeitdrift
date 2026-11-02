namespace ZweiteFront;

/// <summary>
/// Systemuhr der zweiten Batterie: Bei jedem Tick des Zeitgebers (alle 0,1 s)
/// wird die Laufzeit um 0,1 Sekunden erhöht.
/// </summary>
public interface ISystemuhr
{
    /// <summary>Ein Tick des Zeitgebers: 0,1 Sekunden sind vergangen.</summary>
    void Tick();

    /// <summary>Laufzeit seit dem Einschalten in Sekunden.</summary>
    double Sekunden { get; }
}

/// <summary>Zählt mit float (4 Byte, 24 Bit Mantisse).</summary>
public class UhrFloat : ISystemuhr
{
    private float _sekunden;

    public void Tick() => _sekunden += 0.1f;

    public double Sekunden => _sekunden;
}

/// <summary>Zählt mit double (8 Byte, 53 Bit Mantisse).</summary>
public class UhrDouble : ISystemuhr
{
    private double _sekunden;

    public void Tick() => _sekunden += 0.1;

    public double Sekunden => _sekunden;
}

/// <summary>Zählt mit decimal (16 Byte, Dezimalzahl).</summary>
public class UhrDecimal : ISystemuhr
{
    private decimal _sekunden;

    public void Tick() => _sekunden += 0.1m;

    public double Sekunden => (double)_sekunden;
}

/// <summary>Die Feuerleitung der zweiten Batterie.</summary>
public static class Feuerleitung
{
    public const long TicksProStunde = 36_000;

    /// <summary>Die Uhr, mit der die Batterie arbeitet.</summary>
    public static ISystemuhr NeueUhr() => new UhrFloat();

    /// <summary>Lässt eine Uhr die angegebene Anzahl Ticks laufen.</summary>
    public static ISystemuhr Laufen(ISystemuhr uhr, long ticks)
    {
        for (long i = 0; i < ticks; i++)
        {
            uhr.Tick();
        }
        return uhr;
    }
}
