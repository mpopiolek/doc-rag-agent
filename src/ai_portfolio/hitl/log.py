from __future__ import annotations

from pathlib import Path

from ai_portfolio.hitl.models import ActionKind, Citation


def _one_line(value: str) -> str:
    return " ".join(value.replace("\r", "\n").split("\n")).strip()


def append_approved(
    log_path: str | Path,
    *,
    kind: ActionKind,
    question: str,
    body: str | None,
    citations: tuple[Citation, ...],
) -> None:
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"## {kind}",
        f"question: {_one_line(question)}",
    ]
    if kind == "note" and body:
        lines.append(f"body: {_one_line(body)}")
    if citations:
        rendered = ", ".join(f"{source} {start}-{end}" for source, start, end in citations)
        lines.append(f"citations: {rendered}")
    else:
        lines.append("citations: none")
    lines.append("")
    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
