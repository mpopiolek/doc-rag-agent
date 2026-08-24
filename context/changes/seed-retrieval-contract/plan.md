# Kontrakt indeksu korpusu seed — plan implementacji

## Przegląd

Budujemy w `src/ai_portfolio` warstwę indeksu i wyszukiwania na fałszywym korpusie HIS (bez danych pacjenta): hybrid retrieval (FTS5 + embeddingi + RRF) oraz kontrakt `search` / `read`, który zwraca **nazwę pliku + zakres znaków + treść**. To odblokowuje S-01 (karta cytatu i podświetlenie), ale nie buduje UI, HTTP sesji ani bramki tokenu.

## Analiza stanu obecnego

Produkt to szkielet uv/FastAPI: `src/ai_portfolio/__init__.py` drukuje hello, brak tras, indeksu, testów i seedu. Hybrid RAG istnieje tylko jako kopia lekcji `02_02_hybrid_rag/` (nieimportowana). Tam ingest to `.md`/`.txt` → chunki separatorowe (1000/200) → SQLite FTS5 + sqlite-vec; narzędzie agenta zwraca wyłącznie `{source, section, content}` — **bez offsetów**. Mapa drogowa wymaga zakresu fragmentu; panel S-01 nie da się na samym nagłówku sekcji. Lekcja pomija też `read` fragmentu, choć notatki kształtu zakładają pętlę search → read.

## Pożądany stan końcowy

Po `uv run python -m ai_portfolio.index` korpus `data/seed/` jest w lokalnej bazie. Wywołanie `search` na pytaniu z PRD („Gdzie w systemie ustawiam status skierowania po przyjęciu pacjenta?”) zwraca trafienie, którego zakres **nachodzi** na złoty akapit z nazwą pola/ścieżki. `read(source, start, end)` zwraca ten sam wycinek z pliku na dysku. Brak trafień to pusta lista; brak indeksu to osobny błąd; pad embed → FTS. Żaden publiczny typ nie eksponuje liczby dokumentów.

### Kluczowe odkrycia:

- Narzędzie lekcji gubi zakres: `02_02_hybrid_rag/src/agent/tools.py` (ok. 76–83) serializuje tylko `source`, `section`, `content`.
- Schema chunków ma `chunk_index` i `chars`, nie start/end: `02_02_hybrid_rag/src/db/index.py` (ok. 78–85).
- `chunk_by_separators` nie zwraca pozycji w dokumencie; `find()` na próbce przy overlapie jest niejednoznaczny (`02_02_hybrid_rag/src/db/chunking.py`).
- Degradacja FTS przy padzie embed już jest w `hybrid_search` (`02_02_hybrid_rag/src/db/search.py`, ok. 202–210).
- sqlite-vec wymaga `enable_load_extension` na czas `sqlite_vec.load` (`02_02_hybrid_rag/src/db/index.py`, ok. 53–57).
- FR-002 (UI „korpus seed gotowy” bez liczby) i karta 1–3 cytatów należą do S-01, nie do tego fundamentu (`context/foundation/roadmap.md` F-02 / S-01).

## Czego NIE robimy

- HTTP, ekran pytania, bramka tokenu (F-01), karta odpowiedzi, panel źródła, historia sesji (S-01).
- Odmowa „nie wiem” jako produkt (S-02) — tu tylko pusta lista albo błąd indeksu.
- Upload plików (FR-013), demo poza localhost, Langfuse, HITL, offline eval 10–20 (S-04).
- Import pakietowy folderu `02_02_hybrid_rag` (zostaje referencją; kod produktu żyje w `src/ai_portfolio`).
- Pokazywanie lub zwracanie liczby dokumentów w kontrakcie publicznym.
- Lista wielu trafień jako wynik dla analityka — `search` może zwrócić małą pulę kandydatów (limit wewnętrzny) dla przyszłego agenta, nie UI „top 10”.

