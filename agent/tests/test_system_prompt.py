from pathlib import Path


def test_system_prompt_defines_scope_security_and_sources():
    prompt_path = Path(__file__).resolve().parents[1] / "app" / "prompts" / "system.md"
    prompt = prompt_path.read_text(encoding="utf-8")

    for heading in ("## Scope", "## Security", "## Sources"):
        assert heading in prompt.splitlines()

    assert "TODO" not in prompt
    assert "Brazilian Portuguese" in prompt
