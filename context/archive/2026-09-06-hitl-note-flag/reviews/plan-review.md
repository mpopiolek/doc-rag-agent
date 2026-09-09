<!-- PLAN-REVIEW-REPORT -->
# Przegląd planu: HITL note/flag — plan implementacji

- **Plan**: `context/changes/hitl-note-flag/plan.md`
- **Tryb**: Głęboki
- **Data**: 2026-09-06
- **Werdykt**: SOLIDNY (po sortowaniu; przed: DO POPRAWKI)
- **Ustalenia**: 0 krytycznych 2 ostrzeżenia 1 obserwacja

## Werdykty

| Wymiar | Werdykt (przed sortowaniem) |
|-----------|---------|
| Zgodność ze stanem końcowym | OSTRZEŻENIE |
| Oszczędna realizacja | ZALICZONY |
| Dopasowanie architektoniczne | ZALICZONY |
| Martwe punkty | OSTRZEŻENIE |
| Kompletność planu | ZALICZONY |

## Ugruntowanie
Ugruntowanie: 5/5 ścieżek ✓, 5/5 symboli ✓, brief↔plan ✓

## Ustalenia

### F1 — /ask nie przekazuje question ani tokenu do karty odmowy

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Zgodność ze stanem końcowym
- **Lokalizacja**: Faza 2 — Szablony kart / Trasy FastAPI
- **Szczegóły**: `ask()` oddaje `refuse.html` z kontekstem `{}`; karta cytatu nie ma `question`. HITL na odmowie bez `token` w szablonie → 401; prefill pusty.
- **Poprawka**: W `ask()` przekazać `question` i `token` do obu kart; dopisać to w kontrakcie Fazy 2.
- **Decyzja**: NAPRAWIONE — poprawka w planie

### F2 — Odmowa zabrania podciągów „citations” i „data-source”, nie tylko listy cytatów

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🔎 ŚREDNI — prawdziwy kompromis; zatrzymaj się, aby go przemyśleć
- **Wymiar**: Martwe punkty
- **Lokalizacja**: Faza 2 — Testy web + README
- **Szczegóły**: `test_ask.py` i `test_source.py` asertują brak podciągów `citations`, `citation-link`, `data-source` w całym HTML odmowy. `test_source.py` nie był w 2.1.
- **Poprawka A ⭐ Zalecana**: Zostaw asercje; zakazać stringów na panelu odmowy; dodać `test_source.py` do 2.1.
- **Decyzja**: NAPRAWIONE — poprawka A

### F3 — Brak testu „bez panelu HITL” na empty-question / index / Completer

- **Waga**: 👁 OBSERWACJA
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: Pożądany stan końcowy; Czego NIE robimy
- **Szczegóły**: Zakres wyklucza HITL na trzech stanach błędu, ale pytest tego nie przypina.
- **Poprawka**: Asercje braku `data-hitl-state` / `#hitl-panel` w istniejących testach tych stanów; krok Progress 2.8.
- **Decyzja**: NAPRAWIONE — poprawka w planie