## Podejście do implementacji

Przenieść wzorzec Pythona z `02_02_hybrid_rag/src/db/` do pakietu produktu: ten sam SQLite (dokumenty, chunki, FTS5, vec0), ten sam RRF (`k=60`), ten sam model `text-embedding-3-small` (wymiar 1536), hash SHA-256 przy reindeksie. Rozszerzyć chunker tak, by każdy chunk był **spójnym wycinkiem** `text[start:end]` z zapisanymi offsetami. Publiczne API: jeden string zapytania użyty i jako FTS, i jako semantyka (S-01 nie będzie składał dwóch zapytań). Embeddings za protokołem wstrzykiwanym — testy mockują wektory, CI nie woła API.

## Krytyczne szczegóły implementacji

**Czas i cykl życia.** Offsetów nie wolno odtwarzać przez `str.find` po chunkowaniu: overlap duplikuje tekst i `find` trafia w złe miejsce. Split musi prowadzić pozycje w oryginalnym dokumencie. Niezmiennik: `content == source_text[start_char:end_char]` (start włącznie, end wyłącznie, UTF-16 nie wchodzi — liczymy znaki Pythona / code points w `str`).

**sqlite-vec.** Przed `sqlite_vec.load` włączyć load_extension, zaraz potem wyłączyć. Bez tego indeks wektorowy nie wstanie na Windows.

**Read.** Źródłem prawdy dla `read` jest plik w `data/seed/`, nie kopia w tabeli `documents`. Jeśli plik zniknął po indeksie, `read` rzuca błąd odczytu (osobny od „indeks niegotowy”).

**FTS.** Lekcja odrzuca tokeny długości 1; polskie stop-słowa jednoliterowe i tak wypadają. Nie zmieniać na potrzeby v1.

## Faza 1: Korpus seed i niezmiennik zakresu

### Przegląd

Dwa–trzy fałszywe pliki procedur HIS na dysku, w tym złoty akapit pod pytanie z PRD, plus chunker zwracający plik + `(start_char, end_char)` bez bazy.

### Wymagane zmiany:

#### 1. Pliki seed

**Plik**: `data/seed/*.md`

**Cel**: Dać indeksowi prawdziwy (fałszywy klinicznie) korpus: 2–3 procedury markdown, bez danych pacjenta (brak PESEL, brak prawdziwych tożsamości). Jedna procedura musi zawierać ścieżkę/nazwę pola statusu skierowania **w akapicie**, który ma trafić złote pytanie z PRD. Pozostałe pliki to dystraktory (np. zgoda, komunikat), żeby search nie „wygrywał” jedynym dokumentem.

**Kontrakt**: Katalog `data/seed/`; tylko `.md`. Złoty plik ma stabilną nazwę bazową (np. `procedura-status-skierowania.md`). W testach fazy 4 ten sam akapit jest zapisany jako oczekiwany wycinek (nie liczba plików w API).

#### 2. Chunker z offsetami

**Plik**: `src/ai_portfolio/retrieval/chunking.py`

**Cel**: Zachować hierarchię separatorów lekcji (1000/200, te same separatory), ale każdy chunk ma `start_char` / `end_char` w współrzędnych pełnego dokumentu. Sekcja markdown może zostać w metadanych jako pomoc dla S-01, nie zastępuje zakresu.

**Kontrakt**: Funkcja typu `chunk_document(text: str, source: str) -> list[Chunk]`, gdzie `Chunk` ma `source`, `content`, `start_char`, `end_char`, opcjonalnie `section`. Niezmiennik powyżej obowiązuje także przy overlapie.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Test jednostkowy: dla fixture z overlapem `content == text[start:end]` dla każdego chunka; zakresy rosną; overlap jest dozwolony (sąsiednie zakresy mogą się przecinać).
- W `data/seed/` leżą 2–3 pliki `.md`; złoty plik zawiera nazwę pola/ścieżki w akapicie o statusie skierowania.

