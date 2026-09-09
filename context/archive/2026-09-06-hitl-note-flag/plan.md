# HITL note/flag — plan implementacji

## Przegląd

Domknąć FR-012 na istniejącej sesji pytania: po karcie cytatu albo odmowy analityk prosi o **jedno** narzędzie skutku ubocznego (rodzaj `note` albo `flag`), widzi stan waiting i **zatwierdza albo odrzuca**. Zatwierdzenie zostawia wiersz w SQLite i dopisuje wpis do pliku Markdown. Bez pętli LLM-tool — Completer nadal nie woła narzędzi.

## Analiza stanu obecnego

Sesja to `POST /ask` → partial HTML w `#answer`. Completer ma kontrakt „nie woła tooli”. Karta cytatu (`answer_card.html`) kończy się listą hitów; karta odmowy (`refuse.html`) to `article.answer-card` + „nie wiem”, bez cytatów. Middleware tokenu obejmuje każdą trasę. Indeks żyje w `.data/retrieval.db` (FTS + sqlite-vec); mieszanie tabel HITL z wirtualnymi tabelami vec/FTS jest zbędnym ryzykiem. US-01 nie wymaga HITL; S-03 jest osobnym fragmentem po S-01. Playwright nie istnieje w repo; runner to `uv run pytest`.

### Kluczowe odkrycia:

- Brak jakiegokolwiek waiting/approve w `src/ai_portfolio/` — pierwsza powierzchnia skutku ubocznego.
- Completer: `Must not call tools` (`src/ai_portfolio/cited_answer/completer.py`).
- Token query na każdej ścieżce (`src/ai_portfolio/web/app.py` middleware + `gate.py`).
- Testy webowe: `TestClient` + `create_app(completer=, db_path=, embedder=)` (`tests/web/test_ask.py`).
- Shape notes: jedno narzędzie, waiting + approve (wycinek S05E04) — tu oddane przyciskami na karcie, nie agentem.

## Pożądany stan końcowy

Po karcie `cited` albo `empty` widać panel HITL. Analityk wybiera notatkę albo flagę; notatka ma edytowalny tekst (prefill = treść pytania plus cytowane źródła); flaga nie wymaga treści. Po „poproś” panel przechodzi w waiting z Zatwierdź / Odrzuć — **jeszcze bez** wiersza zatwierdzonego i bez wpisu w `.md`. Zatwierdzenie: trwały wiersz + dopisanie do logu Markdown + komunikat na karcie. Odrzucenie: nic trwałego, waiting znika, znów widać przyciski prośby. Przy odmowie payload nie zawiera cytatów. Jedna oczekująca akcja naraz (nowa prośba zastępuje poprzedni waiting). Pusty formularz, brak indeksu i błąd Completera **bez** panelu HITL.

## Czego NIE robimy

- Pętli agenta LLM, schematów tooli OpenAI, auto-propozycji modelu.
- Langfuse, offline eval 10–20, FR-010/FR-011 (S-04).
- Playwright / nowego runnera e2e.
- Skrzynki / listy historycznych flag w UI (poza komunikatem na bieżącej karcie).
- HITL na `empty-question`, `index-unavailable`, `completer-failed`.
- Drugiego narzędzia, maila, MCP, uploadu, ról.
- Zmiany bramki cytatu/odmowy (`answer_question`, FR-008/009) i overlay źródła (FR-007).
- Tabel HITL wewnątrz `retrieval.db` (FTS/vec).
- Zapisu odrzuceń do SQLite ani do Markdown.

## Podejście do implementacji

Najpierw czysta domena: osobny plik SQLite + append-only Markdown, niezmienniki waiting/approve/reject, testy bez FastAPI. Potem cienkie trasy HTMX i panel w obu kartach wyniku, z tym samym tokenem co `/ask`. `create_app` dostaje ścieżki store/logu (tmp w testach), analogicznie do `db_path`.

## Krytyczne szczegóły implementacji

