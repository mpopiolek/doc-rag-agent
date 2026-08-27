# Minimalna bramka tokenu — plan implementacji

## Przegląd

Pierwsza powierzchnia HTTP produktu: analityk otwiera ekran pytania na localhost tylko z `?token=` zgodnym z sekretem w środowisku. Bez kont, ról, cookie i retrieval — to fundament F-01 (FR-001), żeby PoC nie został otwarty po `uvicorn`.

## Analiza stanu obecnego

`fastapi` i `uvicorn` są w `pyproject.toml`, ale `ai_portfolio:main` tylko drukuje hello. Nie ma ASGI `app`, middleware, szablonów ani testów HTTP. Retrieval (`src/ai_portfolio/retrieval/`) jest ukończonym F-02 i **nie** jest zależnością tej zmiany — styka się z bramką dopiero w S-01. Sekret bramki nie istnieje; istniejące env to `AI_PORTFOLIO_DB`, `AI_PORTFOLIO_SEED_DIR`, `OPENAI_API_KEY`. Root `README.md` jest pusty. FR-014 (demo poza localhost) jest zaparkowane.

## Pożądany stan końcowy

`uv run uvicorn` serwuje aplikację, w której **każda** trasa wymaga query `token`. Bez parametru, ze złym tokenem albo gdy `AI_PORTFOLIO_TOKEN` jest puste — ten sam **401** i krótki tekst, bez wycieku, czy sekret jest ustawiony. Z poprawnym tokenem `GET /` zwraca HTML-placeholder ekranu pytania (bez pola, RAG, liczby dokumentów). README pokazuje komendę i przykładowy URL. Testy ASGI w pytest przechodzą bez sieci.

### Kluczowe odkrycia:

- Brak HTTP w produkcie: `src/ai_portfolio/__init__.py` (hello stub); FastAPI tylko jako zależność (`pyproject.toml`).
- Wzorzec sekretów F-02: odczyt `os.environ` w miejscu użycia, nie wspólna klasa Settings (`src/ai_portfolio/index.py`, `retrieval/embeddings.py`).
- Testy dziś: `tests/retrieval/` + pytest, bez `TestClient` (`pyproject.toml` grupa `dev`).
- PRD Access Control: token (link/klucz), płaski model, także localhost (`context/foundation/prd.md` FR-001 i §Access Control).
- F-02 jawnie wyciął HTTP i bramkę (`context/archive/2026-08-24-seed-retrieval-contract/plan.md`).

## Czego NIE robimy

- Konta, hasła, role, OAuth, cookie / sesja po pierwszym `?token=`.
- Retrieval, indeks, karta cytatu, pole pytania, Enter, historia sesji (S-01).
- FR-014, `/health` bez tokenu, otwarte `/static`, Fly secrets, CI deploy.
- Import `02_02_hybrid_rag`.
- Zamiana console script `ai-portfolio` (zostaje hello, aż inna zmiana go nadpisze).
- Logowanie wartości tokenu albo pełnego query string z `token=`.

## Podejście do implementacji

Fabryka FastAPI w `src/ai_portfolio/web/` (obok retrieval, bez importu retrieval). Middleware na całej aplikacji: odczyt `token` z query, porównanie z `AI_PORTFOLIO_TOKEN` przez `hmac.compare_digest` na bajtach tej samej długości (gdy długości różne — 401, bez wyjątku). Sekret czytany **przy żądaniu**, nie przy imporcie modułu, żeby testy mogły ustawiać env. Moduł eksportuje `app` pod uvicorn. Placeholder to jeden `GET /` z `HTMLResponse`. Dokumentacja startu w root README + `.env.example`; `.env` w `.gitignore`.

## Krytyczne szczegóły implementacji

**Czas i cykl życia.** `AI_PORTFOLIO_TOKEN` musi być czytany w middleware przy każdym żądaniu. Cache przy `create_app()` albo przy imporcie psuje test „sekret nieustawiony” i fail-closed po starcie bez env.

**Ten sam 401.** Brak query, zły token i pusty/brakujący sekret dają ten sam status i ten sam krótki body. 503 przy braku env wyciekałby „serwer źle skonfigurowany”.

**Query.** Nazwa parametru: `token`. Inne parametry nie omijają bramki. Body/header nie są akceptowane w tej zmianie (świadomie tylko link `?token=`).

