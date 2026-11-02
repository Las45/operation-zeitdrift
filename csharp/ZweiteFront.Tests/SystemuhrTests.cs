using ZweiteFront;

namespace ZweiteFront.Tests;

[TestClass]
public class SystemuhrTests
{
    // Beispiel: so sieht ein Test mit MSTest aus. Er läuft grün.
    [TestMethod]
    public void ZehnTicksSindEineSekunde()
    {
        var uhr = Feuerleitung.Laufen(Feuerleitung.NeueUhr(), 10);
        Assert.AreEqual(1.0, uhr.Sekunden, 0.001);
    }

    // AUFTRAG (siehe ../AUFTRAG.md):
    // Schreibe hier deinen Reproduktionstest für lange Laufzeiten (1 h, 8 h, 20 h, 100 h).
    // Der Name der Testmethode muss "Drift" enthalten.
}
