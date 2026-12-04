---
project: doc-rag-agent
version: 1
status: draft
created: 2026-08-24
updated: 2026-12-04
prd_version: 1
main_goal: market-feedback
top_blocker: skills
---

# Mapa drogowa: doc-rag-agent

> Wygenerowano z `context/foundation/prd.md` (v1) + automatycznie zbadana baza kodu.
> Edytuj na miejscu; archiwizuj po zastąpieniu.
> Fragmenty poniżej są wymienione w kolejności zależności. Tabela "W skrócie" to indeks.

## Podsumowanie wizji

Analityk HIS musi pod presją dyżuru odpowiedzieć klinice z wiążącej procedury, nie z pamięci. Pytanie jest potoczne, a w dokumentach są kody, pola i skróty - sama lista podobnych trafień nie rozstrzyga, czy wolno w ogóle powiedzieć, co kliknąć. v1 to PoC na fałszywym korpusie seed (bez danych pacjenta): jedna sesja ma pokazać kartę z cytatem pliku albo odmowę, nie wdrożenie szpitalne.

## Gwiazda przewodnia

**S-01: Analityk zadaje pytanie z dyżuru i widzi kartę z 1-3 cytatami oraz otwarty fragment źródła** - to najwcześniejszy kompletny przepływ, który sprawdza hipotezę produktu (potoczne pytanie wraca z wiążącym akapitem, nie z listą trafień), zgodnie z celem sekwencjonowania: sygnał z pierwszej sesji.

> Gwiazda przewodnia to tutaj najmniejszy, kompletny fragment, którego dostarczenie pokazałoby, że produkt w ogóle działa - umieszczony tak wcześnie, jak pozwalają na to warunki wstępne, bo reszta ma znaczenie tylko wtedy, gdy ta sesja się broni.

## W skrócie

| ID | Change ID | Wynik (użytkownik może …) | Warunki wstępne | Odniesienia do PRD | Status |
|---|---|---|---|---|---|
| F-01 | minimal-token-gate | (fundament) wejście na ekran pytania na localhost wymaga ważnego tokenu | — | FR-001 | done |
| F-02 | seed-retrieval-contract | (fundament) korpus seed jest zaindeksowany; wyszukiwanie zwraca plik i zakres fragmentu | — | FR-002 | done |
| S-01 | first-cited-answer | zadać pytanie z dyżuru i zobaczyć kartę z 1-3 cytatami oraz otwarty fragment źródła | F-01, F-02 | US-01, FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008 | done |
| S-02 | cite-or-refuse | dostać odmowę „nie wiem” zamiast rady, gdy nie ma cytatu z pliku | S-01 | FR-009 | done |
| S-03 | hitl-note-flag | poprosić o notatkę albo flagę do przeglądu i zatwierdzić albo odrzucić akcję | S-01 | FR-012 | done |
| S-04 | offline-eval-trace | uruchomić offline eval 10-20 pytań i zobaczyć ślad żądania ze spanami narzędzi | S-01 | FR-010, FR-011 | done |

## Strumienie

Pomoc nawigacyjna - grupuje elementy, które dzielą łańcuch warunków wstępnych. Kanoniczna kolejność nadal znajduje się w grafie zależności poniżej; ta tabela to proponowana kolejność czytania w równoległych ścieżkach.

| Strumień | Temat | Łańcuch | Uwaga |
|---|---|---|---|
| A | Indeks i sesja cytatu | `F-02` → `S-01` → `S-02` / `S-03` / `S-04` równolegle | Sygnał z pierwszej sesji: najpierw retrieval i karta, potem odmowa, HITL i eval. |
| B | Wejście tokenem | `F-01` | Dołącza do strumienia A w `S-01`. |

## Baza

Co już jest na miejscu w bazie kodu na dzień `2026-08-24` (automatycznie zbadane + potwierdzone przez użytkownika).
Fundamenty poniżej zakładają, że te elementy są obecne i NIE tworzą ich ponownie.

- **Frontend:** nieobecny - brak szablonów i ekranu pytania; `src/ai_portfolio/__init__.py` to stub
- **Backend / API:** nieobecny - zależność serwera w `pyproject.toml`, zero tras i punktu wejścia HTTP
- **Dane:** nieobecny - brak indeksu i seedu w produkcie (warstwa wyszukiwania jest tylko w kopii referencyjnej, nie w aplikacji)
- **Uwierzytelnianie:** nieobecny - brak weryfikacji tokenu w kodzie
- **Wdrożenie / infrastruktura:** nieobecny - cel hostingu zapisany w `tech-stack.md`, brak pipeline i kontenera w repo
- **Obserwowalność:** nieobecny - ślad żądania jest w notatkach kształtu, nie w zależnościach ani kodzie

## Fundamenty

