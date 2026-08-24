from pathlib import Path

SEED_DIR = Path(__file__).resolve().parents[2] / "data" / "seed"
GOLDEN_NAME = "procedura-status-skierowania.md"
FIELD_ANCHOR = "ADM.PRZYJECIE.SKIER_STATUS"


def test_seed_corpus_has_golden_referral_status_field() -> None:
    files = sorted(SEED_DIR.glob("*.md"))
    assert 2 <= len(files) <= 3
    golden = SEED_DIR / GOLDEN_NAME
    assert golden.is_file()

    golden_text = golden.read_text(encoding="utf-8")
    assert FIELD_ANCHOR in golden_text
    assert "status skierowania" in golden_text.lower()

    other_mentions = [
        path.name for path in files if path.name != GOLDEN_NAME and FIELD_ANCHOR in path.read_text(encoding="utf-8")
    ]
    assert other_mentions == []
