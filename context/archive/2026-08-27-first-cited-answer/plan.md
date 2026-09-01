# Pierwsza odpowiedź z cytatem — plan implementacji

## Przegląd

Budujemy gwiazdę przewodnią S-01: analityk HIS z ważnym tokenem zadaje pytanie z dyżuru i dostaje **jedną kartę** z 1–3 cytatami (plik + zakres), a po kliknięciu cytatu — overlay z tym samym tekstem procedury i podświetlonym akapitem. Retrieval (F-02) i bramka tokenu (F-01) zostają; dokładamy cienki UI HTMX oraz warstwę „zawsze search, LLM tylko z hitów, cytaty = `Hit`”.

## Analiza stanu obecnego

`GET /` za middleware query `?token=` zwraca inline HTML z nagłówkiem „Ekran pytania” — bez formularza, bez HTMX, bez szablonów (`src/ai_portfolio/web/app.py`). Testy F-01 **zakazują** textarea, submit i słów „dokument”/„cytat” (`tests/web/test_token_gate.py`). Pakiet `web` nie może importować `ai_portfolio.retrieval` (ten sam test).

F-02 daje `search` / `read` i `Hit(source, start_char, end_char, content, section)` (`src/ai_portfolio/retrieval/models.py`, `search.py`). Złote pytanie z PRD trafia w `procedura-status-skierowania.md` i akapit z `ADM.PRZYJECIE.SKIER_STATUS`. Brak indeksu to `IndexNotReadyError`; brak trafień to `[]`. HTTP retrieval i karta nie istnieją.

Lekcja `02_02_hybrid_rag` to REPL z jednym narzędziem `search` bez offsetów i bez `read`. Nie importujemy jej jako pakietu. W `pyproject.toml` jest `httpx` i FastAPI; **nie ma** Jinja2 ani `python-multipart`. Tech-stack: FastAPI + HTML/HTMX.

## Pożądany stan końcowy

Na `http://127.0.0.1:8000/?token=…` widać ekran: status korpusu **bez liczby dokumentów**, gotowy przycisk z pytaniem o status skierowania, pole + Enter, pustą krótką listę pytań sesji. Po wysłaniu: „Szukam w procedurach…”, potem jedna karta (nie lista top-N). Cytaty pochodzą z obiektów `Hit` (max 3). Overlay pokazuje pełny plik seed, nagłówek nazwy pliku i `<mark>` na `[start_char:end_char]`. Pole/ścieżka na karcie tylko jeśli występują w tekście cytatów; w przeciwnym razie karta instrukcji nie powstaje (minimalna odmowa). 0 hitów → ta sama minimalna odmowa, **nie** mylona z „korpus niedostępny”.

### Kluczowe odkrycia:

- Middleware czyta **wyłącznie** query `token` (`web/app.py`, `gate.py`) — każde `hx-get` / `hx-post` musi powtórzyć `?token=`; pole formularza bez query nie przejdzie bramki.
- Test F-01 `test_matching_token_returns_placeholder_html` i zakaz importu retrieval w `web/*.py` trzeba **zaktualizować albo przenieść kontrakt**: ekran S-01 ma formularz; orchestracja retrieval żyje poza `web/` (np. `ai_portfolio.cited_answer`), żeby `web` wołał serwis, nie `search` bezpośrednio.
- `read()` zwraca tylko wycinek; overlay „ten sam tekst źródłowy” wymaga odczytu **całego** pliku z tymi samymi regułami basename co `read` (`search.py` ok. 132–156).
- Cytaty UI muszą być `Hit`, nie wolnym tekstem modelu — inaczej FR-007 (zgodność + podświetlenie) i FR-008 są niewykonalne.
- `httpx` już jest; wzorzec wstrzykiwanego protokołu jak `Embedder` / `MockEmbedder` (`retrieval/embeddings.py`) nadaje się do `Completer`.

## Czego NIE robimy

- Pełna bramka produktowa S-02 (rozbudowana odmowa, ewaluacja „czy wolno instruować”) — tu tylko minimalne „nie wiem” przy 0 hitach albo przy złamaniu FR-008.
- Pętla narzędzi agenta search+read (S-04 / późniejszy agent); HITL; Langfuse; dataset 10–20 pytań.
- Cookie/sesja serwerowa, historia poza DOM, wielowątkowy czat, „dopytaj”, upload, liczba dokumentów, JSON SPA.
- Import pakietowy `02_02_hybrid_rag`.
- Zmiana transportu tokenu (nadal query); `/health`; Fly/FR-014.
- Lista wielu chunków jako wynik dla analityka.

