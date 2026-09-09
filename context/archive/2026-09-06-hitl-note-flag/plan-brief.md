# HITL note/flag — krótki plan

> Pełny plan: `context/changes/hitl-note-flag/plan.md`

## Co i dlaczego

Analityk po karcie cytatu albo odmowy może poprosić o skutek uboczny (notatka albo flaga), zobaczyć waiting i zatwierdzić albo odrzucić. Bez tego fragmentu portfolio zostaje samym RAG z cytatem (FR-012 / S-03).

## Punkt wyjścia

Działa sesja `/ask` (cytat albo „nie wiem”), token na każdej trasie, Completer bez tooli. Nie ma waiting, approve ani trwałego artefaktu akcji.

## Pożądany stan końcowy

Na karcie wyniku widać panel HITL. Zatwierdzenie zostawia wiersz w `.data/hitl.db` i wpis w `.data/hitl-log.md`. Odrzucenie nic nie zapisuje. Demo da się kliknąć i pokazać plik logu.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) |
| ------------------------------ | ----------------- | ----------------- |
| Narzędzie | Jedno, rodzaj note lub flag | Zgodne z shape notes („jedno narzędzie”), bez dwóch stosów UI |
| Kiedy | Po cytacie i po odmowie | HITL nie jest tylko nagrodą za trafienie retrieval |
| Wyzwolenie | Przyciski na karcie, nie LLM | Dziś nie ma pętli tooli; CV potrzebuje waiting+approve, nie agenta |
| Po approve | SQLite + dopisanie Markdown | Trwałość do demo + plik łatwy do screenshotu |
| Waiting | Jedna na raz; reject nic nie persistuje | Prosty model; odrzucenie nie śmieci logu |
| Payload | Note = tekst (prefill pytanie); flag = metadane; odmowa bez cytatów | Flaga nie udaje notatki; odmowa nie zmyśla hitów |
| Testy | pytest domena + HTTP; bez Playwright | Ten sam runner co S-01/S-02 |
| Store vs indeks | Osobny `hitl.db`, nie `retrieval.db` | Nie mieszać FTS/sqlite-vec z kolejką approve |

## Zakres

**W zakresie:** panel na kartach `cited`/`empty`; request → waiting → approve/reject; persist + log; token; README w 2–4 zdaniach.

**Poza zakresem:** agent-tool loop, Langfuse/eval, Playwright, skrzynka flag, HITL na błędach `/ask`, zmiana FR-007/008/009.

## Architektura / Podejście

Domena `ai_portfolio.hitl` (SQLite + append `.md`) jest niezależna od retrieval. FastAPI dodaje POST-y HITL pod istniejącym middleware tokenu i zwraca HTML panelu do HTMX. Completer i `answer_question` bez zmian.

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --------- | ---------------------- | ------------------------- |
| 1. Domena | Store, niezmienniki, testy bez UI | Zapis przy request zamiast przy approve |
| 2. UI/trasy | Panel na obu kartach, token, README | Odmowa z panelem psuje asercje „brak cytatów”; HITL bez tokenu |

**Wymagania wstępne:** S-01 i S-02 na `main` (karta cytatu + karta odmowy).
**Szacowany wysiłek:** ~2 sesje, 2 fazy.

## Otwarte ryzyka i założenia

- Prefill notatki = pytanie; analityk może je nadpisać przed prośbą.
- Waiting ginie przy twardym odświeżeniu strony (jak historia sesji w JS) — akceptowalne w PoC, o ile store kasuje osierocony waiting przy następnym request.
- Log Markdown jest lokalny i nie trafia do gita (`.data/`).
- Panel HITL zostaje poza `#ask-form`, żeby istniejący JS historii nie traktował approve jak nowego pytania.

## Kryteria sukcesu (podsumowanie)

- Widać waiting i da się zatwierdzić albo odrzucić na cytacie i na odmowie.
- Approve = SQLite + `.md`; reject = brak artefaktu.
- `/ask` i overlay źródła bez regresji; HITL wymaga tokenu.
