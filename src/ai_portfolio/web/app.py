from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

from ai_portfolio.web.gate import TOKEN_QUERY, env_token, tokens_match

UNAUTHORIZED_BODY = "Unauthorized"


def create_app() -> FastAPI:
    application = FastAPI()

    @application.middleware("http")
    async def require_query_token(request: Request, call_next):
        provided = request.query_params.get(TOKEN_QUERY)
        if not tokens_match(provided, env_token()):
            return PlainTextResponse(UNAUTHORIZED_BODY, status_code=401)
        return await call_next(request)

    @application.get("/")
    async def root() -> PlainTextResponse:
        return PlainTextResponse("ok")

    return application


app = create_app()