#### Weryfikacja ręczna:

- Otwarcie złotego pliku: akapit da się wskazać palcem jako „to cytujemy przy pytaniu z PRD”; zero danych pacjenta.

**Uwaga implementacyjna**: Po tej fazie i automatycznej weryfikacji zatrzymaj się na potwierdzenie ręczne, zanim przejdziesz dalej.

---

## Faza 2: Schema, indeks, embeddingi

### Przegląd

Lokalna baza SQLite z FTS5 + sqlite-vec, indeksowanie seedu z hashem, wsadowe embeddingi za protokołem.

### Wymagane zmiany:

#### 1. Zależności i ścieżki

**Plik**: `pyproject.toml`

**Cel**: Dodać runtime: `sqlite-vec`, `httpx` (klient embed jak w lekcji). Ścieżka bazy poza gitem (np. `.data/retrieval.db`). Skrypt konsoli albo `python -m ai_portfolio.index` buduje indeks z `data/seed/`.

**Kontrakt**: `ai-portfolio` może pozostać hello; nowy entry (np. `ai-portfolio-index`) albo `__main__` modułu index. `.gitignore` obejmuje `.data/`. Klucz API tylko ze środowiska (jak lekcja), nie w repo.

#### 2. Schema

**Plik**: `src/ai_portfolio/retrieval/db.py`

**Cel**: Otworzyć/utworzyć DB, załadować sqlite-vec, utworzyć tabele jak w lekcji plus kolumny `start_char` i `end_char` na `chunks`.

**Kontrakt**: `documents(source UNIQUE, content, hash, indexed_at)`; `chunks(..., start_char, end_char, section, chars)`; `chunks_fts` external-content + triggery; `chunks_vec` `float[1536]`. WAL, FK, busy_timeout jak w lekcji.

#### 3. Indexer i embed

**Pliki**: `src/ai_portfolio/retrieval/indexer.py`, `src/ai_portfolio/retrieval/embeddings.py`

**Cel**: Skan `.md` w `data/seed/`, skip po SHA-256, reindeks przy zmianie, usuwanie dokumentów których plików już nie ma. Embed wsadowo (batch 20). W testach podmienialny `Embedder`.

**Kontrakt**: `index_seed(conn, seed_dir, embedder) -> None`. Publiczny embedder: `embed(texts: list[str]) -> list[list[float]]` o wymiarze 1536. Produkcyjna implementacja: `text-embedding-3-small` przez HTTP Bearer.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Test: dwukrotne indeksowanie tego samego hasha nie duplikuje wierszy `documents`.
- Test: zmiana treści pliku zmienia hash i nadpisuje chunki (stare `chunk_id` nie wiszą w `chunks_vec`).
- `uv run python -m ai_portfolio.index` (lub ustalony skrypt) kończy się kodem 0, gdy embedder jest dostępny albo w teście użyto mocka — ścieżka CLI z mockiem, jeśli produkcyjny embed wymaga klucza.

#### Weryfikacja ręczna:

- Po indeksie z prawdziwym kluczem (opcjonalnie, poza CI) baza `.data/retrieval.db` istnieje i nie trafia do gita.

---

## Faza 3: Kontrakt search i read oraz awarie

### Przegląd

Publiczne typy trafień i błędów: hybrid search, read z dysku, pusta lista vs indeks niegotowy vs degradacja FTS.

### Wymagane zmiany:

#### 1. Modele publiczne

**Plik**: `src/ai_portfolio/retrieval/models.py`

**Cel**: Jedno miejsce kontraktu dla S-01 i testów, bez liczby dokumentów.

**Kontrakt**: `Hit`: `source: str` (basename, jak w lekcji), `start_char: int`, `end_char: int`, `content: str`, opcjonalnie `section`. Wyjątek `IndexNotReadyError` gdy brak pliku bazy albo brak wierszy w `documents`. Wyjątek odczytu pliku przy `read`, gdy plik nie istnieje. Żadne pole `document_count`.

