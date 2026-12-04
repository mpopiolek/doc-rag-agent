from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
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
from ai_portfolio.hitl import (
    DEFAULT_HITL_DB_PATH,
    DEFAULT_HITL_LOG_PATH,
    HitlPendingNotFound,
    HitlStore,
    HitlValidationError,
)
from ai_portfolio.tracing import flush, with_trace
from ai_portfolio.web.gate import TOKEN_QUERY, env_token, tokens_match

UNAUTHORIZED_BODY = "Unauthorized"
PLACEHOLDER_MARKER = "Ekran pytania"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
logger = logging.getLogger(__name__)


def _request_token(request: Request) -> str:
    return quote(request.query_params.get(TOKEN_QUERY, "") or "", safe="")


def _zip_hits(
    sources: list[Any],
    starts: list[Any],
    ends: list[Any],
) -> list[tuple[str, int, int]]:
    hits: list[tuple[str, int, int]] = []
    for source, start, end in zip(sources, starts, ends):
        try:
            hits.append((str(source), int(start), int(end)))
        except (TypeError, ValueError):
            continue
    return hits


def _hits_for_template(hits: list[tuple[str, int, int]] | tuple[Any, ...]) -> list[Any]:
    rendered: list[Any] = []
    for item in hits:
        if hasattr(item, "source"):
            rendered.append(item)
        else:
            source, start_char, end_char = item
            rendered.append(
                SimpleNamespace(source=source, start_char=start_char, end_char=end_char)
            )
    return rendered


def _note_prefill(question: str, hits: list[Any] | tuple[Any, ...]) -> str:
    lines = [question.strip()]
    rendered = _hits_for_template(hits)
    if not rendered:
        return "\n".join(lines)
    lines.append("")
    lines.append("Źródła:")
    for hit in rendered:
        section = getattr(hit, "section", None)
        if section:
            location = str(section)
        else:
            location = f"znaki {hit.start_char}-{hit.end_char}"
        lines.append(f"- {hit.source} ({location})")
    return "\n".join(lines)


def _parse_allow_note(form: Any, hits: list[Any]) -> bool:
    raw = form.get("allow_note")
    if raw is not None and str(raw) != "":
        return str(raw) in {"1", "true", "on"}
    return bool(hits)


