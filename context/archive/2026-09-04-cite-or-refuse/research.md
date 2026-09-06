---
date: 2026-09-04T18:39:00+02:00
researcher: mpopiolek
git_commit: be0751252ecea6621bb48dfe3824b004f65bda48
branch: master
repository: doc-rag-agent
topic: "Jak dziś działa odmowa vs FR-009?"
tags: [research, codebase, cited-answer, refuse, fr-009, grounding, retrieval]
status: complete
last_updated: 2026-09-04
last_updated_by: mpopiolek
last_updated_note: "Added follow-up research for zakres S-02 vs polish vs eval S-04"
---

# Research: Jak dziś działa odmowa vs FR-009?

**Date**: 2026-09-04T18:39:00+02:00
**Researcher**: mpopiolek
**Git Commit**: be0751252ecea6621bb48dfe3824b004f65bda48
**Branch**: master
**Repository**: doc-rag-agent

## Research Question

jak dziś działa odmowa vs FR-009?

## Summary

Dziś jest **minimalna odmowa z S-01**, nie pełna bramka FR-009. `AnswerResult(kind="empty")` mapuje się na HTTP 200 i `refuse.html`: goły akapit `nie wiem`. To się zdarza, gdy FTS nic nie znajdzie (nonsens bez overlapu leksykalnego), gdy hybrid po bramce FTS wraca pusty, albo gdy FR-008 wykryje zmyślone `ADM.*` / ścieżkę `->` w prozie. Brak indeksu i błąd Completera to **inne** komunikaty, celowo nie „nie wiem”.

FR-009 wymaga odmowy **zamiast rady, gdy nie ma cytatu z pliku**. W kodzie „cytat z pliku” to **lista 1–3 `Hit`**, nie zweryfikowany cytat w prozie. Karta `cited` zawsze ma hity, ale proza może instruować „co kliknąć”, o ile nie złapie wąskiego regexu FR-008. Nie ma progu score/RRF. Słabe, ale niepuste FTS nadal otwiera kartę z sąsiednimi chunkami (także z innego pliku). Roadmapa S-02 / FR-009 jest nadal `proposed`; plan S-01 odłożył „pełną bramkę produktową” tutaj.

## Detailed Findings

### Kontrakt produktowy (FR-009 vs to, co już jest)

- FR-009 (`context/foundation/prd.md`): analityk dostaje odmowę („nie wiem”) zamiast rady, gdy nie ma cytatu z pliku. US-01 świadomie **nie** jest tą historią (FR-001–FR-008). NFR: instrukcja „co kliknąć” nigdy bez widocznego cytatu procedury. Business logic: wynik to tak/nie wolno instruować plus wiążący akapit.
- Roadmapa S-02 `cite-or-refuse` jest jedynym właścicielem FR-009 i ma status `proposed` (`context/foundation/roadmap.md`). S-01 refs kończą się na FR-008.
- Lekcje (`context/foundation/lessons.md`): pytania do użytkownika po polsku; nic o odmowie.

### Drzewo decyzji dziś (`answer_question` + `POST /ask`)

1. Puste `question.strip()` — web, bez domeny: `empty_question.html` „Podaj treść pytania.” (`src/ai_portfolio/web/app.py:64-70`). To nie FR-009.
2. `search_fts(..., limit=1)` puste → `kind="empty"` (`src/ai_portfolio/cited_answer/service.py:39-40`). Completer nie jest wołany. Docstring: nawet gdy wektor miałby sąsiadów, nonsens na małym seedzie ma odmówić.
3. `IndexNotReadyError` → `kind="index_unavailable"` (`service.py:48-49`) → „korpus niedostępny”, nie „nie wiem”.
4. Hybrid `search(..., limit=3)` pusty → `kind="empty"` (`service.py:54-56`).
5. Completer rzuca `CompleterError` — łapane w web (`app.py:83-85`) → „nie udało się złożyć odpowiedzi”, nie „nie wiem”.
6. `has_ungrounded_identifiers(prose, hits)` → `kind="empty"` (`service.py:59-60`, `grounding.py:12-22`). To FR-008 z tym samym UI co 0 hitów.
7. Inaczej → `kind="cited"` z prozą i max 3 hitami (`service.py:61`).
8. Web: `cited` → `answer_card.html`; `index_unavailable` → osobny partial; **else** (w praktyce `empty`) → `refuse.html` (`app.py:88-96`).

### Warstwa HTTP/UI