## Faza 1: Bramka i kontrakt HTTP

### Przegląd

Powstaje ASGI app z middleware: bez ważnego tokenu nic nie przechodzi; z ważnym tokenem żądanie dochodzi do handlera.

### Wymagane zmiany:

#### 1. Pakiet web i weryfikacja tokenu

**Plik**: `src/ai_portfolio/web/app.py` (oraz mały helper w tym pakiecie, np. `gate.py`, jeśli porównanie zasługuje na osobny moduł)

**Cel**: Dać uvicornowi obiekt `app` i jeden niezmiennik: chronione są wszystkie trasy. Helper nie importuje retrieval.

**Kontrakt**: `create_app() -> FastAPI`; atrybut modułu `app` dla `uvicorn ai_portfolio.web.app:app`. Env: `AI_PORTFOLIO_TOKEN`. Query: `token`. Porównanie stałoczasowe; brak logowania sekretu. 401 + krótki tekst (np. „Unauthorized”) we wszystkich trzech fail-closed przypadkach.

#### 2. Testy HTTP bramki

**Plik**: `tests/web/test_token_gate.py`

**Cel**: Zamrozić FR-001 na granicy HTTP bez przeglądarki i bez sieci.

**Kontrakt**: In-process ASGI (`fastapi.testclient.TestClient` / httpx ASGI). Fixtures ustawiają env w teście. Przypadki: brak `token`, zły `token`, pusty env, poprawny `token` → 200 na placeholderze albo na tymczasowej trasie fazy 1, jeśli HTML jeszcze nie istnieje. Żaden test nie woła OpenAI ani SQLite retrieval.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `uv run pytest tests/web/test_token_gate.py -q` kończy się kodem 0.
- Asercje: 401 bez query, 401 zły token, 401 gdy `AI_PORTFOLIO_TOKEN` puste, 200 gdy query zgadza się z env.
- Moduły pod `src/ai_portfolio/web/` nie importują `ai_portfolio.retrieval`.

#### Weryfikacja ręczna:

- Autorka nie musi otwierać przeglądarki w tej fazie (kontrakt jest w pytest). Jeśli odpali uvicorn lokalnie, `curl` bez `?token=` zwraca 401.

---

## Faza 2: Placeholder ekranu pytania

### Przegląd

Jedyna widoczna trasa: `GET /` za bramką oddaje HTML, który da się rozpoznać jako przyszły ekran pytania, bez obietnicy kompletności HIS i bez formularza RAG.

### Wymagane zmiany:

#### 1. Chroniony HTML na `/`

**Plik**: `src/ai_portfolio/web/app.py` (handler `GET /`; szablon inline albo `templates/` tylko jeśli nie rozdmucha zakresu)

**Cel**: Spełnić FR-001 „otworzyć ekran pytania” jako placeholder, żeby S-01 doklejał treść, a nie wymyślał bramki.

**Kontrakt**: `Content-Type` HTML. Treść zawiera stabilny znacznik (np. nagłówek „Ekran pytania”) i **nie** zawiera liczby dokumentów, pola textarea pytania, przycisku wysyłki ani cytatów. Nadal 401 bez ważnego tokenu. Brak innych publicznych tras.

#### 2. Asercja treści w teście

**Plik**: `tests/web/test_token_gate.py` (rozszerzenie)

**Cel**: Placeholder nie zginie przy refaktorze S-01 i nie zamieni się w JSON.

**Kontrakt**: Przy ważnym tokenie body zawiera ustalony znacznik; `content-type` zaczyna się od `text/html`.

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- Test 200 + HTML + znacznik placeholderu przechodzi.
- Test 401 bez tokenu nadal przechodzi dla `GET /`.

#### Weryfikacja ręczna:

- Opcjonalnie: w przeglądarce `http://127.0.0.1:8000/?token=…` pokazuje placeholder; ten sam host bez query — 401, nie ekran.

---

## Faza 3: Uruchomienie (README i env)

### Przegląd

Da się odpalić PoC z dokumentacji bez wkładania sekretu do gita.

### Wymagane zmiany:

#### 1. Instrukcja startu

**Plik**: `README.md`

**Cel**: Jedna ścieżka: ustaw env, uvicorn, otwórz URL z `?token=`. Zaznaczyć, że to PoC, nie produkcja HIS (zgodnie z guardrail PRD).

