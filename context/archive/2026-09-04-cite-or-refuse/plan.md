# Cite or refuse — plan implementacji

## Przegląd

Domknąć FR-009 w tej samej pętli pytania co US-01: gdy nie ma cytatu-`Hit` z pliku, analityk dostaje **kartę wyniku** z copy „nie wiem”, bez rady i bez listy cytatów — nie goły akapit obok karty cytatu. Bramka retrieval (FTS/hybrid) i FR-008 zostają; nie dodajemy progu RRF ani evala 10–20.

## Analiza stanu obecnego

`answer_question` już zwraca `kind="empty"` przy pustym FTS, pustym hybrid i przy zmyślonych identyfikatorach FR-008 (`src/ai_portfolio/cited_answer/service.py`). Web mapuje to na `refuse.html`: jeden `<p data-answer-kind="empty">nie wiem</p>`. Karta cytatu to `<article class="answer-card" data-answer-kind="cited">` z prozą i listą hitów. Pusty formularz, brak indeksu i błąd Completera mają inne znaczniki i copy — to nie jest FR-009. Historia sesji w `question.html` dopisuje każde niepuste pytanie po udanym `htmx:afterRequest`, także przy odmowie; pytest tego JS nie pokrywa. `Hit` nie ma score; RRF jest tylko względny.

### Kluczowe odkrycia:

- Stub S-01: minimalne „nie wiem” przy 0 hitach / FR-008; pełna bramka produktowa odłożona tu (`context/archive/2026-08-27-first-cited-answer/plan.md`).
- „Cytat z pliku” w łańcuchu FR-006/007/009 = `Hit` (plik + zakres), nie cudzysłów w prozie Completera.
- Testy już rozróżniają nonsens, indeks i Completer (`tests/web/test_ask.py`); HTML odmowy nie wymaga `article.answer-card`; `tests/web/test_source.py::test_invented_field_ask_is_refusal_html` nie asertuje karty.
- Brak Playwright w repo; runner to `uv run pytest`.

## Pożądany stan końcowy

Po „Szukam w procedurach…” slot `#answer` pokazuje albo kartę cytatu, albo kartę odmowy o tym samym chrome (`article.answer-card`). Odmowa: `data-answer-kind="empty"`, widoczny tekst „nie wiem”, zero `.citations` / linków `/source`, zero instrukcji. Pytanie nadal wpada na listę sesji. Inne stany (pusty formularz, korpus, Completer) **nie** udają tej karty.

Weryfikacja: pytest HTML + istniejące testy bramki; ręcznie: nonsens w przeglądarce → karta + wiersz historii.

## Czego NIE robimy

- Nowy `AnswerKind` albo zmiana semantyki `empty`.
- Próg score/RRF, pole score na `Hit`, cutoff „zły plik przy słabym FTS”.
- Rozszerzanie heurystyki FR-008 poza `ADM.` i ` -> `.
- Parser NLU / „cała proza ⊆ Hit.content”.
- Offline eval 10–20, Langfuse, FR-010/FR-011 (S-04).
- HITL (S-03), zmiana overlay (FR-007).
- Playwright / nowy runner e2e.
- Chrome karty dla `empty-question`, `index-unavailable`, `completer-failed`.
- Zmiana copy „nie wiem” albo nagłówka „Brak cytatu”.
- Zmiana logiki JS historii (zostaje: każde niepuste pytanie po udanym POST).

## Podejście do implementacji

Najpierw ujednolicić **widok** odmowy z kartą cytatu w szablonie (bez ruszania `answer_question`, o ile kontrakt kindów się nie zmienia). Potem **zaciągnąć kontrakt testami** HTML, żeby regresja nie wróciła do gołego `<p>` i żeby karta odmowy nie dostała listy cytatów. Historię sesji zostawić jak jest i potwierdzić ręcznie.

## Phase 1: Karta odmowy

### Przegląd

Odmowa FR-009 renderuje się jako karta wyniku w tym samym slocie co cytat.

### Wymagane zmiany:

#### 1. Szablon odmowy

