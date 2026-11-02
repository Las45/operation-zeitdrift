using System.Diagnostics;
using ZweiteFront;

// Lagebild: Wie genau ist die Systemzeit nach langer Laufzeit – je nach Zahlentyp?
// Start: dotnet run --project csharp/ZweiteFront

Console.WriteLine("OPERATION ZEITDRIFT · ZWEITE FRONT");
Console.WriteLine();
Console.WriteLine($"{"Laufzeit",9} | {"soll (s)",10} | {"float",14} | {"double",22} | {"decimal",12}");
Console.WriteLine(new string('-', 80));
foreach (var stunden in new[] { 1, 8, 20, 100 })
{
    long ticks = stunden * Feuerleitung.TicksProStunde;
    double f = Feuerleitung.Laufen(new UhrFloat(), ticks).Sekunden;
    double d = Feuerleitung.Laufen(new UhrDouble(), ticks).Sekunden;
    double m = Feuerleitung.Laufen(new UhrDecimal(), ticks).Sekunden;
    Console.WriteLine($"{stunden,7} h | {ticks / 10,10} | {f,14:R} | {d,22:R} | {m,12:R}");
}

Console.WriteLine();
Console.WriteLine($"Die Batterie verwendet: {Feuerleitung.NeueUhr().GetType().Name}");

Console.WriteLine();
Console.WriteLine("Speicher pro Wert:");
Console.WriteLine($"  float   {sizeof(float),2} Byte");
Console.WriteLine($"  double  {sizeof(double),2} Byte");
Console.WriteLine($"  decimal {sizeof(decimal),2} Byte");

Console.WriteLine();
Console.WriteLine("Rechenzeit für 100 h Laufzeit (3,6 Mio. Ticks), je 10-mal:");
Messe("float  ", () => new UhrFloat());
Messe("double ", () => new UhrDouble());
Messe("decimal", () => new UhrDecimal());

static void Messe(string name, Func<ISystemuhr> neu)
{
    var uhr = Stopwatch.StartNew();
    for (int i = 0; i < 10; i++)
    {
        Feuerleitung.Laufen(neu(), 100 * Feuerleitung.TicksProStunde);
    }
    Console.WriteLine($"  {name} {uhr.ElapsedMilliseconds,6} ms");
}
