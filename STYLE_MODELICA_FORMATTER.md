# Modelica Formatter Style (v0.1)

Dieses Dokument definiert den gewuenschten Zielstil fuer einen moeglichen projektinternen Modelica-Formatter.

## Ziel

- hohe Lesbarkeit bei vielen aehnlichen Deklarationsbloecken
- schnelle visuelle Erkennung von Inkonsistenzen (z. B. `Medium` vs. `MediumLiquid`)
- reproduzierbare, stabile Formatierung nach OMEdit-Aenderungen

## Kernregeln

### 1) Spaltenausrichtung

- In benannten Argumentlisten (`name = value`) stehen `=` und trennende `,` auf Spalte `40`.
- Schliessende `)` von Argumentlisten stehen auf Spalte `60`.
- `annotation(` startet auf Spalte `62`.

### 2) Abstaende um Operatoren

- Genau zwei Leerzeichen vor und nach `=`.
- Genau zwei Leerzeichen vor und nach trennendem `,` in Argumentlisten.

Beispiel:

```modelica
Modelica.Fluid.Sources.FixedBoundary brineOut(
                  redeclare package Medium  =  MediumLiquid  ,
                                    nPorts  =  1             ,
                                         p  =  p_ini
                                                                ) annotation(
```

### 3) Zeilenumbrueche

- In benannten Argumentlisten grundsaetzlich Umbruch nach jedem `,`.
- Ausnahme: `connect(...)` bleibt standardmaessig einzeilig, sofern lesbar.
- Ausnahme: Matrix-/Array-Literale werden nicht aggressiv umgebrochen.

### 4) Leerzeilen

- Nach `;` standardmaessig eine Leerzeile zwischen Deklarationsbloecken.
- Ausnahme: keine zusaetzlichen Leerzeilen innerhalb von Matrix-/Array-Literalen.

## Ausnahmen und Sicherheitsregeln

### 5) Lange linke Seite vor `=`

Wenn die linke Seite laenger ist als Spalte 40:

- kein erzwungenes „Umschreiben“ von Ausdruecken durch den Formatter
- stattdessen `overflow mode`:
  - Ausrichtung fuer diese Zeile aufgeben
  - Abstandsregel (`  =  `) trotzdem einhalten

Hinweis: Ausdrucksumstellungen (z. B. Tausch von Termen) nur manuell, nicht automatisch.

### 5a) Umbruchpraeferenz bei langen Gleichungen

Wenn eine Gleichung zu lang ist, gilt:

- bevorzugt am `=` umbrechen (nicht irgendwo im rechten Ausdruck)
- linke Seite bleibt vollstaendig in der oberen Zeile
- rechte Seite beginnt in der naechsten Zeile und wird so eingerueckt, dass `=` visuell in der Zielspalte bleibt

Bevorzugt:

```modelica
eine.sehr.lange.Variable.mit.langem.Pfad
                                    =  rhsTerm1*5 + rhsTerm2*0.01
```

Nicht bevorzugt:

```modelica
eine.sehr.lange.Variable.mit.langem.Pfad  =  rhsTerm1
*5 + rhsTerm2*0.01
```

### 5b) Extremfall: LHS und RHS sind beide sehr lang

Wenn sowohl linke als auch rechte Seite sehr lang sind:

- niemals mitten in einem Identifier umbrechen
- Umbrueche fuer die LHS nur an sicheren Trennern (z. B. `.`) erlauben
- `=` darf in diesem Extremfall allein in einer eigenen Zeile stehen
- RHS als Block umbrechen, bevorzugte Trennstellen in Reihenfolge:
  1. `+` / `-`
  2. `*` / `/`
  3. Funktionsargument-Trenner `,`
- keine automatischen semantischen Umstellungen (keine algebraischen Umschreibungen)

Beispiel:

```modelica
Ein.entsetzlich.langer.Variablenname.mit.sehr.langem.Pfad
und.noch.mehr.pfadsegmenten.die.nicht.in.eine.zeile.passen
                                    =
Noch.ein.viel.zu.langer.Ausdruck
  + mit.weiteren.termen*0.01
  + der.ebenfalls.gebrochen.werden.muss
```

### 6) Annotationen

- `annotation(` wird positioniert.
- Der Inhalt von `annotation(...)` wird in v0.1 nur minimal (Einrueckung) bearbeitet.
- Keine aggressive Umstrukturierung von `Line(...)`, `Placement(...)`, `Documentation(...)`.

### 7) Connect-Statements

- `connect(a, b)` darf eng und kompakt bleiben.
- Optional zusaetzlicher Align-Modus spaeter (nicht Teil von v0.1).

## Scope fuer v0.1-Formatter

Der erste Formatter-Durchlauf soll nur diese Bereiche veraendern:

- Komponenten-/Instanzdeklarationen mit Argumentlisten
- benannte Parameterlisten
- positionierende Klammer-/`annotation(`-Ausrichtung gemaess Spaltenregeln

Nicht Teil von v0.1:

- semantische Transformationen
- Umstellung mathematischer Ausdruecke
- tiefe Umformatierung innerhalb komplexer Annotationen

## Workflow-Empfehlung

- Nach grafischen OMEdit-Aenderungen einmal Formatter laufen lassen.
- Formatter-Ausfuehrung lokal als Skript (`scripts/format_modelica.sh`) und optional im Commit-Workflow.

## Zukunft (v0.2+)

- optionaler Align-Modus fuer `connect(...)`
- konfigurierbare Spaltenbreiten (z. B. 36/40/44)
- selektive Annotation-Formatierung pro Untertyp (`Placement`, `Line`, `Text`)
