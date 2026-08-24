from ai_portfolio.retrieval.chunking import chunk_document


def test_chunk_offsets_match_source_with_overlap() -> None:
    paragraphs = [f"Akapit numer {index:02d} ze stala trescia pomocnicza do podzialu." for index in range(24)]
    text = "\n\n".join(paragraphs)
    chunks = chunk_document(text, source="fixture.md", size=80, overlap=25)

    assert len(chunks) >= 2

    previous_start = -1
    saw_overlap = False
    for index, chunk in enumerate(chunks):
        assert chunk.content == text[chunk.start_char : chunk.end_char]
        assert chunk.start_char >= previous_start
        assert chunk.end_char >= chunk.start_char
        if index > 0:
            previous = chunks[index - 1]
            assert previous.start_char <= chunk.start_char
            if chunk.start_char < previous.end_char:
                saw_overlap = True
        previous_start = chunk.start_char

    assert saw_overlap
