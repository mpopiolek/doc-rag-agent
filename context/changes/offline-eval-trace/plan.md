# Offline eval i ślad żądania — plan implementacji

## Przegląd

Domknąć FR-010 i FR-011 na istniejącej ścieżce `POST /ask` → `answer_question`: autorka uruchamia offline eval na własnym datasetcie (≥10, cel 10–20 pytań) z trzema scorami deterministycznymi (cytat, brak zmyślenia via grounding, użycie search) oraz widzi ślad żądania w Langfuse (jeden request = jeden trace, search/complete = spany). Bez przebudowy na pętlę narzędzi LLM i bez ekranu śladu w UI sesji.

## Analiza stanu obecnego

Produkt to orchestracja retrieve-then-complete, nie agent tool-loop. `answer_question` robi bramkę FTS, hybrid `search` (limit 3), Completer bez tools, potem `has_ungrounded_identifiers`. `/ask` jest sync `def`. Brak Langfuse, OTel, datasetu 10–20 i CLI eksperymentu. Wcześniejsze plany (S-01–S-03) świadomie odłożyły eval/ślad do S-04. Referencja kursu: `03_01_observability` (trace/span/flush, no-op bez kluczy) i `03_01_evals/experiments/` (JSON → confirm → concurrency ~2 → scorers) — poza repo, pod AIDevs.

### Kluczowe odkrycia:

- Instrumentacja powinna żyć w `cited_answer/service.py` (jedno miejsce dla HTTP i CLI), root span + flush w `web/app.py` `/ask`.
- Hybrid `search` wewnętrznie woła `search_fts` — spany nazwać tak, by `search_used` nie mylił bramki z hybridem (`search_fts.gate` vs `search`).
- Testy webowe: `create_app(completer=, db_path=, embedder=)`; `web/` nie importuje `retrieval`.
- CLI wzorzec: `src/ai_portfolio/index.py` (argparse, `--mock-embedder`).
- Grounding do reuse: `has_ungrounded_identifiers` (`cited_answer/grounding.py`).

## Pożądany stan końcowy

Autorka z kluczami Langfuse po jednym pytaniu w UI widzi w Langfuse drzewo: trace `ask` → spany `search` / `complete` (oraz opcjonalnie `search_fts.gate`). Bez kluczy aplikacja działa jak dziś (ślad no-op). Offline: `uv run ai-portfolio-eval --mode mock --yes` na lokalnym JSON (≥10 przypadków, w tym golden cite i nonsense refuse) wypisuje pass rate trzech scorerów i kończy się kodem 0 przy sukcesie. Tryb `--mode live` wymaga potwierdzenia kosztów. README i `.env.example` opisują eval + `LANGFUSE_*`. Sync datasetu do Langfuse jest opcjonalny (`--sync-langfuse`), nie blokuje MVP.

## Czego NIE robimy

- Pętli agenta LLM (search/read jako tool-calle modelu) ani zmiany kontraktu Completera „Must not call tools”.
- Ekranu śladu w UI sesji analityka (PRD: pierwsza sesja bez ekranu śladu).
- LLM-as-judge jako must (opcjonalny stub później poza tym planem albo poza must faz).
- OpenTelemetry / vendor-neutral pipeline zamiast Langfuse.
- Playwright / nowego runnera e2e.
- Zmiany bramki cytatu/odmowy, HITL, overlay źródła, token gate, seed retrieval ranking.
- Twardego wymagania paczki `langfuse` w domyślnym `dependencies` bez soft-import (pytest bez kluczy musi przejść).
- Uploadu, demo poza localhost, MCP, multi-agenta.

## Podejście do implementacji

Cienki sync wrapper Langfuse (soft-import, no-op) + CallLog w ContextVar do scoringu bez UI. Root trace na `/ask`, child spany w `answer_question`. Osobny pakiet `eval/` + CLI argparse jak `index.py`. Dataset lokalny JSON w `evals/`. Mock-first (CI), live z confirm. Opcjonalny sync Langfuse dataset na końcu.

