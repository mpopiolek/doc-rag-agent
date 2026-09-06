# Cite or refuse — krótki plan

> Pełny plan: `context/changes/cite-or-refuse/plan.md`
> Badania: `context/changes/cite-or-refuse/research.md`

## Co i dlaczego

Analityk ma dostać odmowę „nie wiem” **zamiast rady**, gdy nie ma cytatu z pliku (FR-009). S-01 zostawił goły akapit i minimalną bramkę 0 hitów / FR-008; ta zmiana robi z odmowy **pierwszą klasę tej samej pętli pytania**, żeby bramka tak/nie nie zginęła obok karty cytatu.

## Punkt wyjścia

`kind="empty"` już istnieje i mapuje się na `refuse.html` (`<p>nie wiem</p>`). Cytat to `<article class="answer-card">`. Retrieval i FR-008 nie są problemem do przebudowy — problemem jest produktowy chrome i kontrakt testów HTML.

## Pożądany stan końcowy

Po „Szukam…” w `#answer` jest albo karta cytatu, albo karta odmowy o tym samym chrome, bez cytatów i bez instrukcji. Historia sesji nadal zbiera niepuste pytania, w tym odmowy.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) | Źródło |
| --- | --- | --- | --- |
| Definicja cytatu | `Hit` (plik + zakres), nie cytat w prozie | Łańcuch FR-006 → FR-007 → FR-009 | Badania |
| Retrieval / RRF | Bez cutoffu i bez score na `Hit` | Kalibracja to S-04 | Badania |
| Kind | Zostaje `empty` = FR-009 | Nie mieszać z indeksem / Completerem | Badania |
| Chrome karty | `article.answer-card`, „nie wiem”, zero listy cytatów | Jedna karta w slocie US-01 | Plan |
| Historia sesji | Dopisuj każde niepuste pytanie, także odmowę | Ta sama pętla; JS już tak działa | Plan |
| FR-008 | Bez nowych wzorców | Cienki S-02; NLU zabije parafrazę | Plan |
| Inne stany | Gołe `<p>` (pusty formularz, indeks, Completer) | Nie udawać wyniku pytania | Plan |
| Testy | Pytest HTML + ręczna historia; bez Playwright | Brak e2e w repo; JS nie ma harnessu | Plan |

## Zakres

**W zakresie:** karta odmowy; kontrakt pytest; ręczne potwierdzenie historii.

**Poza zakresem:** próg podobieństwa, eval 10–20, HITL, rozszerzenie regexów HIS, NLU, nowy kind.

## Architektura / Podejście

Bez zmian w `answer_question`. `POST /ask` nadal wybiera `refuse.html` dla `empty`. Szablon dostaje ten sam `article.answer-card` co cytat, z innym `data-answer-kind` i bez pętli hitów. Testy `TestClient` asertują HTML; historia zostaje w JS.

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --- | --- | --- |
| 1. Karta odmowy | `refuse.html` jako karta wyniku | Pomylenie z cytatem albo z błędem infrastruktury |
| 2. Kontrakt testów | Pytest HTML + ręczna historia | Regresja do gołego `<p>`; JS historii bez CI |

**Wymagania wstępne:** S-01 done (karta cytatu, stub odmowy, token, indeks seed).
**Szacowany wysiłek:** ~1 sesja w 2 fazach.

## Otwarte ryzyka i założenia

- „Kliknij Status” bez `ADM.` / ` -> ` nadal może wyjść na karcie **z hitami** — świadomie poza S-02.
- Słabe FTS może cytować sąsiedni plik — poza S-02 (S-04 / retrieval).
- Historia sesji nie ma testu automatycznego; regresja JS wymaga oka.

## Kryteria sukcesu (podsumowanie)

- Nonsens i zmyślone pole → karta „nie wiem”, zero cytatów, zero rady.
- Cytat i awarie (indeks, Completer, pusty formularz) zostają wizualnie i znacznikowo rozdzielone.
- Pytanie z odmową widać na liście sesji obok późniejszego cytatu.
