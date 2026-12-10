from adapters.open_code_review import preview_command


def test_preview_does_not_call_an_llm() -> None:
    cmd = preview_command()
    assert cmd[:3] == ["ocr", "delegate", "preview"]
    assert "llm" not in cmd
    assert "--format" in cmd