## Krytyczne szczegóły implementacji

**Sync vs async.** `/ask` i `answer_question` są sync — helpery `with_trace` / `with_span` muszą być sync contextmanagerami. Nie kopiować ślepo async API z AIDevs.

**Flush.** Po `/ask` i po zakończeniu runnera eval wywołać `flush()` w `finally`, inaczej UI Langfuse zostaje puste.

**Granice pakietów.** `web/` może importować `tracing` i `cited_answer`, nadal **nie** `retrieval`. Instrumentacja search/complete w `service.py`, nie w trasie HTTP.

**Concurrency eval.** `ThreadPoolExecutor(max_workers=2)`; każde zadanie otwiera własną połączenie przez `db_path` (bez współdzielonego `sqlite3.Connection`). CallLog: tworzyć/czyścić **wewnątrz workera** i zwracać razem z wynikiem case’a — rodzic czyta tylko zwrócony log (nie polegać na ContextVar po `future.result()`; CPython `submit` nie kopiuje kontekstu).

## Faza 1: Szkielet śladu (root span)

### Przegląd

Langfuse da się zainicjować no-op; jedno pytanie przez `/ask` tworzy (przy kluczach) root trace `ask` albo (bez kluczy) nic nie psuje.

### Wymagane zmiany:

#### 1. Pakiet tracing

**Plik**: `src/ai_portfolio/tracing/` (nowy: `init.py`, sync helpers, eksport w `__init__.py`)

**Cel**: Jedna powierzchnia obserwowalności z no-op, żeby reszta kodu nie rozgałęziała się na `if keys`.

**Kontrakt**: Soft-import `langfuse`. Brak `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` (lub brak paczki) → `is_tracing_active() is False`; `with_trace` / `with_span` wykonują tylko `fn` / body. `flush()` / `shutdown_tracing()` no-op gdy nieaktywne. Preferuj optional dependency group (`observability = ["langfuse"]`) zamiast twardego wpisu w głównych `dependencies`, jeśli to nie psuje soft-import.

#### 2. Root span na `/ask`

**Plik**: `src/ai_portfolio/web/app.py`

**Cel**: Spełnić FR-011 na poziomie requestu bez child spanów jeszcze.

**Kontrakt**: Puste pytanie (early return przed `answer_question`) — **bez** `with_trace`. Gałąź z niepustym pytaniem: `with_trace(name="ask", input=…)` wokół wywołania `answer_question` + `flush()` w `finally` (obejmuje też `CompleterError`). HITL i `/source` bez instrumentacji w tej fazie.

#### 3. Konfiguracja env

**Plik**: `.env.example` (+ krótka wzmianka w README jeśli już jest sekcja env)

**Cel**: Autorka wie, jakie zmienne ustawić pod screenshot Langfuse.

**Kontrakt**: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, opcjonalnie `LANGFUSE_BASE_URL`. Bez ładowania `.env` przez aplikację (jak dziś).

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Istnieje pakiet `src/ai_portfolio/tracing/` z no-op bez kluczy
- `uv run pytest` przechodzi bez zmiennych Langfuse
- Test: nieaktywny tracing nie zmienia odpowiedzi TestClient `/ask`

#### Weryfikacja ręczna:

- Z kluczami Langfuse: jedno pytanie → w UI widać trace nazwany `ask`
- Bez kluczy: lokalne `/ask` działa jak przed zmianą

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie śladu z kluczami (jeśli dostępne), zanim przejdziesz do Fazy 2.

**Addendum (impl-review F2):** W tej fazie naprawiono też double-submit formularza `question.html` (`hx-disabled-elt`, `hx-sync`, JS blokujący natywny POST / duplikaty historii), żeby jedno kliknięcie nie mnożyło sesji ani root trace `ask`. Poza oryginalną listą plików; zachowane jako część Fazy 1.