### F-01: Minimalna bramka tokenu na localhost

- **Wynik:** (fundament) otwarcie ekranu pytania na localhost wymaga ważnego tokenu; bez konta, bez hasła, bez ról.
- **Change ID:** minimal-token-gate
- **Odniesienia do PRD:** FR-001, Access Control
- **Odblokowuje:** S-01
- **Warunki wstępne:** —
- **Równolegle z:** F-02
- **Blokady:** —
- **Niewiadome:** —
- **Ryzyko:** Bez tej umowy pierwsza sesja zostaje otwartym PoC na korpusie; to nie jest pełny system tożsamości - tylko sprawdzenie sekretu przed ekranem pytania.
- **Status:** done

### F-02: Kontrakt indeksu korpusu seed

- **Wynik:** (fundament) fałszywe procedury HIS (bez danych pacjenta) są zaindeksowane tak, że wyszukiwanie zwraca plik i zakres fragmentu; karta odpowiedzi i panel źródła nadal powstają w S-01.
- **Change ID:** seed-retrieval-contract
- **Odniesienia do PRD:** FR-002
- **Odblokowuje:** S-01
- **Warunki wstępne:** —
- **Równolegle z:** F-01
- **Blokady:** —
- **Niewiadome:**
  - Jakie konkretne pliki seed (treść fałszywych procedur) wchodzą do pierwszej sesji? - Właściciel: użytkownik. Blokuje: nie.
- **Ryzyko:** To jest inwestycja w dane, bo hipoteza US-01 stoi na trafieniu w wiążący akapit; fundament kończy się na kontrakcie „plik + zakres”, nie na ukończonej warstwie przechowywania.
- **Status:** done

## Fragmenty

### S-01: Pierwsza odpowiedź z cytatem i źródłem

- **Wynik:** użytkownik może z tokenem zobaczyć, że korpus seed jest gotowy (bez liczby dokumentów), wysłać jedno pytanie z dyżuru (przycisk albo pole + Enter), zobaczyć stan „Szukam w procedurach…”, dostać jedną kartę z 1-3 cytatami i krótką historią sesji, a po kliknięciu cytatu otworzyć panel z tym samym tekstem, podświetlonym akapitem i nagłówkiem pliku; nazwa pola lub ścieżka tylko wtedy, gdy jest w cytowanym fragmencie.
- **Change ID:** first-cited-answer
- **Odniesienia do PRD:** US-01, FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008
- **Warunki wstępne:** F-01, F-02
- **Równolegle z:** —
- **Blokady:** —
- **Niewiadome:** —
- **Ryzyko:** Umieszczone tuż po fundamentach, bo to gwiazda przewodnia - jeśli retrieval pudłuje albo karta instruuje poza cytatem, dalszy HITL i eval mierzą zły produkt.
- **Status:** done

### S-02: Odmowa bez cytatu z pliku

- **Wynik:** użytkownik może dostać odmowę („nie wiem”) zamiast rady, gdy nie ma cytatu z pliku.
- **Change ID:** cite-or-refuse
- **Odniesienia do PRD:** FR-009
- **Warunki wstępne:** S-01
- **Równolegle z:** S-03, S-04
- **Blokady:** —
- **Niewiadome:** —
- **Ryzyko:** Osobna ścieżka od US-01, żeby bramka tak/nie nie zginęła w szczęśliwej ścieżce cytatu; zależy od tej samej pętli pytania co S-01.
- **Status:** done

### S-03: Notatka albo flaga z zatwierdzeniem

- **Wynik:** użytkownik może poprosić o zapis notatki albo flagę do przeglądu i zatwierdzić albo odrzucić tę akcję.
- **Change ID:** hitl-note-flag
- **Odniesienia do PRD:** FR-012
- **Warunki wstępne:** S-01
- **Równolegle z:** S-02, S-04
- **Blokady:** —
- **Niewiadome:** —
- **Ryzyko:** Po sesji cytatu, nie w niej: US-01 kończy się na „tak, to ten fragment”; bez tego fragmentu portfolio zostaje samym wyszukiwaniem z cytatem.
- **Status:** done

### S-04: Offline eval i ślad żądania

- **Wynik:** autorka może uruchomić offline eval na 10-20 pytaniach (cytat obowiązkowy, brak zmyślonego faktu, użycie wyszukiwania zamiast zgadywania) i zobaczyć ślad żądania ze spanami narzędzi.
- **Change ID:** offline-eval-trace
- **Odniesienia do PRD:** FR-010, FR-011
- **Warunki wstępne:** S-01
- **Równolegle z:** S-02, S-03
- **Blokady:** —
- **Niewiadome:** —
- **Ryzyko:** Ślad wchodzi tu, bo pierwsza sesja klikalna nie ma ekranu śladu; bez evalu zdanie o jakości retrieval nie ma dowodu. Nie buduje pełnej obserwowalności z wyprzedzeniem.
- **Status:** done