def create_app(
    *,
    completer: Any = None,
    db_path: str | Path | None = None,
    embedder: Any = None,
    seed_dir: str | Path | None = None,
    hitl_db_path: str | Path | None = None,
    hitl_log_path: str | Path | None = None,
) -> FastAPI:
    application = FastAPI()
    application.state.completer = completer
    application.state.db_path = db_path
    application.state.embedder = embedder
    application.state.seed_dir = seed_dir
    application.state.hitl_db_path = (
        Path(hitl_db_path) if hitl_db_path is not None else DEFAULT_HITL_DB_PATH
    )
    application.state.hitl_log_path = (
        Path(hitl_log_path) if hitl_log_path is not None else DEFAULT_HITL_LOG_PATH
    )

    def hitl_store() -> HitlStore:
        store = getattr(application.state, "hitl_store", None)
        if store is None:
            store = HitlStore(
                application.state.hitl_db_path,
                application.state.hitl_log_path,
            )
            application.state.hitl_store = store
        return store

    def hitl_panel(
        request: Request,
        *,
        hitl_state: str,
        question: str = "",
        hits: list[Any] | tuple[Any, ...] = (),
        pending_id: int | None = None,
        hitl_error: str = "",
        allow_note: bool | None = None,
        body: str = "",
    ) -> HTMLResponse:
        rendered_hits = _hits_for_template(hits)
        note_ok = bool(rendered_hits) if allow_note is None else allow_note
        return templates.TemplateResponse(
            request,
            "hitl_panel.html",
            {
                "token": _request_token(request),
                "hitl_state": hitl_state,
                "question": question,
                "hits": rendered_hits,
                "pending_id": pending_id,
                "hitl_error": hitl_error,
                "allow_note": note_ok,
                "note_prefill": body.strip() or _note_prefill(question, rendered_hits),
            },
        )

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
            with with_trace(
                name="ask",
                input={"question": text},
                metadata={"route": "/ask"},
                tags=["ask"],
            ) as root:
                try:
                    result = answer_question(
                        text,
                        completer=active_completer,
                        embedder=application.state.embedder,
                        db_path=application.state.db_path,
                    )
                except CompleterError as exc:
                    logger.warning("Completer failed: %s", exc)
                    if root is not None:
                        try:
                            root.update(
                                output={"kind": "completer_failed"},
                                level="ERROR",
                            )
                        except Exception:
                            logger.exception("Langfuse span update failed")
                    return templates.TemplateResponse(
                        request, "completer_failed.html", {}
                    )

                if root is not None:
                    try:
                        root.update(
                            output={
                                "kind": result.kind,
                                "prose_len": len(result.prose),
                                "hit_count": len(result.hits),
                            }
                        )
                    except Exception:
                        logger.exception("Langfuse span update failed")

            token = _request_token(request)
            if result.kind == "cited":
                return templates.TemplateResponse(
                    request,
                    "answer_card.html",
                    {
                        "result": result,
                        "token": token,
                        "question": text,
                        "hits": result.hits,
                        "hitl_state": "idle",
                        "pending_id": None,
                        "hitl_error": "",
                        "allow_note": True,
                        "note_prefill": _note_prefill(text, result.hits),
                    },
                )
            if result.kind == "index_unavailable":
                return templates.TemplateResponse(
                    request, "index_unavailable.html", {}
                )
            return templates.TemplateResponse(
                request,
                "refuse.html",
                {
                    "token": token,
                    "question": text,
                    "hits": (),
                    "hitl_state": "idle",
                    "pending_id": None,
                    "hitl_error": "",
                    "allow_note": False,
                    "note_prefill": "",
                },
            )
        finally:
            flush()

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

    @application.post("/hitl/request")
    async def hitl_request(http_request: Request) -> HTMLResponse:
        form = await http_request.form()
        kind = str(form.get("kind") or "")
        question = str(form.get("question") or "")
        body = str(form.get("body") or "")
        hits = _zip_hits(
            list(form.getlist("source")),
            list(form.getlist("start_char")),
            list(form.getlist("end_char")),
        )
        allow_note = _parse_allow_note(form, hits)
        if kind not in ("note", "flag"):
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Wybierz notatkę albo flagę.",
                allow_note=allow_note,
            )
        if kind == "note" and not allow_note:
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Na tej karcie można tylko oznaczyć do przeglądu.",
                allow_note=False,
            )
        try:
            pending_id = hitl_store().request(kind, question, body=body, citations=hits)
        except HitlValidationError:
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Treść notatki nie może być pusta.",
                allow_note=allow_note,
            )
        except (OSError, sqlite3.Error):
            logger.exception("HITL store I/O failed")
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Nie udało się zapisać. Spróbuj ponownie.",
                allow_note=allow_note,
            )
        return hitl_panel(
            http_request,
            hitl_state="waiting",
            question=question,
            hits=hits,
            pending_id=pending_id,
            allow_note=allow_note,
            body=body,
        )

    @application.post("/hitl/approve")
    async def hitl_approve(http_request: Request) -> HTMLResponse:
        form = await http_request.form()
        question = str(form.get("question") or "")
        hits = _zip_hits(
            list(form.getlist("source")),
            list(form.getlist("start_char")),
            list(form.getlist("end_char")),
        )
        allow_note = _parse_allow_note(form, hits)
        try:
            pending_id = int(str(form.get("pending_id") or ""))
            hitl_store().approve(pending_id)
        except (HitlPendingNotFound, ValueError):
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Brak oczekującej prośby do zatwierdzenia.",
                allow_note=allow_note,
            )
        except (OSError, sqlite3.Error):
            logger.exception("HITL store I/O failed")
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Nie udało się zapisać. Spróbuj ponownie.",
                allow_note=allow_note,
            )
        return hitl_panel(http_request, hitl_state="approved")

    @application.post("/hitl/reject")
    async def hitl_reject(http_request: Request) -> HTMLResponse:
        form = await http_request.form()
        question = str(form.get("question") or "")
        hits = _zip_hits(
            list(form.getlist("source")),
            list(form.getlist("start_char")),
            list(form.getlist("end_char")),
        )
        allow_note = _parse_allow_note(form, hits)
        try:
            pending_id = int(str(form.get("pending_id") or ""))
            hitl_store().reject(pending_id)
        except (HitlPendingNotFound, ValueError):
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Brak oczekującej prośby do odrzucenia.",
                allow_note=allow_note,
            )
        except (OSError, sqlite3.Error):
            logger.exception("HITL store I/O failed")
            return hitl_panel(
                http_request,
                hitl_state="idle",
                question=question,
                hits=hits,
                hitl_error="Nie udało się zapisać. Spróbuj ponownie.",
                allow_note=allow_note,
            )
        return hitl_panel(
            http_request,
            hitl_state="rejected",
            question=question,
            hits=hits,
            allow_note=allow_note,
        )

    return application


app = create_app()
