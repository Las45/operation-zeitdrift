# Bonusmission „Zweite Front“ (C#)

Freiwillig, nach Mission 11. Bringt bis zu **5 Bonuspunkte** und das Abzeichen „Zweite Front“.
Du brauchst das .NET SDK (Version 8 oder neuer). Ohne .NET wird die Mission einfach ausgeblendet.

## Lage

Eine zweite Batterie läuft mit einer Feuerleitung in C#. Ihre Systemuhr zählt bei jedem Tick
0,1 Sekunden dazu (`ZweiteFront/Systemuhren.cs`). Es gibt drei Uhren – mit `float`, `double`
und `decimal`. Die Batterie verwendet `Feuerleitung.NeueUhr()`.
Was zeigt diese Uhr nach 100 Stunden Laufzeit an?

## Auftrag

1. Lagebild ansehen:

   ```
   dotnet run --project csharp/ZweiteFront
   ```

2. **Reproduktionstest** in `ZweiteFront.Tests/SystemuhrTests.cs` schreiben: Die Uhr aus
   `Feuerleitung.NeueUhr()` läuft 1, 8, 20 und 100 Stunden (`Feuerleitung.Laufen`). Danach darf
   sie höchstens 1 ms vom exakten Wert abweichen.
   - Der exakte Wert ist `ticks / 10` – rechne ihn so, dass er selbst exakt ist.
   - Der Name der Testmethode muss **Drift** enthalten (z. B. `KeineDriftNachLangerLaufzeit`).
   - Parametrisiere mit `[DataTestMethod]` und `[DataRow(100)]` – das Gegenstück zu `subTest`.
   - Der Test muss jetzt **rot** sein.

3. **Fix:** Ändere `Feuerleitung.NeueUhr()` so, dass die Batterie eine Uhr verwendet, die den
   Test besteht. Danach müssen **alle** Tests grün sein:

   ```
   dotnet test csharp
   ```

4. **Preis:** Was kostet die Genauigkeit? Schau dir im Lagebild Speicher und Rechenzeit an und
   notiere deine Antwort als Kommentar über deinem Test (2–3 Sätze).

## Prüfung

Die **LAGEKARTE** in der Einsatzzentrale vergibt den Bonus, wenn

- es eine Testmethode mit „Drift“ im Namen gibt,
- `dotnet test csharp` grün ist und
- deine Tests rot werden, sobald die Batterie wieder die `float`-Uhr verwendet.

## Denkanstoß

- `float` hat 24 Bit Mantisse – so viele wie das Register der Patriot.
- Was ergibt `0.1f + 0.2f == 0.3f`? Und `0.1 + 0.2 == 0.3`? Und `0.1m + 0.2m == 0.3m`?
- Wäre es nicht am einfachsten, gar nicht in Sekunden mitzuzählen, sondern in Ticks (`long`)?
