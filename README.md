# doc-rag-agent (ai-portfolio)

PoC na localhost: analityk HIS otwiera ekran pytania tylko z ważnym tokenem. To nie jest produkcja HIS, nie ma kont ani ról.

Indeks korpusu seed jest osobno (F-02). Ta bramka go nie uruchamia.

## Start (HTTP)

Aplikacja **nie** ładuje `.env` sama. Ustaw sekret w powłoce (albo w środowisku procesu uvicorn), potem skopiuj `.env.example` do lokalnego `.env` tylko jako notatkę — plik `.env` nie trafia do gita.

PowerShell:

```powershell
$env:AI_PORTFOLIO_TOKEN = "change-me"
uv run uvicorn ai_portfolio.web.app:app --host 127.0.0.1 --port 8000
```

bash:

```bash
export AI_PORTFOLIO_TOKEN=change-me
uv run uvicorn ai_portfolio.web.app:app --host 127.0.0.1 --port 8000
```

Otwórz:

`http://127.0.0.1:8000/?token=change-me`

Zamień `change-me` na ten sam sekret co w `AI_PORTFOLIO_TOKEN`. Bez `?token=` albo ze złym tokenem serwer zwraca 401.

Domyślny access log uvicornu zapisuje pełny URL, w tym `?token=`. Na localhost to akceptowalne; jeśli zbierasz logi procesu, uruchom uvicorn z `--no-access-log`.
