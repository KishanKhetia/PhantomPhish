from phantom import _parse_recipient_file


def test_parse_recipient_file_handles_names_and_bare_emails(tmp_path):
    f = tmp_path / "people.txt"
    f.write_text(
        "# a comment\n"
        "\n"
        "alice@example.com,Alice Anderson\n"
        "bob@example.com\n"
        "  carol@example.com , Carol C  \n",
        encoding="utf-8",
    )
    parsed = _parse_recipient_file(str(f))
    assert parsed == [
        ("alice@example.com", "Alice Anderson"),
        ("bob@example.com", ""),
        ("carol@example.com", "Carol C"),
    ]