**Plik**: `src/ai_portfolio/web/templates/refuse.html`

**Cel**: Zastąpić goły akapit kartą wyniku, żeby analityk widział ten sam chrome co przy cytacie, bez instrukcji i bez cytatów.

**Kontrakt**: Korzeń to `<article class="answer-card" data-answer-kind="empty">`. Wewnątrz jeden akapit z dokładnym copy `nie wiem`. Brak `ul.citations`, brak `href`/`hx-get` na `/source`, brak `result.prose`. `POST /ask` nadal wybiera ten szablon dla `kind != "cited"` i `!= "index_unavailable"` (`src/ai_portfolio/web/app.py`) — bez nowego kindu i bez przekazywania hitów do odmowy.

#### 2. Chrome współdzielony (tylko jeśli potrzeba)

**Plik**: `src/ai_portfolio/web/templates/question.html`

**Cel**: Jeśli karta cytatu ma reguły CSS, których goły `<p>` nie dziedziczył, a `<article class="answer-card">` cytatu tak — przenieść je tak, by obie karty wyglądały jak jedna rodzina.

**Kontrakt**: Dziś w `question.html` nie ma reguł `.answer-card`. Nie dodawać ozdobnego CSS „na zapas”. Nie owijać w `article` szablonów `empty_question.html`, `index_unavailable.html`, `completer_failed.html`.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Partial odmowy da się zrenderować jako HTML z `article.answer-card` i `data-answer-kind="empty"` (asercje w Fazie 2; tu wystarczy, że szablon jest spójny i aplikacja startuje).
- `uv run pytest tests/web/test_ask.py -q` nadal przechodzi (istniejące asercje `data-answer-kind="empty"` i „nie wiem” nie mogą paść przez zmianę tagu).

#### Weryfikacja ręczna:

- Złote pytanie nadal pokazuje kartę `cited` z cytatami.
- Nonsens (`xyzzyplughxyzzy`) pokazuje kartę odmowy, nie goły niespójny akapit obok cytatu.
- Pusty submit, brak indeksu i błąd Completera nadal nie wyglądają jak karta „nie wiem”.

**Uwaga implementacyjna**: Po tej fazie i automatycznej weryfikacji zatrzymaj się na ręczne potwierdzenie, zanim przejdziesz do Fazy 2.

---

## Phase 2: Kontrakt testów bramki

### Przegląd

Pytest strzeże karty odmowy i rozróżnienia od innych stanów. Historia sesji — checklista ręczna.

### Wymagane zmiany:

#### 1. HTML odmowy przy 0 hitach

**Plik**: `tests/web/test_ask.py`

**Cel**: Nonsens (i ewentualnie inne `empty` przez `/ask`) musi być kartą FR-009, nie stubem S-01.

**Kontrakt**: Przy `NONSENSE_QUESTION`: 200; `article` z `class="answer-card"` i `data-answer-kind="empty"`; tekst `nie wiem`; brak `data-answer-kind="cited"`; brak `.citations` / `citation-link` / `data-source`; Completer nie wołany. Zachować: indeks ≠ empty, Completer error ≠ „nie wiem”, pusty formularz = `empty-question`. W `test_empty_question_is_200_without_completer`, `test_missing_index_is_not_refusal` i `test_completer_error_is_not_refusal` dodać asercję, że `class="answer-card"` nie występuje w HTML (inne stany nie udają karty FR-009).

#### 2. HTML odmowy przy FR-008

**Plik**: `tests/web/test_source.py` (`test_invented_field_ask_is_refusal_html`)

**Cel**: Zmyślone pole nadal odmawia **kartą**, bez wycieku zmyślonego identyfikatora.

**Kontrakt**: Istniejące asercje zostają; dodać ten sam chrome karty co w teście nonsensu (`answer-card`, brak listy cytatów). Nie wymagać zmian w `grounding.py`.

#### 3. Domena bez regresji

**Pliki**: `tests/cited_answer/test_answer_question.py`, `tests/cited_answer/test_grounding.py`

