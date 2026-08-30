<!-- PLAN-REVIEW-REPORT -->
# Przegląd planu: Pierwsza odpowiedź z cytatem

- **Plan**: `context/changes/first-cited-answer/plan.md`
- **Tryb**: Głęboki
- **Data**: 2026-08-27
- **Werdykt**: DO POPRAWKI (po sortowaniu: SOLIDNY)
- **Ustalenia**: 1 krytyczne 3 ostrzeżenia 1 obserwacja

## Werdykty

| Wymiar | Werdykt |
|-----------|---------|
| Zgodność ze stanem końcowym | ZALICZONY |
| Oszczędna realizacja | ZALICZONY |
| Dopasowanie architektoniczne | OSTRZEŻENIE |
| Martwe punkty | OSTRZEŻENIE |
| Kompletność planu | NIEZALICZONY |

## Ugruntowanie

Ugruntowanie: 9/9 istniejących ścieżek ✓, 6/6 symboli ✓, brief↔plan ✓

## Ustalenia

### F1 — Progress nie mapuje 1:1 na kryteria sukcesu

- **Waga**: ❌ KRYTYCZNE
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: ## Progress vs Faza 2 i Faza 3 (weryfikacja ręczna)
- **Szczegóły**: Faza 2 miała 4 punkty ręczne, Progress 3; faza 3 miała 3 punkty ręczne, Progress 2.
- **Poprawka**: Rozdziel checkboxy 2.5/2.6 oraz 3.4/3.5/3.6.
- **Decyzja**: NAPRAWIONE

### F2 — create_app() nie ma wstrzykiwania Completera, DB ani embeddera

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🔎 ŚREDNI — prawdziwy kompromis; zatrzymaj się, żeby to przemyśleć
- **Wymiar**: Dopasowanie architektoniczne
- **Lokalizacja**: Faza 2 — POST /ask i testy TestClient
- **Szczegóły**: Fabryka bez argumentów; testy F-01 tylko monkeypatchują env.
- **Poprawka A ⭐ Zalecana**: `create_app(*, completer=None, db_path=None, embedder=None)`; uvicorn bez argumentów.
- **Decyzja**: NAPRAWIONE (Poprawka A)

### F3 — search() bez embeddera woła OpenAIEmbedder()

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🔎 ŚREDNI — prawdziwy kompromis; zatrzymaj się, żeby to przemyśleć
- **Wymiar**: Martwe punkty
- **Lokalizacja**: Faza 2 — orchestracja /ask vs `search.py:108–113`
- **Szczegóły**: Default embeddera to sieć albo cichy FTS; testy z samym MockCompleter nie wystarczą.
- **Poprawka A ⭐ Zalecana**: Zawsze podawać embedder; README: klucz do embed + Completer; test braku sieci mimo env.
- **Decyzja**: NAPRAWIONE (Poprawka A)

### F4 — Faza 1 wymaga corpus_status, pakiet serwisu jest w fazie 2

- **Waga**: ⚠️ OSTRZEŻENIE
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: Faza 1 (GET /) vs Faza 2 (pakiet cited_answer)
- **Szczegóły**: Status korpusu na GET / bez miejsca na kod bez łamania izolacji `web`.
- **Poprawka**: Faza 1 startuje `cited_answer.corpus_status`; faza 2 dokłada `answer_question`.
- **Decyzja**: NAPRAWIONE

### F5 — Completer: Responses vs Chat Completions zostawione otwarte

- **Waga**: 💡 OBSERWACJA
- **Wpływ**: 🏃 NISKI — szybka decyzja; poprawka jest oczywista i wąsko zakrojona
- **Wymiar**: Kompletność planu
- **Lokalizacja**: Faza 2 — kontrakt Completera
- **Szczegóły**: Alternatywa endpointów zostawiała zgadywanie JSON.
- **Poprawka**: Chat Completions `/v1/chat/completions`, bez tools, default `gpt-4o-mini`.
- **Decyzja**: NAPRAWIONE
