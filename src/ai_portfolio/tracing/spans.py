from __future__ import annotations

from contextlib import contextmanager, nullcontext
from typing import Any, Iterator, Sequence

from ai_portfolio.tracing.init import get_client, is_tracing_active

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
    assert client is not None
    kwargs = _observation_kwargs(
        name=name, as_type=as_type, input=input, metadata=metadata
    )
    with client.start_as_current_observation(**kwargs) as span:
        attr_cm: Any = nullcontext()
        if tags:
            try:
                from langfuse import propagate_attributes

                attr_cm = propagate_attributes(tags=list(tags))
            except ImportError:
                attr_cm = nullcontext()
        with attr_cm:
            yield span


@contextmanager
def with_span(
    *,
    name: str,
    input: Any | None = None,
    metadata: dict[str, Any] | None = None,
    as_type: ObservationType = "span",
) -> Iterator[Any | None]:
    """Child observation under the current trace. No-op when tracing is inactive.

    Use specific observation types when known (``retriever``, ``generation``,
    ``embedding``) instead of a generic ``span`` — see Langfuse observation types.
    """
    if not is_tracing_active():
        yield None
        return
    client = get_client()
    assert client is not None
    kwargs = _observation_kwargs(
        name=name, as_type=as_type, input=input, metadata=metadata
    )
    with client.start_as_current_observation(**kwargs) as span:
        yield span