**Addendum (impl-review full F1):** W zakresie change’a jest też tracked `.agents/skills/langfuse/` + wpis w `skills-lock.json` (dev/agent affordance przy instrumentacji Langfuse). Poza Changes Required Fazy 1–4; nie wpływa na runtime MVP.

---

## Faza 2: Spany bibliotekowe + CallLog

### Przegląd

W jednym trace widać dzieci `search` i `complete`; scorery mogą czytać lokalny CallLog bez Langfuse.

### Wymagane zmiany:

#### 1. Instrumentacja w `answer_question`

**Plik**: `src/ai_portfolio/cited_answer/service.py`

**Cel**: FR-011 „spany narzędzi” na rzeczywistej ścieżce retrieve-then-complete.

**Kontrakt**: Obwiąż bramkę FTS spaniem `search_fts.gate`, hybrid `search` spaniem `search`, `completer.complete` spaniem `complete` (albo cienkim `TracingCompleter`). **Placement:** spany `search_fts.gate` / `search` wewnątrz bloku `try` (gdy conn żyje); span `complete` **po** `try/finally` — w `service.py` conn jest zamykany w `finally` przed `completer.complete`, a hits są już w pamięci. Metadata wyjścia: liczby hitów / kind — bez dumpowania całego seedu. Unikaj podwójnego mylącego `search_fts` bez rozróżnienia nazw.

#### 2. CallLog

**Plik**: `src/ai_portfolio/tracing/` (ContextVar)

**Cel**: Eval mock/CI i lokalny run bez kluczy nadal mierzą `search_used`.

**Kontrakt**: Każdy aktywny span dopisuje nazwę do CallLog żądania/przypadku. API do odczytu/czyszczenia per case. Przy eval z `ThreadPoolExecutor`: init/clear CallLog **w workerze**, wynik case’a niesie `(AnswerResult, call_log)` (lub równoważne) — bez odczytu ContextVar z wątku rodzica po `future.result()`. Gdy tracing nieaktywny względem Langfuse, CallLog nadal działa.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Test jednostkowy: po `answer_question` CallLog zawiera `search` (dla ścieżki z FTS hit) albo brak `search` gdy early empty po gate — zgodnie z oczekiwanym przebiegiem
- `uv run pytest` zielone; `web/` nadal nie importuje `retrieval`
- Test: zachowanie `MockCompleter` / cited vs refuse bez regresji

#### Weryfikacja ręczna:

- Z Langfuse: tree `ask` → `search_fts.gate` / `search` / `complete` (complete tylko gdy Completer faktycznie wołany)

---

## Faza 3: Offline eval MVP (mock)

### Przegląd

Autorka (i CI) odpalają dataset ≥10 z trzema scorami bez sieci i bez Langfuse.

### Wymagane zmiany:

#### 1. Dataset JSON

**Plik**: `evals/cited-answer.cases.json` (lub równoważna ścieżka w repo)

**Cel**: Artefakt FR-010 wersjonowany w git (10–20 pozycji).

**Kontrakt**: Pola w stylu `{id, question, expect: {kind, must_cite_source?, require_search, require_grounded}}`. **Minimalny miks (pod exit 0 @ 100% must na seedzie 3 plików):** ≥4 cite (`kind=cited`, `require_search=true`) — parafrazy wokół seedów (skierowanie / HL7 / zgoda), pytania muszą przechodzić `_to_fts_query` (tokeny FTS); ≥3 nonsense/refuse (`kind=empty`, `require_search=false`) — early gate bez hybrid `search`; opcjonalnie 1 grounding-fail tylko jeśli mock prose to wymusza i `expect.kind=empty`. Reszta do 10–20: warianty wokół tych ścieżek. Walidacja runnera: długość w zakresie 10–20.

#### 2. Scorery + runner + CLI

**Pliki**: `src/ai_portfolio/eval/` (`cases.py`, `scorers.py`, `runner.py`), `src/ai_portfolio/eval_cli.py`, wpis w `pyproject.toml` `[project.scripts]`

