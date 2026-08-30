from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates

from ai_portfolio.cited_answer import (
    CompleterError,
    OpenAICompleter,
    answer_question,
    corpus_status,
)
from ai_portfolio.web.gate import TOKEN_QUERY, env_token, tokens_match

UNAUTHORIZED_BODY = "Unauthorized"
PLACEHOLDER_MARKER = "Ekran pytania"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
logger = logging.getLogger(__name__)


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
        token = quote(request.query_params.get(TOKEN_QUERY, "") or "", safe="")
        return templates.TemplateResponse(
            request,
            "question.html",
            {
                "token": token,
                "corpus_status": status,
            },
        )

    @application.post("/ask")
    async def ask(request: Request, question: str = Form(default="")) -> HTMLResponse:
        text = question.strip()
        if not text:
            return templates.TemplateResponse(
                request,
                "empty_question.html",
                {},
                status_code=422,
            )

        active_completer = application.state.completer
        if active_completer is None:
            active_completer = OpenAICompleter()

        try:
            result = answer_question(
                text,
                completer=active_completer,
                embedder=application.state.embedder,
                db_path=application.state.db_path,
            )
        except CompleterError as exc:
            logger.warning("Completer failed: %s", exc)
            return templates.TemplateResponse(request, "completer_failed.html", {})

        if result.kind == "cited":
            return templates.TemplateResponse(
                request,
                "answer_card.html",
                {"result": result},
            )
        if result.kind == "index_unavailable":
            return templates.TemplateResponse(request, "index_unavailable.html", {})
        return templates.TemplateResponse(request, "refuse.html", {})

    return application


app = create_app()