## Podejście do implementacji

**Retrieve-then-ground.** `POST` pytania: `search_fts` (limit 1) — puste FTS = odmowa bez LLM, nawet gdy hybrid mógłby zwrócić sąsiada wektorowego — potem `search(query)` → weź co najwyżej 3 hity → jeśli pusto, partial odmowy bez LLM → w przeciwnym razie `Completer` dostaje pytanie + te hity i zwraca tylko prozę; karta renderuje cytaty z hitów. Po prozie: skan FR-008 (identyfikatory typu `ADM.…` oraz ścieżki z ` -> ` w prozie, których nie ma w złączonym `Hit.content` → odmowa zamiast karty instrukcji). Overlay: nowy helper odczytu całego seed + znacznik zakresu.

UI: Jinja2 + HTMX (CDN). GET `/` serwuje stronę; POST `/ask` i GET `/source` zwracają fragmenty HTML. Token w każdym URL z kontekstu requestu. Historia: po udanym wysłaniu dopisz pytanie do listy w DOM (bez persystencji).

## Krytyczne szczegóły implementacji

**Token i HTMX.** Middleware nie czyta body. Szablony dostają `token` z `request.query_params` i wstawiają go w `hx-post`, `hx-get` i `action`. Brak tokenu w URL partiala = 401 na wskaźniku ładowania.

**Offsety podświetlenia.** `Hit.start_char` / `end_char` to indeksy `str` Pythona (jak F-02). `<mark>` musi ciąć ten sam `str` co plik UTF-8; nie przeliczać na bajty.

**Izolacja pakietów.** Trasy w `web/` importują serwis cytatu; serwis importuje retrieval. Nie łamać tego kierunku zależności.

**Fabryka aplikacji.** `create_app(*, completer=None, db_path=None, embedder=None, seed_dir=None)` — brak argumentów to produkcja (Completer HTTP, `DEFAULT_DB_PATH`, `OpenAIEmbedder`, `DEFAULT_SEED_DIR` w overlay). Testy budują `TestClient(create_app(completer=…, db_path=…, embedder=…))`. Overlay używa `seed_dir` ze stanu aplikacji (jak `db_path`). Modułowy `app = create_app()` dla uvicorn zostaje bez argumentów.

## Faza 1: Ekran pytania i powłoka HTMX

### Przegląd

Zastępuje placeholder prawdziwym ekranem sesji (FR-002, FR-003, FR-005 szkielet) za tą samą bramką tokenu. Jeszcze bez karty RAG.

### Wymagane zmiany:

#### 1. Zależności szablonów i formularzy

**Plik**: `pyproject.toml`

**Cel**: Umożliwić Jinja2 i POST `application/x-www-form-urlencoded` w FastAPI.

**Kontrakt**: Zależności `jinja2` oraz `python-multipart` (wersje zgodne z FastAPI 0.141). Lockfile przez uv.

#### 2. Szablony ekranu

**Plik**: `src/ai_portfolio/web/templates/` (np. `base.html`, `question.html`)

**Cel**: Ekran po polsku: status korpusu bez liczby plików, przycisk gotowego pytania z PRD, pole tekstowe zatwierdzane Enterem, kontener historii (pusta lista), kontener wyniku, ukryty/widoczny stan „Szukam w procedurach…” jako `hx-indicator`. HTMX z CDN.

**Kontrakt**: Widoczny stały tekst statusu w jednym z dwóch wariantów ustawianych serwerem przy GET `/`: „korpus seed gotowy” albo „korpus niedostępny” — **nigdy** liczba dokumentów. Przycisk wstawia dokładnie: `Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?`. Atrybuty HTMX na formularzu wskazują `POST /ask?token=…`. Lista historii jest w DOM, bez zapisu po stronie serwera.

#### 3. Status korpusu (start pakietu serwisu)

**Plik**: `src/ai_portfolio/cited_answer/` (`corpus_status` + `__init__.py`)

