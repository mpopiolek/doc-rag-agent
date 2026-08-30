# Pierwsza odpowiedź z cytatem — krótki plan

> Pełny plan: `context/changes/first-cited-answer/plan.md`

## Co i dlaczego

Analityk HIS ma z tokenem zadać potoczne pytanie z dyżuru i dostać **jedną kartę z 1–3 cytatami** oraz overlay źródła — nie listę podobnych trafień. To gwiazda przewodnia (S-01 / US-01): bez tej sesji dalszy HITL i eval mierzą zły produkt.

## Punkt wyjścia

F-01: FastAPI + query `?token=` i placeholder „Ekran pytania”. F-02: hybrid `search`/`read` z `Hit` (plik + zakres znaków); złote pytanie trafia w `procedura-status-skierowania.md`. Brak szablonów, LLM, karty i panelu. Lekcja `02_02_hybrid_rag` nie wchodzi do produktu jako pakiet.

## Pożądany stan końcowy

Ekran z „korpus seed gotowy” (albo osobno „niedostępny”), przycisk złotego pytania, pole+Enter, „Szukam w procedurach…”, karta z cytatami-hitami, krótka historia w karcie przeglądarki, klik cytatu → overlay z `<mark>`. Pole/ścieżka tylko z tekstu cytatów.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) |
| ------------------------------ | ----------------- | ----------------- |
| Zakres vs S-02 | Szczęśliwa ścieżka + minimalna odmowa przy 0 hitach | UI nie może instruować bez cytatu; pełna bramka zostaje w S-02 |
| Składanie odpowiedzi | Zawsze search, LLM tylko z hitów, cytaty = `Hit` | FR-007/008 da się egzekwować; lekcyjna pętla narzędzi gubi offsety |
| UI | Jinja2 + HTMX | Zgodne z tech-stack; bez SPA |
| Historia | Tylko DOM | Wspólny token nie może być kluczem sesji serwerowej |
| Panel | Overlay / dialog | Wystarczy do dowodu źródła; split to więcej layoutu |
| FR-008 | Skan prozy vs tekst cytatów | Prompt honor-system nie broni złego pola |
| Brak indeksu | Osobny stan, nie „nie wiem” | Kontrakt F-02: `IndexNotReadyError` ≠ `[]` |
| Testy HTTP | `create_app(completer=, db_path=, embedder=)` | Testy bez sieci; uvicorn dalej `create_app()` |
| Completer | Chat Completions (`/v1/chat/completions`), bez tools | Ten sam httpx + klucz co embeddingi; pętla narzędzi nie jest w S-01 |

## Zakres

**W zakresie:** ekran HTMX, POST pytania, karta 1–3, minimalna odmowa, stan indeksu, overlay + FR-008, README sesji.

**Poza zakresem:** S-02 w pełnej postaci, agent tools, Langfuse, eval 10–20, HITL, cookie, upload, Fly, import lekcji.

## Architektura / Podejście

Bramka query bez zmian. `web` serwuje szablony i woła `cited_answer` (search → max 3 hity → Completer → skan FR-008). HTMX: loading, partial karty, overlay. Token doklejany do każdego URL. Completer jak Embedder: protokół + mock.

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --------- | ---------------------- | ------------------------- |
| 1. Ekran HTMX | Formularz, status korpusu, token na hx-* | HTMX bez `?token=` = 401 |
| 2. Karta | Search + LLM + stany empty/index | Cytaty z modelu zamiast `Hit` |
| 3. Overlay + FR-008 | Podświetlenie i twardy skan pól | Zły offset / `<mark>` na bajtach |

**Wymagania wstępne:** F-01 i F-02 zrobione; lokalny indeks do ręcznego smoke; `OPENAI_API_KEY` tylko do ręcznego Completera (testy mockują).
**Szacowany wysiłek:** ~3 sesje w 3 fazach.

## Otwarte ryzyka i założenia

- Mock Completer nie dowodzi jakości prozy na prawdziwym modelu — tylko kontrakt karty i cytatów.
- Wykrywanie `ADM.` i ` -> ` jest heurystyką wystarczającą dla seedu HIS; nie jest parserem HIS.
- Timeout/limit kroków agenta nie dotyczy tej zmiany (brak pętli narzędzi).

## Kryteria sukcesu (podsumowanie)

- Złote pytanie kończy się kartą z cytatem złotego pliku i overlayem z tym samym akapitem.
- Bez cytatu (0 hitów albo złamane FR-008) nie ma instrukcji „co kliknąć”.
- Brak indeksu wygląda inaczej niż „nie wiem”.