- Odmowa: `src/ai_portfolio/web/templates/refuse.html` — `<p data-answer-kind="empty">nie wiem</p>`. Nie jest `<article class="answer-card">`.
- Karta cytatu: `answer_card.html` z `data-answer-kind="cited"`, prozą i listą cytatów.
- Ten sam przepływ HTMX: `hx-indicator` „Szukam w procedurach…”, swap `#answer` (`question.html`).
- Historia sesji: po `htmx:afterRequest` successful i niepustym inpucie dopisuje pytanie **także przy odmowie** (`question.html` ok. 69–76). Brak testu tej ścieżki JS.
- Luka vs PRD „jedna karta”: ten sam slot, inny chrome (goły `<p>` vs karta).

### Retrieval: kiedy „nie ma cytatu”

- `Hit` nie ma pola score/distance (`src/ai_portfolio/retrieval/models.py`).
- Hybrid RRF (`RRF_K = 60` w `search.py`) rankuje; **brak cutoffu** podobieństwa.
- Bramka FTS blokuje czysty nonsens (`xyzzy…`) zanim Completer i wektor zacytują przypadkowy chunk.
- Jeśli FTS znajdzie ≥1 token, top-3 RRF może zawierać chunki z **innego pliku** o wspólnym słownictwie. Grounding nie odrzuca złego źródła — tylko zmyślone identyfikatory w prozie.
- Indexer nie uczestniczy w odmowie; pusty search to kontrakt F-02 (`[]` vs `IndexNotReadyError`).

### FR-008 vs FR-009 (nakładka, nie to samo)

- FR-008: pole/ścieżka tylko jeśli są w złączonym `Hit.content`; inaczej ta sama `empty` co 0 hitów.
- Skan: `ADM(?:\.[A-Z0-9_]+)+` i ścieżki z ` -> `. `adm.…`, „kliknij Status”, ścieżki ze `/` omijają bramkę. Addendum S-01 fazy 3 to potwierdza.
- Cytowana karta **zawsze** ma 1–3 hity w UI. Proza **nie musi** cytować fragmentu. MockCompleter „Oto odpowiedź na podstawie cytowanych procedur.” przechodzi jako `cited`.

### Testy (co jest pokryte)

- Nonsens → `empty` / „nie wiem”, Completer nie wołany: `tests/cited_answer/test_answer_question.py`, `tests/web/test_ask.py`.
- Brak indeksu ≠ odmowa: `test_missing_index_is_unavailable`, `test_missing_index_is_not_refusal`.
- Completer error ≠ odmowa: `test_completer_error_is_not_refusal`.
- Zmyślone pole → „nie wiem”: `test_invented_field_refuses_golden_question`, `tests/web/test_source.py::test_invented_field_ask_is_refusal_html`.
- **Brak:** niski score → refuse; zła rada bez regexu; empty hybrid po udanym FTS; zmyślona ścieżka przez `answer_question`; historia sesji przy odmowie; refuse jako `answer-card`.

## Code References

- `src/ai_portfolio/cited_answer/service.py:25-61` — FTS gate, hybrid, grounding, trzy kindy
- `src/ai_portfolio/cited_answer/grounding.py:8-22` — tylko ADM i `->`
- `src/ai_portfolio/cited_answer/models.py:8` — `"cited" | "empty" | "index_unavailable"`
- `src/ai_portfolio/web/app.py:62-96` — mapowanie kindów na szablony
- `src/ai_portfolio/web/templates/refuse.html:1` — „nie wiem”
- `src/ai_portfolio/web/templates/answer_card.html:1-24` — karta cytatu
- `src/ai_portfolio/retrieval/search.py:12,115-126` — RRF bez progu
- `tests/web/test_ask.py` — `test_nonsense_refuses_without_completer` i rozróżnienie od indeksu/Completera

## Architecture Insights

- Odmowa jest **wynikiem tego samego POST `/ask`**, nie osobną trasą.
- Trzy stany błędu/odmowy są rozdzielone copy i `data-answer-kind`: `empty`, `empty-question`, `index-unavailable`, `completer-failed`. Nazwa `empty` na FR-009-ish ścieżce jest myląca względem pustego formularza.
- S-01 celowo zaimplementował stub, żeby UI nigdy nie instruował przy 0 hitach / złamanym FR-008, i **zostawił** produktową bramkę „czy wolno instruować” na S-02.
- Największa szczelina FR-009: „brak cytatu z pliku” ≠ „proza nie cytuje”; dziś = „brak FTS albo zły identyfikator”. Słabe trafienie leksykalne nadal daje radę + listę hitów.

## Historical Context (from prior changes)