#### 2. Search i read

**Pliki**: `src/ai_portfolio/retrieval/search.py`, ewentualnie `src/ai_portfolio/retrieval/__init__.py` jako fasada

**Cel**: `search(query: str, *, limit: int = 5) -> list[Hit]` — ten sam string na FTS i embedding; RRF jak w lekcji; przy błędzie embed tylko FTS (nie pusta lista z tego powodu, o ile FTS coś ma). `read(source: str, start_char: int, end_char: int) -> str` czyta UTF-8 z `data/seed/<source>` i wycina `[start:end]`.

**Kontrakt**: `search` nie rzuca przy braku trafień — `[]`. `search` rzuca `IndexNotReadyError`, gdy indeksu nie ma. Limit domyślny 5 (pula dla agenta, nie karta 1–3). Nie zwracać wewnętrznych `rrf` / `id` w `Hit`, chyba że S-01 ich nie potrzebuje — zostawiamy poza publicznym modelem.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Test: brak pliku DB → `IndexNotReadyError`.
- Test: pusta baza documents → `IndexNotReadyError`.
- Test: indeks jest, query bez sensu → `[]`.
- Test: embedder rzuca → wyniki wyłącznie z FTS (fixture z unikalnym tokenem FTS).
- Test: `read` złotego zakresu zgadza się z wycinkiem pliku; zły basename → błąd odczytu.

#### Weryfikacja ręczna:

- Krótki smoke w REPL: `search` na pytaniu z PRD zwraca `source` złotego pliku (gdy klucz embed jest dostępny albo FTS sam wystarcza na unikalne frazy z procedury).

---

## Faza 4: Testy kontraktu na złotym pytaniu

### Przegląd

Pytest z mockowanym embedem: pytanie z PRD → plik + zakres nachodzi na złoty akapit. Dev-dependency i komenda, którą da się odpalić bez API.

### Wymagane zmiany:

#### 1. Pytest i fixture

**Pliki**: `pyproject.toml` (grupa `dev`: `pytest`), `tests/retrieval/test_golden_query.py`, `tests/retrieval/conftest.py`

**Cel**: Zindeksować `data/seed/` na tymczasowej bazie z deterministycznym mockiem (np. wektor z hasha tekstu albo stałe wektory per plik). Złoty akapit: stałe `start_char`/`end_char` wyliczone z pliku w teście (szukanie jednoznacznego znacznika w seedzie, np. unikalna fraza pola — nie `find` na całym chunku). Asercja: istnieje hit z `source` złotego pliku oraz przedział hit przecina przedział złotego akapitu; `hit.content` jest spójny z plikiem.