**Kontrakt**: Komenda w stylu `uv run uvicorn ai_portfolio.web.app:app --host 127.0.0.1 --port 8000`. Nazwa zmiennej `AI_PORTFOLIO_TOKEN`. Przykład URL z placeholderem sekretu, nie prawdziwą wartością. Nie opisywać retrieval jako części tej bramki poza jednym zdaniem „indeks jest osobno (F-02)”.

#### 2. Szablon env i gitignore

**Pliki**: `.env.example`, `.gitignore`

**Cel**: Sekret żyje lokalnie; przykład w repo nie jest prawdziwym tokenem.

**Kontrakt**: `.env.example` zawiera `AI_PORTFOLIO_TOKEN=` (puste lub oczywisty placeholder). `.gitignore` zawiera `.env`. Aplikacja **nie** musi ładować dotenv w tej zmianie — wystarczy env w shellu / uvicorn; dokumentuj to w README (unikać nowej zależności tylko po to).

### Kryteria sukcesu:

#### Weryfikacja automatyczna:

- `.env` jest w `.gitignore`.
- `.env.example` istnieje i nie zawiera wartości wyglądającej na produkcyjny sekret.
- README zawiera `uvicorn` i `AI_PORTFOLIO_TOKEN`.

#### Weryfikacja ręczna:

- Autorka odpalając według README (nowy terminal, export tokenu) widzi placeholder przy poprawnym query i 401 bez niego.

---

## Strategia testowania

### Testy jednostkowe:

- Porównanie tokenu: zgodny, niezgodny, puste env, brak query (mogą być w tym samym pliku co TestClient).
- Brak wycieku: body 401 nie zawiera wartości sekretu ani fragmentu poprawnego tokenu.

### Testy integracyjne:

- Pełna pętla ASGI: middleware + `GET /` (faza 2).
- Brak sieci, brak SQLite retrieval, brak OpenAI.

### Kroki testowania ręcznego:

1. `uv run pytest tests/web -q`
2. Export `AI_PORTFOLIO_TOKEN`, uvicorn jak w README.
3. Przeglądarka lub curl: z tokenem — HTML placeholder; bez — 401.

## Uwagi dotyczące wydajności

Brak budżetu. Porównanie jednego sekretu na żądanie. Nie cache’ować sekretu w sposób, który psuje odczyt env.

## Uwagi dotyczące migracji

Brak danych użytkowników. Istniejący CLI indeksu bez zmian. Console script hello bez zmian.

## Referencje

- PRD FR-001 i Access Control: `context/foundation/prd.md`
- Mapa: F-01 `minimal-token-gate` w `context/foundation/roadmap.md`
- Wzorzec env/testów: `context/archive/2026-08-24-seed-retrieval-contract/plan.md`
- Bootstrap FastAPI bez `main.py`: `context/changes/bootstrap-verification/verification.md`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Faza 1: Bramka i kontrakt HTTP

#### Automatyczne

- [x] 1.1 `uv run pytest tests/web/test_token_gate.py -q` kończy się kodem 0 — 9ae0eb1
- [x] 1.2 Asercje 401 (brak query, zły token, puste env) i 200 (zgodny token) — 9ae0eb1
- [x] 1.3 `src/ai_portfolio/web/` nie importuje `ai_portfolio.retrieval` — 9ae0eb1

#### Ręczne

- [x] 1.4 Opcjonalny curl bez `?token=` na lokalnym uvicorn zwraca 401 — 9ae0eb1

### Faza 2: Placeholder ekranu pytania

#### Automatyczne

- [x] 2.1 Test 200: HTML i znacznik placeholderu — 63b4be0
- [x] 2.2 Test 401 dla `GET /` bez tokenu — 63b4be0

#### Ręczne

- [x] 2.3 W przeglądarce z `?token=` widać placeholder; bez query — 401 — 63b4be0

### Faza 3: Uruchomienie (README i env)

#### Automatyczne

- [x] 3.1 `.env` w `.gitignore`; `.env.example` bez prawdziwego sekretu — 1de67b9
- [x] 3.2 README zawiera uvicorn i `AI_PORTFOLIO_TOKEN` — 1de67b9

#### Ręczne

- [x] 3.3 Start według README: placeholder z tokenem, 401 bez tokenu — 1de67b9