**Cel**: Filozofia bramki S-01 zostaje (0 FTS → empty, FR-008 → empty, cited ma hity).

**Kontrakt**: Nie zmieniać `has_ungrounded_identifiers` ani cutoffu search. Suite `tests/cited_answer` przechodzi bez nowych przypadków NLU.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/web/test_ask.py tests/web/test_source.py tests/cited_answer -q` kończy się kodem 0.
- `uv run pytest -q` (cały suite) kończy się kodem 0.
- Istniejące testy pustego formularza, braku indeksu i błędu Completera asertują brak `class="answer-card"`.

#### Weryfikacja ręczna:

- W przeglądarce: ważny token, korpus gotowy, wysłanie nonsensu → karta „nie wiem” w `#answer`.
- To samo pytanie pojawia się jako nowy `<li>` w „Pytania w tej sesji”.
- Kolejne złote pytanie nadal cytuje; historia ma oba wpisy (odmowa i cytat).
- Pusty submit nie dopisuje wiersza (istniejący `if (!text) return`).

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie historii sesji.

---

## Strategia testowania

### Testy jednostkowe:

- Bez zmian w `grounding.py`; istniejące testy ADM / ` -> ` zostają.

### Testy integracyjne:

- `POST /ask` + `TestClient`: nonsens → karta empty; zmyślone pole → karta empty bez FAKE_FIELD; złote pytanie → cited; brak DB → index-unavailable; BoomCompleter → completer-failed.

### Kroki testowania ręcznego:

1. `GET /?token=…` → formularz, historia pusta.
2. Wklej nonsens, Wyślij → karta odmowy, wiersz w historii.
3. Przycisk złotego pytania → karta cytatu, drugi wiersz historii.
4. Submit pustego pola → „Podaj treść pytania.”, historia bez nowego pustego wiersza.

## Uwagi dotyczące wydajności

Brak: ta sama ścieżka `POST /ask`, bez dodatkowego retrieval.

## Uwagi dotyczące migracji

Brak migracji danych. Szablon jest partialem HTMX; twarde odświeżenie strony czyści historię jak dziś.

## Referencje

- Badania: `context/changes/cite-or-refuse/research.md`
- PRD FR-009: `context/foundation/prd.md`
- Roadmapa S-02: `context/foundation/roadmap.md`
- Stub S-01: `context/archive/2026-08-27-first-cited-answer/plan.md`
- `src/ai_portfolio/cited_answer/service.py:25-61`
- `src/ai_portfolio/web/templates/refuse.html`
- `src/ai_portfolio/web/templates/answer_card.html:1-24`
- `src/ai_portfolio/web/app.py:62-96`
- `src/ai_portfolio/web/templates/question.html:69-76`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Karta odmowy

#### Automated

- [x] 1.1 `uv run pytest tests/web/test_ask.py -q` przechodzi po zmianie `refuse.html` — b955bbd
- [x] 1.2 Szablon odmowy to `article.answer-card` z `data-answer-kind="empty"` i copy „nie wiem”, bez listy cytatów — b955bbd

#### Manual

- [x] 1.3 Nonsens w UI pokazuje kartę odmowy; złote pytanie nadal kartę cytatu — b955bbd
- [x] 1.4 Pusty formularz, brak indeksu i błąd Completera nie używają chrome karty FR-009 — b955bbd

### Phase 2: Kontrakt testów bramki

#### Automated

- [x] 2.1 `uv run pytest tests/web/test_ask.py tests/web/test_source.py tests/cited_answer -q` przechodzi — e0eacb2
- [x] 2.2 `uv run pytest -q` (cały suite) przechodzi — e0eacb2
- [x] 2.5 Pusty formularz, brak indeksu i błąd Completera nie zawierają `class="answer-card"` — e0eacb2

#### Manual

- [x] 2.3 Nonsens dopisuje pytanie do historii sesji; pusty submit nie — e0eacb2
- [x] 2.4 Po odmowie złote pytanie nadal cytuje i dodaje drugi wiersz historii — e0eacb2