**Cel**: Uruchomienie jak `03_01_evals`, dopasowane do sync `answer_question`.

**Kontrakt**:
- Scorery must (0/1): `cited_and_hits`, `grounding` (via `has_ungrounded_identifiers` / post-service kind), `search_used` (CallLog).
  Semantyka CallLog: nazwa spanu jest zapisywana przy **wejściu** (`with_span`), nie przy udanym wyjściu — `search_used` = „hybrid search był aktywowany”, nie „search zakończył się sukcesem”.
- CLI: `--dataset`, `--mode mock|live` (default mock), `--concurrency` (default 2), `--yes`, `--db`, `--seed-dir` / spójne z index.
- Mock: `MockCompleter` (+ ewentualnie prose per case), `MockEmbedder`, zaindeksowany tmp/fixture db.
- Wyjście: per-item + aggregate; exit ≠ 0 gdy must scorers poniżej progu (ustal próg 100% must na MVP, chyba że dataset ma oznaczone skip — unikaj skip w MVP).
- Script name: `ai-portfolio-eval`.

#### 3. Testy eval

**Plik**: `tests/eval/`

**Cel**: CI chroni harness bez live API.

**Kontrakt**: Ładowanie datasetu, scorer unit tests, smoke runner `--mode mock --yes` na fixture.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Plik datasetu ma 10–20 cases i przechodzi walidację schematu
- `uv run ai-portfolio-eval --mode mock --yes` kończy się 0 na seedzie projektu
- `uv run pytest` (w tym `tests/eval/`) zielone

#### Weryfikacja ręczna:

- Raport terminala czytelny: widać pass/fail per kryterium cite / grounding / search-used

---

## Faza 4: Live + dokumentacja (+ opcjonalny sync)

### Przegląd

Pełny przebieg live jest powtarzalny; README broni zdania CV; sync Langfuse dataset nie blokuje.

### Wymagane zmiany:

#### 1. Tryb live + confirm

**Plik**: `src/ai_portfolio/eval/runner.py`, `eval_cli.py`

**Cel**: Prawdziwy Completer/Embedder pod dowód jakości, z ochroną przed przypadkowym spalaniem tokenów.

**Kontrakt**: `--mode live` wymaga interaktywnego potwierdzenia kosztów, chyba że `--yes`. Używa `OpenAICompleter` / `OpenAIEmbedder` i istniejącego indeksu. Tracing aktywny gdy klucze Langfuse ustawione.

#### 2. Dokumentacja

**Pliki**: `README.md`, `.env.example`

**Cel**: PoC da się odtworzyć: jak zaindeksować, jak eval mock/live, gdzie ślad, że to PoC nie HIS produkcyjny.

**Kontrakt**: Sekcja eval + tracing; bez obietnicy kompletności szpitalnej. Wspomnieć screenshot Langfuse jako dowód FR-011.

#### 3. Opcjonalny sync datasetu (nice-to-have)

**Plik**: `src/ai_portfolio/eval/dataset_sync.py` (lub równoważne)

**Cel**: Zbliżyć się do kursu `ensureDataset` / sync items — tylko jeśli Fazy 1–3 i live już działają.

