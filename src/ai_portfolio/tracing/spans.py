from __future__ import annotations

import logging
from contextlib import ExitStack, contextmanager
from typing import Any, Iterator, Sequence

from ai_portfolio.tracing.call_log import record_span
from ai_portfolio.tracing.init import get_client, is_tracing_active

logger = logging.getLogger(__name__)

ObservationType = str


def _observation_kwargs(
    *,
    name: str,
    as_type: ObservationType,
    input: Any | None,
    metadata: dict[str, Any] | None,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"as_type": as_type, "name": name}
    if input is not None:
        kwargs["input"] = input
    if metadata is not None:
        kwargs["metadata"] = metadata
    return kwargs


@contextmanager
def with_trace(
    *,
    name: str,
    input: Any | None = None,
    metadata: dict[str, Any] | None = None,
    tags: Sequence[str] | None = None,
    as_type: ObservationType = "span",
) -> Iterator[Any | None]:
    """Root observation for a request. No-op body when tracing is inactive.

    Prefer setting only the user-visible question as input (not secrets /
    full request objects). Callers should ``span.update(output=...)`` with a
    glanceable result (kind / answer), per Langfuse best practices.
    """
    if not is_tracing_active():
        yield None
        return
    client = get_client()
    if client is None:
        yield None
        return

    stack = ExitStack()
    span: Any | None = None
    try:
        kwargs = _observation_kwargs(
            name=name, as_type=as_type, input=input, metadata=metadata
        )
        span = stack.enter_context(client.start_as_current_observation(**kwargs))
        if tags:
            try:
                from langfuse import propagate_attributes

                stack.enter_context(propagate_attributes(tags=list(tags)))
            except ImportError:
                pass
            except Exception:
                logger.exception("Langfuse propagate_attributes failed")
    except Exception:
        logger.exception("Langfuse trace start failed; continuing without trace")
        stack.close()
        yield None
        return

    try:
        yield span
    finally:
        try:
            stack.close()
        except Exception:
            logger.exception("Langfuse trace exit failed")


@contextmanager
def with_span(
    *,
    name: str,
    input: Any | None = None,
    metadata: dict[str, Any] | None = None,
    as_type: ObservationType = "span",
) -> Iterator[Any | None]:
    """Child observation under the current trace.

    Always records ``name`` on an active CallLog at enter (even when Langfuse
    is inactive), including if the body later raises. Scorer ``search_used``
    therefore means "span was entered", not "completed successfully".
    Langfuse observation is no-op without keys / package.

    Use specific observation types when known (``retriever``, ``generation``,
    ``embedding``) instead of a generic ``span`` — see Langfuse observation types.
    """
    record_span(name)

    if not is_tracing_active():
        yield None
        return
    client = get_client()
    if client is None:
        yield None
        return

    stack = ExitStack()
    span: Any | None = None
    try:
        kwargs = _observation_kwargs(
            name=name, as_type=as_type, input=input, metadata=metadata
        )
        span = stack.enter_context(client.start_as_current_observation(**kwargs))
    except Exception:
        logger.exception("Langfuse span start failed; continuing without span")
        stack.close()
        yield None
        return

    try:
        yield span
    finally:
        try:
            stack.close()
        except Exception:
            logger.exception("Langfuse span exit failed")