## Przekazanie do backlogu

| ID mapy drogowej | Change ID | Sugerowany tytuł zadania | Gotowe do `/10x-plan` | Uwagi |
|---|---|---|---|---|
| F-01 | minimal-token-gate | Bramka tokenu na localhost przed ekranem pytania | yes | Równolegle z F-02 |
| F-02 | seed-retrieval-contract | Indeks korpusu seed: plik + zakres fragmentu | yes | Odblokowuje gwiazdę przewodnią S-01 |
| S-01 | first-cited-answer | Pytanie z dyżuru → karta z cytatami → panel źródła | no | Po F-01 i F-02 |
| S-02 | cite-or-refuse | Odmowa „nie wiem” gdy brak cytatu z pliku | no | Po S-01; równolegle z S-03 i S-04 |
| S-03 | hitl-note-flag | Notatka/flaga do przeglądu z zatwierdzeniem | no | Po S-01 |
| S-04 | offline-eval-trace | Offline eval 10-20 pytań i ślad narzędzi | no | Po S-01 |

## Otwarte pytania dotyczące mapy drogowej

1. **Jaki jest rząd wielkości qps?** — Właściciel: użytkownik. Blokuje: żadnego fragmentu (`target_scale.users` = small jest zapisane; brakuje `qps`).
2. **Jaki jest rząd wielkości wolumenu danych?** — Właściciel: użytkownik. Blokuje: żadnego fragmentu (brakuje `target_scale.data_volume`).

## Zaparkowane

- **Lista wielu podobnych trafień jako wynik** — Dlaczego zaparkowane: §Non-Goals PRD (wyszukiwarka, nie bramka tak/nie plus wiążący akapit).
- **Lekarz, pielęgniarka albo rejestracja jako użytkownik produktu; diagnoza** — Dlaczego zaparkowane: §Non-Goals PRD (aktor to analityk HIS).
- **MCP, multi-agent, mail na oddział** — Dlaczego zaparkowane: §Non-Goals PRD (świadome wycięcie z FR).
- **Wgrywanie własnych plików (FR-013)** — Dlaczego zaparkowane: nice-to-have; v1 = korpus seed napisany przez autorkę.
- **Demo poza localhost (FR-014)** — Dlaczego zaparkowane: nice-to-have; pierwsza sesja klikalna jest na localhost. Cel hostingu z `tech-stack.md` czeka, aż ta powierzchnia wróci do zakresu.

## Zrobione

- **F-01: (fundament) otwarcie ekranu pytania na localhost wymaga ważnego tokenu; bez konta, bez hasła, bez ról.** — Zarchiwizowano 2026-08-27 → `context/archive/2026-08-25-minimal-token-gate/`. Lekcja: —.
- **F-02: (fundament) fałszywe procedury HIS (bez danych pacjenta) są zaindeksowane tak, że wyszukiwanie zwraca plik i zakres fragmentu; karta odpowiedzi i panel źródła nadal powstają w S-01.** — Zarchiwizowano 2026-08-25 → `context/archive/2026-08-24-seed-retrieval-contract/`. Lekcja: —.
- **S-01: użytkownik może z tokenem zobaczyć, że korpus seed jest gotowy (bez liczby dokumentów), wysłać jedno pytanie z dyżuru (przycisk albo pole + Enter), zobaczyć stan „Szukam w procedurach…”, dostać jedną kartę z 1-3 cytatami i krótką historią sesji, a po kliknięciu cytatu otworzyć panel z tym samym tekstem, podświetlonym akapitem i nagłówkiem pliku; nazwa pola lub ścieżka tylko wtedy, gdy jest w cytowanym fragmencie.** — Zarchiwizowano 2026-09-01 → `context/archive/2026-08-27-first-cited-answer/`. Lekcja: —.
- **S-02: użytkownik może dostać odmowę („nie wiem”) zamiast rady, gdy nie ma cytatu z pliku.** — Zarchiwizowano 2026-09-06 → `context/archive/2026-09-04-cite-or-refuse/`. Lekcja: —.
- **S-03: użytkownik może poprosić o zapis notatki albo flagę do przeglądu i zatwierdzić albo odrzucić tę akcję.** — Zarchiwizowano 2026-09-09 → `context/archive/2026-09-06-hitl-note-flag/`. Lekcja: —.
- **S-04: autorka może uruchomić offline eval na 10-20 pytaniach (cytat obowiązkowy, brak zmyślonego faktu, użycie wyszukiwania zamiast zgadywania) i zobaczyć ślad żądania ze spanami narzędzi.** — Zarchiwizowano 2026-12-04 → `context/archive/2026-09-09-offline-eval-trace/`. Lekcja: —.