**Kontrakt**: `uv run pytest tests/retrieval -q` przechodzi bez sieci. Seed musi zawierać unikalną frazę kotwicy (nazwa pola) używaną tylko w złotym akapicie.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/retrieval -q` kończy się kodem 0.
- Test złoty: przecięcie zakresów niepuste; `read` tego zakresu zawiera kotwicę pola.

#### Weryfikacja ręczna:

- Autorka czyta asercję i seed: to nadal to samo pytanie z PRD, nie „dowolne ≥1 trafienie”.

**Uwaga implementacyjna**: Po fazie 4 fundament F-02 jest domknięty; UI „korpus seed gotowy” zostaje na S-01.

---

## Strategia testowania

### Testy jednostkowe:

- Niezmiennik offsetów chunkera (w tym overlap).
- Idempotencja indeksu i reindeks po zmianie pliku.
- Typowane awarie (`IndexNotReadyError`, pusta lista, degradacja FTS).
- Spójność `read` z dyskiem.

### Testy integracyjne:

- Złote pytanie na prawdziwych plikach seed + mock embed + tymczasowa DB (faza 4).

### Kroki testowania ręcznego:

1. Przeczytać seed pod kątem RODO: tylko fikcyjne procedury.
2. Wskazać złoty akapit i porównać z wynikiem `search` (lokalnie, z kluczem lub bez — FTS na kotwicy).
3. Potwierdzić, że odpowiedź API/biblioteki nie zawiera liczby dokumentów.
4. Nie otwierać UI — go nie ma.

## Uwagi dotyczące wydajności

Skala small, kilka plików markdown. Brak budżetu opóźnień poza „indeks seedu mieści się w jednej sesji deweloperskiej”. Nie wprowadzać cache’u poza SQLite lekcji.

## Uwagi dotyczące migracji

Greenfield: brak danych produkcyjnych. Plik `.data/retrieval.db` wolno skasować i zbudować od zera. Zmiana schematu = usunięcie pliku bazy, bez migracji Alembic w v1.

## Referencje

- Mapa drogowa F-02: `context/foundation/roadmap.md`
- PRD FR-002 / US-01 / FR-006–008: `context/foundation/prd.md`
- Wzorzec DB/search: `02_02_hybrid_rag/src/db/`
- Notatki kształtu (hybrid, search → read): `context/foundation/shape-notes.md`

## Progress

> Konwencja: `- [ ]` oczekujące, `- [x]` wykonane. Dodaj ` — <commit sha>` po wylądowaniu kroku. Nie zmieniaj nazw tytułów kroków. Zobacz `references/progress-format.md`.

### Faza 1: Korpus seed i niezmiennik zakresu

#### Automatyczne

- [x] 1.1 Test jednostkowy: dla fixture z overlapem content == text[start:end] dla każdego chunka; zakresy rosną; overlap dozwolony — e7480bf
- [x] 1.2 W data/seed/ leżą 2–3 pliki .md; złoty plik zawiera nazwę pola/ścieżki w akapicie o statusie skierowania — e7480bf

#### Ręczne

- [x] 1.3 Otwarcie złotego pliku: akapit da się wskazać jako cytat do pytania z PRD; zero danych pacjenta — e7480bf

### Faza 2: Schema, indeks, embeddingi

#### Automatyczne

- [x] 2.1 Test: dwukrotne indeksowanie tego samego hasha nie duplikuje wierszy documents — cd0d251
- [x] 2.2 Test: zmiana treści pliku zmienia hash i nadpisuje chunki (brak wiszących wierszy w chunks_vec) — cd0d251
- [x] 2.3 Skrypt indeksu kończy się kodem 0 na ścieżce z mockowanym embedderem — cd0d251

#### Ręczne

- [x] 2.4 Po opcjonalnym indeksie z kluczem API plik .data/retrieval.db istnieje i jest poza gitem — cd0d251

### Faza 3: Kontrakt search i read oraz awarie

#### Automatyczne

- [x] 3.1 Test: brak pliku DB → IndexNotReadyError — 290322d
- [x] 3.2 Test: pusta baza documents → IndexNotReadyError — 290322d
- [x] 3.3 Test: indeks jest, query bez sensu → pusta lista — 290322d
- [x] 3.4 Test: embedder rzuca → wyniki wyłącznie z FTS — 290322d
- [x] 3.5 Test: read złotego zakresu zgadza się z plikiem; zły basename → błąd odczytu — 290322d

#### Ręczne

- [x] 3.6 Smoke REPL: search na pytaniu z PRD zwraca source złotego pliku — 290322d

### Faza 4: Testy kontraktu na złotym pytaniu

#### Automatyczne

- [x] 4.1 uv run pytest tests/retrieval -q kończy się kodem 0 — 0743d26
- [x] 4.2 Test złoty: przecięcie zakresów niepuste; read tego zakresu zawiera kotwicę pola — 0743d26

#### Ręczne

- [x] 4.3 Autorka potwierdza, że asercja to pytanie z PRD, nie dowolne ≥1 trafienie — 0743d26
