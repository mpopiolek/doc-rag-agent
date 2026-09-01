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
    SourceOverlayError,
    answer_question,
    corpus_status,
    load_source_overlay,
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
    seed_dir: str | Path | None = None,
) -> FastAPI:
    application = FastAPI()
    application.state.completer = completer
    application.state.db_path = db_path
    application.state.embedder = embedder
    application.state.seed_dir = seed_dir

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
    def ask(request: Request, question: str = Form(default="")) -> HTMLResponse:
        text = question.strip()
        if not text:
            return templates.TemplateResponse(
                request,
                "empty_question.html",
                {},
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

        token = quote(request.query_params.get(TOKEN_QUERY, "") or "", safe="")
        if result.kind == "cited":
            return templates.TemplateResponse(
                request,
                "answer_card.html",
                {"result": result, "token": token},
            )
        if result.kind == "index_unavailable":
            return templates.TemplateResponse(request, "index_unavailable.html", {})
        return templates.TemplateResponse(request, "refuse.html", {})

    @application.get("/source")
    def source_overlay(
        request: Request,
        source: str = "",
        start_char: int = 0,
        end_char: int = 0,
    ) -> HTMLResponse:
        try:
            overlay = load_source_overlay(
                source,
                start_char,
                end_char,
                seed_dir=application.state.seed_dir,
            )
        except SourceOverlayError as exc:
            return HTMLResponse(exc.public_message, status_code=exc.status_code)
        return templates.TemplateResponse(
            request,
            "source_overlay.html",
            {"overlay": overlay},
        )

    return application


app = create_app()