**Kolejność skutku ubocznego.** `request` może utworzyć wyłącznie wiersz `waiting` (albo trzymać waiting tylko do zastąpienia). `approve` jest jedynym miejscem, które wstawia/promuje wiersz zatwierdzony **i** dopisuje Markdown. `reject` usuwa waiting i nie dopisuje pliku. Odwrócenie tej kolejności psuje demo CV („potwierdzanie akcji”).

**Jedna waiting.** Nie ma kolejki. Nowe `request` kasuje poprzedni wiersz `waiting`, jeśli istnieje.

**Historia sesji.** Listener w `question.html` dopisuje pytanie po `htmx:afterRequest` na `#ask-form`. Panel HITL musi żyć w `#answer` (poza tym formularzem). `web/` woła pakiet `hitl`, nie `retrieval` — ten sam rozdział co `web/` → `cited_answer`.

## Faza 1: Domena HITL (store + niezmienniki)

### Przegląd

Zatwierdzona notatka/flaga da się zapisać i odczytać bez UI: SQLite + Markdown, waiting nie jest artefaktem CV.

### Wymagane zmiany:

#### 1. Moduł domeny

**Plik**: `src/ai_portfolio/hitl/` (nowy pakiet: modele, store, append logu)

**Cel**: Wyizolować FR-012 od retrieval i Completera, żeby testy domeny nie stawiały indeksu ani HTTP.

**Kontrakt**: Rodzaj `note` | `flag`. Status trwały tylko `approved` (waiting jest efemeryczny w tej samej tabeli albo równoważnie: wiersz `waiting` usuwany przy reject / przy replace). Notatka: `body` niepuste po strip; flaga: `body` puste/None. Cytaty: krotka par plik+zakres albo pusta (odmowa). Store **nie** ładuje `sqlite_vec`. Ścieżki domyślne: `.data/hitl.db` i `.data/hitl-log.md` (katalog `.data/` już jest poza gitem dla indeksu).

#### 2. Operacje

**Plik**: ten sam pakiet (np. `store.py` + `log.py`)

**Cel**: Jedno miejsce na niezmienniki, żeby trasy webowe nie duplikowały reguł zapisu.

**Kontrakt**:
- `request(kind, question, body, citations) -> pending_id` — walidacja notatki bez treści = błąd domeny, bez wiersza waiting.
- `approve(pending_id)` — brak waiting o tym id = błąd; sukces = wiersz approved + **jedno** dopisanie do Markdown (pytanie, kind, body jeśli note, lista cytatów albo jej brak).
- `reject(pending_id)` — usuwa waiting; drugi reject / approve tego id = błąd; plik `.md` bez zmian.
- Nowe `request` przy istniejącym waiting: poprzedni waiting znika.

Fragment kodu nie jest potrzebny — to zwykły CRUD SQLite + append pliku.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/hitl -q` przechodzi (nowy katalog).
- Approve przy notatce: wiersz w SQLite + treść pytania i body w pliku `.md`.
- Approve przy fladze: wiersz bez wymagania body; `.md` zawiera kind `flag` i pytanie, bez udawania treści notatki.
- Reject: zero wierszy `approved`, plik `.md` nie powstaje albo nie rośnie.
- Pusty body notatki nie tworzy waiting.
- Drugie `request` zostawia co najwyżej jeden waiting.

#### Weryfikacja ręczna:

- Nie wymagana do merdża fazy (brak UI). Opcjonalnie: wywołanie store z REPL na `tmp` — tylko jeśli implementator chce pewności przed Fazą 2.

**Uwaga implementacyjna**: Po automatycznej weryfikacji przejdź do Fazy 2; ręczna tu jest pusta w praktyce.

---

## Faza 2: Panel i trasy na kartach wyniku

### Przegląd

Analityk klika HITL na karcie cytatu i na karcie odmowy, z waiting + approve/reject, bez zmiany pętli `/ask`.

### Wymagane zmiany:

#### 1. Szablony kart

**Plik**: `src/ai_portfolio/web/templates/answer_card.html`, `src/ai_portfolio/web/templates/refuse.html`

**Cel**: Dać miejsce na prośbę i na waiting na tej samej karcie, żeby cytaty / „nie wiem” nie znikały.

**Kontrakt**: Wewnątrz `article.answer-card` region `#hitl-panel` (albo `hx-target` na ten region). Dwa działania: notatka i flaga. Notatka: pole tekstowe, wartość początkowa = pytanie z `/ask` plus lista cytowanych źródeł (plik + zakres). Flaga: bez wymagania textarea. Odmowa: brak ukrytych cytatów; HTML odmowy (karta + panel) **nie** zawiera podciągów `citations`, `citation-link` ani `data-source` (tak asertują `test_ask.py` i `test_source.py` — nie tylko brak `ul.citations`). Cytat: ukryte pola source/start/end dla hitów karty (wystarczy to, co już jest na `li.citation`). `hx-post` HITL niesie `?token={{ token }}` jak `/ask`. Stany panelu rozróżnialne w HTML: np. `data-hitl-state="idle" | "waiting" | "approved" | "rejected"`. Copy odrzucenia widoczne, bez zapisu.