- `context/archive/2026-08-27-first-cited-answer/plan.md` — poza zakresem: „Pełna bramka produktowa S-02 (rozbudowana odmowa, ewaluacja «czy wolno instruować») — tu tylko minimalne «nie wiem» przy 0 hitach albo przy złamaniu FR-008.” Faza 2: `refuse.html`; Progress 2.5/2.6/3.3 odhaczone jako minimalna odmowa, bez wiersza FR-009.
- `context/archive/2026-08-27-first-cited-answer/plan-brief.md` — „pełna bramka zostaje w S-02”; w zakresie: minimalna odmowa.
- `context/archive/2026-08-24-seed-retrieval-contract/plan.md` — search przy braku trafień zwraca `[]`; produktowe „nie wiem” nie jest F-02.
- Żaden review S-01 nie uznał `refuse.html` za domknięcie FR-009. FR-009 nie został przypadkowo oznaczony done.

## Related Research

Brak wcześniejszych `research.md` w `context/changes/` ani `context/archive/`. Ten dokument jest pierwszym artefaktem research dla `cite-or-refuse`.

## Open Questions

Rozstrzygnięte w follow-up 2026-09-04T18:44:00+02:00. Zostaje na plan (nie blokuje research): dokładna heurystyka „rada poza fragmentem” poza `ADM.` / ` -> ` (słowa kluczowe vs.require substring całej prozy).

## Follow-up Research 2026-09-04T18:44:00+02:00

**Pytanie:** czy S-02 tylko ujednolica kartę odmowy, czy dokłada nowe warunki (relevance, cytat w prozie, złe źródło)? Plus: co znaczy „cytat z pliku”; gdzie ląduje eval „czy wolno instruować”.

### Werdykt dla `/10x-plan`

S-02 **nie jest polish-only**. Stub 0 hitów + FR-008 już jest. Ta zmiana ma zrobić z odmowy **pierwszą klasę tej samej pętli pytania** (jedna karta, bramka tak/nie) i domknąć FR-009 w sensie produktu: **brak `Hit` z pliku = brak rady**. Nie dokłada progu RRF ani datasetu 10–20 (to S-04).

| W S-02 | Poza S-02 |
|---|---|
| Odmowa jako **jedna karta** (`answer-card` / ten sam slot co cytat), copy „nie wiem”, zero instrukcji i zero listy cytatów | Próg score/RRF (brak metryki i kalibracji; `Hit` nie ma score) |
| Zachować rozróżnienie: pusty formularz, korpus, Completer ≠ „nie wiem” | Overlay / podświetlenie (FR-007, zrobione) |
| Kontrakt: 0 FTS / 0 hybrid → `empty` (już jest; testy zostają) | Offline eval 10–20 + Langfuse (FR-010, FR-011 → S-04) |
| FR-008 zostaje; S-02 **nie** zastępuje go parserem HIS | HITL (S-03) |
| Cienkie domknięcie NFR: karta `cited` nie pokazuje rady, jeśli nie ma widocznego cytatu-`Hit` (już true) **oraz** proza nie instruuje poza tekstem hitów **w klasie już zdefiniowanej** (pola/ścieżki) — bez nowego silnika NLU | Semantyczny near-miss „zły plik przy słabym FTS” jako osobny cutoff |

### 1. Nie tylko karta — ale też nie nowy retrieval

Źródła:

- Roadmapa S-02: „odmowa «nie wiem» zamiast rady, gdy nie ma cytatu z pliku”; ryzyko: *osobna ścieżka od US-01, żeby bramka tak/nie nie zginęła w szczęśliwej ścieżce cytatu* (`context/foundation/roadmap.md`).
- Plan S-01: *„Pełna bramka produktowa S-02 (rozbudowana odmowa, ewaluacja «czy wolno instruować») — tu tylko minimalne «nie wiem» przy 0 hitach albo przy złamaniu FR-008”* (`context/archive/2026-08-27-first-cited-answer/plan.md:29`, addendum fazy 3 linia 218).
- Brief S-01: *UI nie może instruować bez cytatu; pełna bramka zostaje w S-02* (`plan-brief.md` tabela decyzji).

„Rozbudowana” w S-01 = **produktowa ścieżka odmowy**, nie nowy ranker. Dziś użytkownik widzi goły `<p>` (`refuse.html:1`) vs `<article class="answer-card">` (`answer_card.html:1-24`). PRD FR-005 + business logic: wynik to **jedna karta** po „Szukam…”, albo instrukcja z cytowanym akapitem, albo odmowa bez rady (`prd.md` Business Logic / FR-005 / FR-009).

