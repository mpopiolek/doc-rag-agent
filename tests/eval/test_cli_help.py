from __future__ import annotations

import io
from contextlib import redirect_stdout

import pytest

from ai_portfolio.eval_cli import main


def test_cli_help_shows_mock_live_yes_sync() -> None:
    buf = io.StringIO()
    with redirect_stdout(buf):
        with pytest.raises(SystemExit) as excinfo:
            main(["--help"])
    assert excinfo.value.code == 0
    text = buf.getvalue()
    assert "--mode" in text
    assert "mock" in text
    assert "live" in text
    assert "--yes" in text
    assert "--sync-langfuse" in text