#### 2. Trasy FastAPI

**Plik**: `src/ai_portfolio/web/app.py`

**Cel**: Podłączyć domenę bez obchodzenia bramki tokenu i bez wołania Completera.

**Kontrakt**: Nowe POST-y (nazwy dowolne, byle spójne), np. `/hitl/request`, `/hitl/approve`, `/hitl/reject`, wszystkie pod istniejącym middleware tokenu (401 bez `?token=`). `create_app(..., hitl_db_path=..., hitl_log_path=...)` — w testach `tmp_path`. Request/approve/reject zwracają HTML **panelu**, nie całej karty, o ile `hx-target` to panel. Błąd walidacji notatki: 200 z panelem idle + komunikatem, nie 500. Pytanie i cytaty biorą się z pól formularza karty, nie z ponownego retrieval. W **istniejącym** `ask()`: `answer_card.html` i `refuse.html` dostają w kontekście `question` (tekst z formularza) **oraz** `token` (cytat ma dziś tylko `result`+`token`; odmowa ma `{}` — bez tego prefill i `hx-post` HITL na odmowie padają). Nie zmieniać wyboru szablonu ani `answer_question`.

#### 3. Testy web + README

**Plik**: `tests/web/test_hitl.py` (nowy), `tests/web/test_ask.py` (regresja), `tests/web/test_source.py` (regresja odmowy), `README.md`

**Cel**: Zaciągnąć FR-012 testami HTTP jak `/ask`; krótko opisać klikalne demo.

**Kontrakt**: Złote `/ask` + request note + approve: 200, `data-hitl-state="approved"`, plik logu w tmp. Odmowa + flag + reject: stan po reject nie jest `approved`, log bez nowego wpisu. `/hitl/*` bez tokenu = 401. Istniejące asercje `test_ask.py` i `test_source.py` na odmowie nadal przechodzą — w HTML **nie** ma podciągów `citations`, `citation-link`, `data-source`. W `test_empty_question_is_200_without_completer`, `test_missing_index_is_not_refusal` i `test_completer_error_is_not_refusal`: brak `data-hitl-state` i `#hitl-panel` (HITL tylko na cited/empty). README: 2–4 zdania jak po karcie zatwierdzić notatkę/flagę i gdzie leży `.data/hitl-log.md`; bez zmiany istniejącej instrukcji tokenu.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/web/test_hitl.py tests/web/test_ask.py tests/web/test_source.py tests/hitl -q` przechodzi.
- `uv run pytest -q` (cały suite) przechodzi.
- Trasy HITL bez tokenu: 401 i `Unauthorized`.
- Odmowa nadal ma `data-answer-kind="empty"` i „nie wiem”; nadal bez podciągów `citations`, `citation-link`, `data-source`.
- Pusty formularz, brak indeksu i błąd Completera: brak `data-hitl-state` / `#hitl-panel`.

#### Weryfikacja ręczna:

- Złote pytanie → notatka (można poprawić prefill) → waiting → zatwierdź → komunikat na karcie; otworzyć `.data/hitl-log.md`.
- Nonsens → flaga → waiting → odrzuć → brak wpisu w logu; można znów poprosić.
- Overlay cytatu nadal się otwiera po pokazaniu panelu HITL.
- Historia sesji nadal dopisuje pytanie po `/ask`, nie po kliknięciach HITL.

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie w przeglądarce.

---

## Strategia testowania

### Testy jednostkowe:

- Walidacja `note` vs `flag`.
- Approve dopisuje SQLite + Markdown; reject nie.
- Replace waiting; approve nieistniejącego id.
- Cytaty puste vs niepuste nie psują serializacji.

### Testy integracyjne:

- HTTP: token, cited+note+approve, empty+flag+reject, walidacja pustej notatki.
- Regresja `test_ask.py` / `test_source.py`.

### Kroki testowania ręcznego:

1. Token, indeks seed, złote pytanie, notatka, approve, plik logu.
2. Nonsens, flaga, reject, brak wpisu; druga prośba działa.
3. Klik cytatu (overlay) z widocznym panelem HITL.
4. HITL bez `?token=` w URL (oczekiwany 401).

## Uwagi dotyczące wydajności

Brak: lokalny SQLite + append pliku, jeden użytkownik PoC.

## Uwagi dotyczące migracji

Nowy plik `.data/hitl.db` (tworzony przy pierwszym request). Brak migracji `retrieval.db`. Starych notatek nie ma.

## Referencje

- PRD FR-012: `context/foundation/prd.md`
- Roadmapa S-03: `context/foundation/roadmap.md`
- Shape (tool + waiting/approve): `context/foundation/shape-notes.md`
- `src/ai_portfolio/web/app.py`
- `src/ai_portfolio/web/templates/answer_card.html`
- `src/ai_portfolio/web/templates/refuse.html`
- `src/ai_portfolio/cited_answer/completer.py`
- `tests/web/test_ask.py`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Domena HITL (store + niezmienniki)

#### Automated

- [x] 1.1 `uv run pytest tests/hitl -q` przechodzi — 818dcc7
- [x] 1.2 Approve notatki zapisuje SQLite i dopisuje pytanie oraz body do `.md` — 818dcc7
- [x] 1.3 Approve flagi nie wymaga body; reject nie tworzy `approved` ani wpisu w `.md` — 818dcc7
- [x] 1.4 Pusty body notatki nie tworzy waiting; drugie request zostawia co najwyżej jeden waiting — 818dcc7

#### Manual

- [x] 1.5 Faza domeny nie wymaga UI — pomiń albo potwierdź store na `tmp` — 818dcc7

### Phase 2: Panel i trasy na kartach wyniku

#### Automated

- [x] 2.1 `uv run pytest tests/web/test_hitl.py tests/web/test_ask.py tests/web/test_source.py tests/hitl -q` przechodzi — 1223db9
- [x] 2.2 `uv run pytest -q` przechodzi — 1223db9
- [x] 2.3 `/hitl/*` bez tokenu zwraca 401 — 1223db9
- [x] 2.4 Odmowa z panelem HITL nadal bez `citations` / `citation-link` / `data-source` i z copy „nie wiem” — 1223db9
- [x] 2.8 Pusty formularz, brak indeksu i błąd Completera bez `data-hitl-state` / `#hitl-panel` — 1223db9

#### Manual

- [x] 2.5 Złote pytanie: notatka → waiting → zatwierdź → wpis w `.data/hitl-log.md` — 1223db9
- [x] 2.6 Nonsens: flaga → odrzuć → brak wpisu; można poprosić ponownie — 1223db9
- [x] 2.7 Overlay cytatu działa przy widocznym panelu HITL; historia sesji nie puchnie od klików HITL — 1223db9

## Addenda

### 2026-09-09 — Prefill notatki zawiera źródła

Przegląd implementacji (F1): prefill notatki na karcie cytatu to pytanie z `/ask` **oraz** lista hitów (plik + zakres), nie samo pytanie. Zostawione jako kontrakt — log `.data/hitl-log.md` ma kontekst bez ręcznego przepisywania.
