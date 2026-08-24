# Kontrakt indeksu korpusu seed — krótki plan

> Pełny plan: `context/changes/seed-retrieval-contract/plan.md`

## Co i dlaczego

Analityk HIS ma dostać wiążący akapit procedury, nie listę podobnych trafień. Ten fundament indeksuje fałszywy korpus seed tak, żeby wyszukiwanie zwracało **plik i zakres znakowy fragmentu** — warunek S-01 (karta i podświetlenie) oraz hipotezy US-01.

## Punkt wyjścia

Aplikacja to stub FastAPI bez retrievalu. Działający hybrid (FTS + sqlite-vec + RRF) jest tylko w kopii lekcji `02_02_hybrid_rag`, która **nie zwraca zakresu** (tylko plik + sekcja + treść).

## Pożądany stan końcowy

Po indeksie polecenie/biblioteka: pytanie z PRD o status skierowania trafia w procedurę seed; zakres nachodzi na akapit z nazwą pola; `read` wycina ten sam tekst z dysku. Ekranu i karty nadal nie ma.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) | Źródło |
| --- | --- | --- | --- |
| Zakres F-02 | Biblioteka + indeks + search/read, bez HTTP/UI | Karta i token są S-01 / F-01 | Plan |
| Zakres fragmentu | Plik + offset znaków + treść | Sekcja z lekcji nie wystarczy do podświetlenia | Plan |
| Retrieval | Hybrid teraz (FTS + embed + RRF) | Potoczne pytanie vs kody/pola; wzorzec z kształtu | Plan / kształt |
| Seed | 2–3 procedury, w tym ścieżka skierowania | Dowód kontraktu bez redagowania całego HIS | Plan |
| Powierzchnia | `search` i `read` z dysku | Pętla search → read z notatek kształtu | Plan |
| Awarie | `[]` / `IndexNotReadyError` / FTS gdy padnie embed | S-01 odróżni „nie wiem” od „brak indeksu” | Plan |
| Testy | Kontrakt na fixture, embed mockowany | CI bez sieci; offsety da się zepsuć bez testu | Plan |
| Sukces | Złote pytanie + przecięcie z akapitem, bez liczby dokumentów | FR-002 UI zostaje w S-01; tu broni się trafienie | Plan |

## Zakres

**W zakresie:** seed markdown, chunker z offsetami, SQLite FTS5+vec, indexer, `search`/`read`, pytest złotego pytania.

**Poza zakresem:** UI, token, karta 1–3, odmowa produktowa, upload, Langfuse, eval 10–20, import `02_02_hybrid_rag` jako pakietu.

## Architektura / Podejście

`data/seed/*.md` → chunker (okna w oryginalnych znakach) → SQLite (hash skip) → FTS5 + wektory. `search(query)` używa tego samego stringa do BM25 i embed, scala RRF, zwraca do 5 `Hit`. `read` tnie plik na dysku. Embedder jest wstrzykiwany (mock w testach, HTTP w indeksie deweloperskim).

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --- | --- | --- |
| 1. Seed + offsety | Korpus HIS + niezmiennik `content == text[start:end]` | `find()` przy overlapie da zły zakres |
| 2. Schema i indeks | DB + CLI indeksu + sqlite-vec | load_extension / brak klucza API na Windows |
| 3. Search i read | Kontrakt awarii i odczytu | Pomieszanie pustej listy z brakiem indeksu |
| 4. Złoty test | pytest bez sieci na pytaniu z PRD | Mock embed nie dowodzi jakości prawdziwego hybrid |

**Wymagania wstępne:** Python 3.13, uv; do ręcznego indeksu z wektorami — klucz embed (testy go nie wymagają).
**Szacowany wysiłek:** ~2–3 sesje w 4 fazach.

## Otwarte ryzyka i założenia

- sqlite-vec na CPython 3.13 / Windows zachowuje się jak w lekcji.
- 2–3 pliki wystarczą do złotego pytania; dataset eval (S-04) poszerzy korpus później.
- Ten sam string zapytania na FTS i semantyka wystarczy v1 (lekcja rozdzielała `keywords` / `semantic`).

## Kryteria sukcesu (podsumowanie)

- Pytanie z PRD zwraca złoty plik, a zakres hit przecina akapit z kotwicą pola.
- `read` tego zakresu zgadza się z plikiem na dysku.
- Brak indeksu jest błędem, brak trafienia pustą listą, pad embed nie kasuje FTS.