Próg relevance **nie** należy do S-02: `search.py` ma tylko RRF względny; brak cutoffu i brak pola score na `Hit`. Kalibracja „słabe ≠ cytuj” wymaga datasetu — to FR-010 / S-04.

### 2. „Cytat z pliku” = `Hit` (plik + zakres), nie cudzysłów w LLM

Spójny łańcuch FR-006 → FR-007 → FR-009:

- FR-006: analityk widzi 1–3 cytaty **(plik + lokalizacja fragmentu)**.
- FR-007: klik cytatu otwiera panel: ten sam tekst, podświetlony akapit, nagłówek pliku.
- FR-009: odmowa, **gdy nie ma cytatu z pliku**.

W S-01 cytaty UI **muszą być `Hit`**, nie wolnym tekstem modelu (`plan.md` kluczowe odkrycia). Overlay to dowód FR-007, nie definicja FR-009.

Więc FR-009 operacyjnie: **brak co najmniej jednego `Hit` (source + zakres) do pokazania na karcie → odmowa, nie rada.** To już jest `kind="empty"` przy 0 hitach. Substring prozy w `Hit.content` to **FR-008** (pole/ścieżka), nie osobna definicja cytatu.

Business logic dopowiada jakość: wiążący jest **cytowany akapit, nie podobny tematycznie**. To cel produktu, ale **egzekucja „podobny ≠ wiążący” bez score i bez evala jest poza cienkim S-02** (zostaje na S-04 albo późniejszy retrieval).

Uwaga na shape-notes: gray area `FR-009 vs NFR` mówi „potoczne pytanie → pole/ścieżka ze źródła” — to treść **FR-008**, nie FR-009 (`context/foundation/shape-notes.md` checkpoint). Nie przenosić tej pomyłki do planu S-02.

### 3. Rada bez `ADM.` / `->` na karcie z hitami

NFR: *Instrukcja «co kliknąć» nigdy nie pojawia się bez widocznego cytatu procedury.*

Dziś NFR jest spełnione **wąsko**: karta `cited` zawsze ma listę `Hit`. Nie jest spełnione **szeroko**: Completer może napisać „kliknij Status…” bez identyfikatora regexowego; prompt (`completer.py:16-18`) to honor-system.

Dla S-02:

- **Akceptowalne w tej zmianie:** ogólna proza oparta na hitach (jak mock „Oto odpowiedź na podstawie cytowanych procedur.”), bo cytat pliku jest widoczny na karcie.
- **Do zamknięcia tu, cienko:** ta sama bramka FR-008 (zmyślone pole/ścieżka → „nie wiem”); ewentualnie w planie jedna faza na **rozszerzenie heurystyki tylko jeśli da się ją testować na seedzie** (np. dalsze wzorce HIS z korpusu). Nie budować ogólnego „każde zdanie ⊆ Hit.content” — to odrzuci legalną parafrazę i nie było w PRD.
- **Nie tu:** „zły plik, ale FTS się zazębił” jako automatyczna odmowa.

### 4. Eval „czy wolno instruować”: pytest w S-02, dataset w S-04

Plan S-01 wrzucił ewaluację do jednego zdania z S-02. Roadmapa rozdziela:

- S-02 → tylko FR-009.
- S-04 `offline-eval-trace` → FR-010 (10–20 pytań: cytat obowiązkowy, brak zmyślenia, użycie search) + FR-011 ślad.

FR-010 jest must-have **poza** pierwszą sesją klikalną (`shape-notes.md` Potwierdzenie harmonogramu). S-02 nie powinien stawiać Langfuse ani harnessu 10–20.

S-02 **powinien** dodać/utrzymać **kontraktowe testy bramki** (nonsens, FR-008, karta odmowy vs cited, indeks/Completer ≠ refuse) — to nie jest FR-010. S-04 może potem wziąć złote pytania odmowy do datasetu.

### Rekomendacja zakresu planu (do skopiowania)

1. **UI:** `refuse.html` jako karta wyniku (ten sam wzorzec co `answer_card`, `data-answer-kind` nadal rozróżnia empty vs cited); zero cytatów, zero ścieżki klikania.
2. **Domena:** bez nowego kindu; `empty` = FR-009. Nie mieszać z `index_unavailable` / `CompleterError`.
3. **Bramka:** FTS-empty + hybrid-empty + FR-008 bez zmiany filozofii; nie dodawać cutoffu RRF.
4. **Testy:** HTML karty odmowy; historia sesji przy refuse (dziś dziura); istniejące testy nonsensu zostają.
5. **Świadomie później:** eval 10–20, tracing, próg podobieństwa, NLU poza identyfikatorami seedu.

