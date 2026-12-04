<!-- PLAN-REVIEW-REPORT -->
# Przegląd planu: Offline eval i ślad żądania

- **Plan**: context/changes/offline-eval-trace/plan.md
- **Tryb**: Głęboki
- **Data**: 2026-09-10
- **Werdykt**: SOLIDNY (po poprawkach; przed: DO POPRAWKI)
- **Ustalenia**: 1 krytycznych 3 ostrzeżeń 0 obserwacji

## Werdykty

| Wymiar | Werdykt |
|-----------|---------|
| Zgodność ze stanem końcowym | ZALICZONY |
| Oszczędna realizacja | ZALICZONY |
| Dopasowanie architektoniczne | ZALICZONY |
| Martwe punkty | ZALICZONY |
| Kompletność planu | ZALICZONY |

## Ugruntowanie
Ugruntowanie: 5/5 ścieżek ✓ (nowe: tracing/eval/evals), 6/6 symboli ✓, brief↔plan ✓

## Ustalenia

### F1 — CallLog (ContextVar) + ThreadPoolExecutor bez izolacji

- **Waga**: ❌ KRYTYCZNE
- **Wpływ**: 🔎 ŚREDNI — prawdziwy kompromis; zatrzymaj się, aby go przemyśleć
- **Wymiar**: Martwe punkty
- **Lokalizacja**: Krytyczne szczegóły / Faza 2–3
- **Szczegóły**: Plan łączył CallLog w ContextVar z ThreadPoolExecutor(max_workers=2). CPython submit nie kopiuje kontekstu — ryzyko bleed/pustego logu dla search_used.
- **Poprawka A ⭐ Zalecana**: CallLog tworzyć/czyścić w workerze i zwracać z wynikiem case’a
  - Siła: Działa bez copy_context; jasne API per case.
  - Kompromis: Wynik case’a niesie log.
  - Pewność: WYSOKA — standardowa izolacja przy ThreadPoolExecutor.
  - Martwy punkt: Thread-safety klienta Langfuse przy live nie sprawdzana.
- **Poprawka B**: concurrency=1 w MVP albo copy_context().run na każdy submit
  - Siła: Minimalna zmiana modelu CallLog.
  - Kompromis: concurrency=1 spowalnia live; copy_context łatwo pominąć.
  - Pewność: ŚREDNIA.
  - Martwy punkt: copy_context + współdzielony mutable log nadal może bleedować.
- **Decyzja**: NAPRAWIONE (Poprawka A)

### F2 — Sprzeczność: empty-question a flush/trace

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: Faza 1 — Root span na /ask
- **Szczegóły**: Kontrakt mieszał „tylko niepuste pytanie” z „empty-question też flushuje”.
- **Poprawka**: Uściślij: empty-question bez with_trace; with_trace+flush tylko na gałęzi z niepustym pytaniem.
- **Decyzja**: NAPRAWIONE

### F3 — Span complete vs zamknięcie conn przed completer

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: Faza 2 — Instrumentacja w answer_question
- **Szczegóły**: finally zamyka SQLite przed completer.complete; plan nie wskazywał placementu spanów.
- **Poprawka**: Spany gate/search w try; span complete po try/finally.
- **Decyzja**: NAPRAWIONE

### F4 — Dataset 10–20 @ 100% na seedzie 3 plików niedoprecyzowany

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🔎 ŚREDNI — prawdziwy kompromis; zatrzymaj się, aby go przemyśleć
- **Wymiar**: Martwe punkty
- **Lokalizacja**: Faza 3 — Dataset JSON
- **Szczegóły**: Exit 0 @ 100% must bez miksu expectów na cienkim seedzie 3 plików.
- **Poprawka A ⭐ Zalecana**: Minimalny miks cite/nonsense + zgodność z _to_fts_query
  - Siła: Implementator wie, jak ułożyć JSON pod 100% mock.
  - Kompromis: Dataset wąski tematycznie (świadomie).
  - Pewność: WYSOKA — istniejące testy golden/nonsense.
  - Martwy punkt: Dokładne N/M nie z PRD (tylko ≥10 łącznie).
- **Poprawka B**: Obniż próg poniżej 100% albo skip
  - Siła: Mniej kruchy CI.
  - Kompromis: Słabszy dowód FR-010 pod CV.
  - Pewność: ŚREDNIA — sprzeczne z kontraktem fazy.
  - Martwy punkt: Próg „wystarczający” pod CV nie ustalony.
- **Decyzja**: NAPRAWIONE (Poprawka A)
