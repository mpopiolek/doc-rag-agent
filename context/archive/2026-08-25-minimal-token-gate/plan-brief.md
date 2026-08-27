# Minimalna bramka tokenu — krótki plan

> Pełny plan: `context/changes/minimal-token-gate/plan.md`

## Co i dlaczego

Analityk ma wejść na ekran pytania na localhost tylko z ważnym tokenem (FR-001). Bez tej umowy `uvicorn` zostawia PoC otwarty na korpusie. To nie jest IdP — jeden wspólny sekret, płaski dostęp.

## Punkt wyjścia

FastAPI jest zainstalowany, ale nie ma aplikacji HTTP ani auth w kodzie. Retrieval (F-02) działa jako biblioteka i zostaje nietknięte. README jest pusty.

## Pożądany stan końcowy

Adres z `?token=` pokazuje HTML-placeholder ekranu pytania. Ten sam host bez tokenu, ze złym tokenem albo bez ustawionego sekretu — 401. Da się to odpalić z README.

## Kluczowe podjęte decyzje

| Decyzja | Wybór | Dlaczego (1 zdanie) |
| ------------------------------ | ----------------- | ----------------- |
| Transport | query `?token=` | PRD mówi „link”; zero cookie/kont |
| Chroniony zasób | HTML placeholder na `GET /` | FR-001 to ekran; RAG należy do S-01 |
| Odmowa | ten sam 401 + krótki tekst | Testowalny kontrakt, bez wycieku konfiguracji |
| Brak env | fail-closed (też 401) | Nie uczyć otwartego localhost |
| Trasy publiczne | żadne | Jeden niezmiennik; `/health` później przy ops/FR-014 |
| Testy | pytest + TestClient ASGI | Jak F-02: bez sieci |
| Start | README + uvicorn, nie nowy CLI | Console script hello zostaje |

## Zakres

**W zakresie:** FastAPI `app`, middleware, placeholder `/`, testy `tests/web/`, README, `.env.example`, `.gitignore` dla `.env`.

**Poza zakresem:** retrieval, karta cytatu, cookie, role, FR-014, `/health`, dotenv jako zależność, zmiana `ai-portfolio` CLI.

## Architektura / Podejście

Pakiet `src/ai_portfolio/web/`: sekret `AI_PORTFOLIO_TOKEN` czytany przy żądaniu, porównanie `hmac.compare_digest`, query tylko `token`. Uvicorn: `ai_portfolio.web.app:app`. S-01 podłączy retrieval za tą samą bramką.

## Fazy w skrócie

| Faza | Co dostarcza | Kluczowe ryzyko |
| --------- | ---------------------- | ------------------------- |
| 1. Bramka HTTP | 401/200 na ASGI | Odczyt env przy imporcie psuje testy i fail-closed |
| 2. Placeholder | HTML na `GET /` | Zbyt dużo UI (formularz RAG) albo JSON zamiast ekranu |
| 3. README | Start bez sekretu w git | Przypadkowy commit `.env` |

**Wymagania wstępne:** uv, zależności FastAPI już w lockfile; F-02 nieblokujące.
**Szacowany wysiłek:** ~1 sesja, 3 krótkie fazy.

## Otwarte ryzyka i założenia

- Token w URL trafia do historii przeglądarki i ewentualnych logów — akceptowane na localhost; nie logować query w aplikacji.
- Brak `/health` utrudni późniejszy Fly — świadomie odłożone.

## Kryteria sukcesu (podsumowanie)

- Bez ważnego `?token=` nie ma ekranu pytania.
- Z ważnym tokenem widać placeholder, nie RAG.
- README wystarcza, żeby to powtórzyć lokalnie.