**Cel**: Dać GET `/` gotowość indeksu bez importu retrieval w `web/*.py`.

**Kontrakt**: `corpus_status(*, db_path=None) ->` np. `"ready" | "unavailable"` na bazie `IndexNotReadyError`. Żadnej liczby dokumentów. Brak Completera i `answer_question` w tej fazie.

#### 4. Trasa GET `/` i montowanie szablonów

**Plik**: `src/ai_portfolio/web/app.py`

**Cel**: Zwracać szablon zamiast `PLACEHOLDER_HTML`. Przy GET wywołać `corpus_status()` (nie `search` i nie `ai_portfolio.retrieval` z plików `web/`).

**Kontrakt**: 200 + `text/html` przy ważnym tokenie; 401 bez zmian. Middleware nietknięty semantycznie.

#### 5. Testy F-01 vs nowy ekran

**Plik**: `tests/web/test_token_gate.py` oraz nowe testy ekranu

**Cel**: Zachować 401. Zmienić asercje 200: jest formularz i znacznik ekranu pytania; usunąć zakaz textarea/submit. Izolacja: `web/*.py` nadal bez `ai_portfolio.retrieval`; wolno importować `ai_portfolio.cited_answer` (lub równoważną nazwę pakietu serwisu).

**Kontrakt**: Testy nie szukają już braku formularza. Test importu retrieval w `web/` zostaje.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/web/ -q` przechodzi (401 bez zmian; 200 zawiera formularz, przycisk złotego pytania, status korpusu bez cyfr liczby dokumentów).
- W `src/ai_portfolio/web/*.py` nie ma importu `ai_portfolio.retrieval`.

#### Weryfikacja ręczna:

- Otworzenie `/?token=…`: widać status korpusu, przycisk, pole, pustą historię; bez karty cytatu.
- Submit (nawet jeśli `/ask` jeszcze 404/stub) zachowuje `?token=` w żądaniu HTMX (DevTools) albo stub `/ask` zwraca 200-placebo — jeśli faza 1 zostawia stub, ma on być za bramką z tokenem w query.

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie, zanim przejdziesz dalej.

---

## Faza 2: Pytanie → karta z cytatami

### Przegląd

Jedno żądanie pytania kończy się partialem HTML: ładowanie po stronie klienta (HTMX), potem karta 1–3 cytatów albo minimalna odmowa, albo stan indeksu.

### Wymagane zmiany:

#### 1. Serwis cytowanej odpowiedzi

**Plik**: `src/ai_portfolio/cited_answer/` (pakiet: modele wyniku + orchestracja)

**Cel**: Złożyć wynik sesji bez UI: FTS-gate → search → cap 1–3 → Completer albo wczesne wyjście. Pakiet `cited_answer` już istnieje po fazie 1 (`corpus_status`); tu dochodzi `answer_question`.

**Kontrakt**: Publiczna funkcja typu `answer_question(question: str, *, completer, embedder, db_path albo conn) ->` wynik rozróżniający co najmniej: `cited` (proza + krotka hitów 1–3), `empty` (0 hitów), `index_unavailable` (`IndexNotReadyError`). Completer: protokół `complete(question, hits) -> str`; mock w testach **nie woła sieci**. Produkcja: `httpx` `POST` na `{baza}/chat/completions` (nie Responses API), **bez** `tools`. Wzorzec klienta jak `OpenAIEmbedder`. **Nie** wołać `search()` bez `embedder=` — default w `search` to `OpenAIEmbedder()` i przy braku klucza cicho spada na FTS. Limit `search` na potrzeby karty: nie więcej niż 3 hity w wyniku `cited`. Nie zwracać liczby dokumentów.

**Addendum (przegląd fazy 2):** Completer i `OpenAIEmbedder` idą przez `ai_portfolio.openai_compat`. Domyślna baza to `https://openrouter.ai/api/v1` (`OPENROUTER_API_URL`). Przy hoście OpenRouter klucz to wyłącznie `OPENROUTER_API_KEY`; `OPENAI_API_KEY` tylko gdy baza nie zawiera `openrouter.ai`. Model: `OPENAI_CHAT_MODEL` albo `gpt-4o-mini`, potem prefiks `openai/` gdy w nazwie nie ma `/`. Przed hybrid `search` serwis woła `search_fts(..., limit=1)`: puste FTS = `empty` bez Completera (nonsens na małym indeksie nie cytuje sąsiada wektorowego).

#### 2. Partial karty i stany

**Plik**: szablony HTMX (np. `answer_card.html`, `refuse.html`, `index_unavailable.html`)

**Cel**: Jedna karta: proza + 1–3 cytaty (nazwa pliku + lokalizacja zrozumiała dla człowieka, np. sekcja albo zakres). 0 hitów: minimalne „nie wiem” bez instrukcji „co kliknąć”. Brak indeksu: osobny komunikat „korpus niedostępny”, nie ten sam tekst co odmowa.

**Kontrakt**: Cytaty w HTML niosą `source`, `start_char`, `end_char` (data-atrybuty lub query do fazy 3). Zero elementów wyglądających jak ranking 4+ chunków.

#### 3. POST `/ask`

**Plik**: `src/ai_portfolio/web/app.py`

**Cel**: Przyjąć pytanie, wywołać serwis, zwrócić fragment HTML. HTMX `hx-indicator` pokazuje „Szukam w procedurach…” do czasu odpowiedzi.

**Kontrakt**: Trasa za istniejącym middleware. Handler bierze completer/db/embedder z argumentów `create_app` (nie z globali importu). Puste pytanie: ten sam partial z prośbą o treść (200, żeby HTMX wstawił HTML) — bez wywołania search. Błąd Completera / sieci LLM: komunikat „nie udało się złożyć odpowiedzi”, **nie** „nie wiem” i **nie** stack trace. TestClient w fazie 2 woła `create_app` z `MockCompleter`, ścieżką fixture indeksu i `MockEmbedder` (jak testy F-02).

#### 4. Historia w DOM

**Plik**: szablon + minimalny skrypt albo `hx-on`

**Cel**: Po wysłaniu dopisać treść pytania do krótkiej listy sesji (FR-005). Odświeżenie strony czyści listę.

**Kontrakt**: Serwer nie przechowuje historii. Brak wątków i „dopytaj”.

#### 5. Testy serwisu i HTML

**Plik**: `tests/cited_answer/`, `tests/web/`

**Cel**: Złote pytanie + `indexed_db` jak F-02 + mock Completer → karta zawiera `procedura-status-skierowania.md`. Nonsense query → odmowa, Completer nie wywołany. Brak DB → korpus niedostępny. TestClient POST `/ask?token=` z mockiem.

**Kontrakt**: CI bez `OPENAI_API_KEY`. Fixture mock Completera zwraca stałą prozę bez identyfikatorów spoza hitów (FR-008 w fazie 3).

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/cited_answer tests/web -q` przechodzi, w tym: złote pytanie → źródło złote w HTML; 0 hitów → odmowa i brak wywołania Completera; brak indeksu → inny znacznik niż odmowa; POST `/ask` z `MockEmbedder` przy ustawionym `OPENAI_API_KEY` nie wychodzi w sieć.
- Żaden test nie asseruje liczby dokumentów w odpowiedzi HTTP.

#### Weryfikacja ręczna:

- Z indeksem (`python -m ai_portfolio.index`) i kluczem API: przycisk złotego pytania → wskaźnik „Szukam w procedurach…” → karta z cytatem pliku skierowania.
- Historia pokazuje zadane pytanie po odpowiedzi.
- Pytanie bez sensu → „nie wiem”, bez ścieżki klikania.
- Bez pliku `.data/retrieval.db` → „korpus niedostępny”, nie „nie wiem”.

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie, zanim przejdziesz dalej.

---

## Faza 3: Overlay źródła i FR-008

### Przegląd

Klik cytatu otwiera overlay z pełnym tekstem procedury i podświetleniem zakresu hitu. Karta nie instruuje polem/ścieżką spoza cytowanego tekstu.

### Wymagane zmiany:

#### 1. Odczyt całego pliku seed

**Plik**: `src/ai_portfolio/retrieval/search.py` (obok `read`) oraz eksport w `retrieval/__init__.py`

**Cel**: Bezpiecznie wczytać cały dokument do overlayu.

**Kontrakt**: `read_document(source: str, *, seed_dir=…) -> str` — te same reguły co `read` (tylko basename, `SeedReadError` gdy brak pliku / zła nazwa). Nie używać path traversal.

#### 2. GET overlay

**Plik**: trasa + szablon overlay (dialog/modal)

**Cel**: Po kliknięciu cytatu: nagłówek = nazwa pliku, treść = pełny markdown/plain, akapit zakresu owinięty w `<mark>`. Tekst w `<mark>` == `read(source, start, end)` == `document[start:end]`.

**Kontrakt**: Query: `source`, `start_char`, `end_char`, `token`. 400/404 przy `SeedReadError` lub zakresie poza długością — bez wycieku ścieżki dysku. HTMX ładuje overlay; zamknięcie wraca do karty bez nowego pytania.

**Addendum (przegląd fazy 3):** Nie-int `start_char` / `end_char` zostaje FastAPI **422 JSON** (walidacja typu przed handlerem). 400 HTML dotyczy tylko zakresu poza długością dokumentu. Linki cytatu z karty zawsze niosą inty.

#### 3. Skan FR-008

**Plik**: logika w `cited_answer` (czysta funkcja, łatwa do testu)

**Cel**: Z prozy modelu i złączonego tekstu cytatów: jeśli proza zawiera identyfikator pola `ADM.`… albo ścieżkę z ` -> `, którego **nie ma** jako podciągu w cytatach → wynik jak `empty` (minimalna odmowa, bez instrukcji). Jeśli identyfikator **jest** w cytacie, karta może go pokazać (np. wyróżnienie na karcie).

**Kontrakt**: Pytanie potoczne nie musi zawierać nazwy pola. Test: mock Completer wymyśla `ADM.FAKE.POLE` przy hitach ze złotego pliku → HTML odmowy, brak `ADM.FAKE.POLE` jako instrukcji. Test pozytywny: `ADM.PRZYJECIE.SKIER_STATUS` w hicie → może wystąpić na karcie.

**Addendum (przegląd fazy 3):** Skan S-01 porównuje pełne dopasowania regexu `ADM(?:\.[A-Z0-9_]+)+` oraz ścieżki z ` -> ` jako podciągi złączonego `Hit.content`. Nie jest to dopasowanie tokenu: krótszy identyfikator (np. `ADM.PRZYJECIE` przy hicie `ADM.PRZYJECIE.SKIER_STATUS`) liczy się jako zakotwiczony. Regex jest ASCII/wielkie litery — `adm.…` omija skan. Pełna bramka produktowa S-02 pozostaje poza zakresem.

#### 4. Testy overlay i FR-008

**Plik**: `tests/retrieval/` (read_document), `tests/cited_answer/`, `tests/web/`

**Cel**: Niezmiennik podświetlenia; GET `/source` z tokenem zwraca mark; bez tokenu 401.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest -q` (cały suite) przechodzi.
- Test: `document[start:end] == read(...)` i ten sam wycinek jest w `<mark>` odpowiedzi overlay.
- Test FR-008: zmyślone pole w prozie → odmowa; pole ze złotego akapitu przy złotym hicie → dozwolone na karcie.

#### Weryfikacja ręczna:

- Klik cytatu na złotym pytaniu: widać nazwę `procedura-status-skierowania.md`, ten sam akapit co w cytacie, podświetlenie na polu/ścieżce.
- Zamknięcie overlayu nie czyści karty.
- README: jak zaindeksować seed, ustawić token i `OPENAI_API_KEY` (ten sam klucz: embedding zapytania w `search` **oraz** Completer), otworzyć sesję; nadal że to PoC, nie produkcja HIS.

**Uwaga implementacyjna**: Po tej fazie zatrzymaj się na ręczne potwierdzenie.

---

## Strategia testowania

### Testy jednostkowe:

- `answer_question`: cited / empty / index_unavailable; cap 3 hitów.
- FR-008: proza z obcym `ADM.` vs kotwica w `Hit.content`.
- `read_document` + niezmiennik zakresu z `read`.

### Testy integracyjne:

- TestClient: token gate + GET `/` + POST `/ask` + GET overlay z fixture DB i mock Completer.
- Złote pytanie → złoty `source` w HTML karty.

### Kroki testowania ręcznego:

1. Zaindeksować seed, ustawić `AI_PORTFOLIO_TOKEN` i `OPENAI_API_KEY`, uruchomić uvicorn jak w README.
2. Otworzyć `/?token=`, kliknąć gotowe pytanie, poczekać na kartę.
3. Kliknąć cytat — overlay i podświetlenie.
4. Drugie pytanie w polu — historia ma dwa wpisy w tej karcie przeglądarki; odświeżenie czyści historię.
5. Bez bazy — komunikat korpusu; z bazą i nonsensem — „nie wiem”.

## Uwagi dotyczące wydajności

Brak osobnego budżetu. `search` już ogranicza kandydatów; karta tnie do 3. Timeout Completera ustawić w `httpx` (nie 300 s z lekcji REPL — rząd 30–60 s wystarczy na PoC).

## Uwagi dotyczące migracji

Brak migracji danych użytkowników. Wymagany lokalny indeks F-02 (`.data/retrieval.db`). Istniejące testy F-01 zmieniają asercje ekranu — to zamierzone.

## Referencje

- Mapa drogowa S-01: `context/foundation/roadmap.md`
- PRD US-01 / FR-002–FR-008: `context/foundation/prd.md`
- F-01: `context/archive/2026-08-25-minimal-token-gate/`
- F-02: `context/archive/2026-08-24-seed-retrieval-contract/`
- `Hit` / `search` / `read`: `src/ai_portfolio/retrieval/models.py`, `src/ai_portfolio/retrieval/search.py`
- Bramka: `src/ai_portfolio/web/app.py`, `src/ai_portfolio/web/gate.py`
- Wzorzec mockowanego HTTP: `src/ai_portfolio/retrieval/embeddings.py`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Faza 1: Ekran pytania i powłoka HTMX

#### Automatyczne

- [x] 1.1 `uv run pytest tests/web/ -q` przechodzi (401 bez zmian; 200 zawiera formularz, przycisk złotego pytania, status korpusu bez cyfr liczby dokumentów) — 1eba1b0
- [x] 1.2 W `src/ai_portfolio/web/*.py` nie ma importu `ai_portfolio.retrieval` — 1eba1b0

#### Ręczne

- [x] 1.3 Otworzenie `/?token=…`: status korpusu, przycisk, pole, pusta historia; bez karty cytatu — 1eba1b0
- [x] 1.4 Żądanie HTMX (lub stub `/ask`) zachowuje `?token=` w query — 1eba1b0

### Faza 2: Pytanie → karta z cytatami

#### Automatyczne

- [x] 2.1 `uv run pytest tests/cited_answer tests/web -q` przechodzi (złote pytanie → złote źródło; 0 hitów → odmowa bez Completera; brak indeksu → inny znacznik; MockEmbedder nie woła sieci mimo OPENAI_API_KEY) — 772a4a1
- [x] 2.2 Żaden test nie asseruje liczby dokumentów w odpowiedzi HTTP — 772a4a1

#### Ręczne

- [x] 2.3 Z indeksem i kluczem API: złoty przycisk → „Szukam w procedurach…” → karta z cytatem skierowania — 772a4a1
- [x] 2.4 Historia pokazuje zadane pytanie po odpowiedzi — 772a4a1
- [x] 2.5 Pytanie bez sensu → „nie wiem”, bez ścieżki klikania — 772a4a1
- [x] 2.6 Bez pliku `.data/retrieval.db` → „korpus niedostępny”, nie „nie wiem” — 772a4a1

### Faza 3: Overlay źródła i FR-008

#### Automatyczne

- [x] 3.1 `uv run pytest -q` (cały suite) przechodzi — a8b0ea2
- [x] 3.2 Overlay: `document[start:end] == read(...)` i ten sam wycinek w `<mark>` — a8b0ea2
- [x] 3.3 FR-008: zmyślone pole → odmowa; kotwica ze złotego hitu → dozwolona na karcie — a8b0ea2

#### Ręczne

- [x] 3.4 Klik cytatu na złotym pytaniu: nazwa `procedura-status-skierowania.md`, ten sam akapit, podświetlenie — a8b0ea2
- [x] 3.5 Zamknięcie overlayu nie czyści karty — a8b0ea2
- [x] 3.6 README: indeks, token, `OPENAI_API_KEY` (embed zapytania + Completer), sesja; adnotacja że to PoC, nie produkcja HIS — a8b0ea2