**Kontrakt**: Flaga `--sync-langfuse` domyślnie off. Brak sync nie jest regresją MVP. Jeśli czas/ryzyko — można odłożyć i zostawić w Progress jako ręczne „skipped / deferred” tylko za zgodą przy implementacji; preferuj dostarczenie cienkiego syncu jeśli tanie.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest` zielone
- CLI `--help` pokazuje `mock|live`, `--yes`, opcjonalnie `--sync-langfuse`

#### Weryfikacja ręczna:

- Jeden przebieg `--mode live` (z confirm) kończy się czytelnym raportem
- Z kluczami: w Langfuse widać trace’e z przebiegu eval lub z UI `/ask`
- README wystarcza do odtworzenia mock eval + śladu bez czytania planu

**Uwaga implementacyjna**: Po Fazie 4 ręcznie potwierdź FR-010/FR-011 jako demoable pod CV.

---

## Strategia testowania

### Testy jednostkowe:

- No-op tracing bez kluczy / bez paczki
- CallLog po `answer_question` (cite vs early refuse)
- Scorery: cited_and_hits, grounding, search_used na sztucznych Result + log
- Walidacja datasetu (za mało / za dużo / brak pól)

### Testy integracyjne:

- TestClient `/ask` bez regresji karty / odmowy
- Smoke `ai-portfolio-eval --mode mock --yes`
- Granica: `web` nie importuje `retrieval`

### Kroki testowania ręcznego:

1. Ustaw `LANGFUSE_*`, odpal uvicorn, zadaj golden question → sprawdź tree w Langfuse.
2. Odpal mock eval → sprawdź trzy scorery na ≥10 cases.
3. (Opcjonalnie) live eval z confirm → porównaj z mockiem na tych samych id.
4. Uruchom bez `LANGFUSE_*` → aplikacja i mock eval nadal OK.

## Uwagi dotyczące wydajności

Concurrency eval = 2 ogranicza burst do API. Mock jest domyślny w CI. Nie buforować LLM w tej zmianie.

## Uwagi dotyczące migracji

Brak migracji schematu retrieval/HITL. Nowe artefakty: opcjonalna paczka langfuse, pliki `evals/`, skrypt CLI. Istniejące `.data/retrieval.db` bez zmian.

## Referencje

- Roadmapa S-04: `context/foundation/roadmap.md`
- PRD FR-010 / FR-011: `context/foundation/prd.md`
- Orkiestracja: `src/ai_portfolio/cited_answer/service.py`
- `/ask`: `src/ai_portfolio/web/app.py`
- CLI wzorzec: `src/ai_portfolio/index.py`
- Kurs (poza repo): `AIDevs/.../03_01_observability`, `.../03_01_evals`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Szkielet śladu (root span)

#### Automated

- [x] 1.1 Pakiet tracing z no-op bez kluczy istnieje — c0a18a6
- [x] 1.2 pytest przechodzi bez zmiennych Langfuse — c0a18a6
- [x] 1.3 Test: nieaktywny tracing nie zmienia odpowiedzi TestClient /ask — c0a18a6

#### Manual

- [x] 1.4 Z kluczami Langfuse: jedno pytanie tworzy trace ask — c0a18a6
- [x] 1.5 Bez kluczy: lokalne /ask działa jak przed zmianą — c0a18a6

### Phase 2: Spany bibliotekowe + CallLog

#### Automated

- [x] 2.1 Test CallLog po answer_question (search vs early empty) — d5a3585
- [x] 2.2 pytest zielone; web nie importuje retrieval — d5a3585
- [x] 2.3 Brak regresji MockCompleter cited/refuse — d5a3585

#### Manual

- [x] 2.4 Langfuse: tree ask z dziećmi search/complete (gdy wołane) — d5a3585

### Phase 3: Offline eval MVP (mock)

#### Automated

- [x] 3.1 Dataset 10–20 cases przechodzi walidację — 09bb070
- [x] 3.2 ai-portfolio-eval --mode mock --yes kończy się 0 — 09bb070
- [x] 3.3 pytest w tym tests/eval zielone — 09bb070

#### Manual

- [x] 3.4 Raport terminala czytelny dla cite / grounding / search-used — 09bb070

### Phase 4: Live + dokumentacja (+ opcjonalny sync)

#### Automated

- [x] 4.1 pytest zielone po live/docs — ba54705
- [x] 4.2 CLI --help pokazuje mock|live, --yes, opcjonalnie --sync-langfuse — ba54705

#### Manual

- [x] 4.3 Jeden przebieg --mode live z confirm daje czytelny raport — ba54705
- [x] 4.4 Z kluczami: ślad widoczny w Langfuse (eval lub /ask) — ba54705
- [x] 4.5 README wystarcza do odtworzenia mock eval + śladu — ba54705
