from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates

from ai_portfolio.cited_answer import corpus_status
from ai_portfolio.web.gate import TOKEN_QUERY, env_token, tokens_match

UNAUTHORIZED_BODY = "Unauthorized"
PLACEHOLDER_MARKER = "Ekran pytania"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
ASK_STUB_HTML = "<!-- ask-stub -->"


def create_app(
    *,
    completer: Any = None,
    db_path: str | Path | None = None,
    embedder: Any = None,
) -> FastAPI:
    application = FastAPI()
    application.state.completer = completer
    application.state.db_path = db_path
    application.state.embedder = embedder

    @application.middleware("http")
    async def require_query_token(request: Request, call_next):
        provided = request.query_params.get(TOKEN_QUERY)
        if not tokens_match(provided, env_token()):
            return PlainTextResponse(UNAUTHORIZED_BODY, status_code=401)
        return await call_next(request)

    @application.get("/")
    async def root(request: Request) -> HTMLResponse:
        status = corpus_status(db_path=application.state.db_path)
        return templates.TemplateResponse(
            request,
            "question.html",
            {
                "token": request.query_params.get(TOKEN_QUERY, ""),
                "corpus_status": status,
            },
        )

    @application.post("/ask")
    async def ask() -> HTMLResponse:
        return HTMLResponse(ASK_STUB_HTML)

    return application


app = create_app()
