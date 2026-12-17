"""The repository-root .env supplies ANTHROPIC_API_KEY when the environment does not."""

from __future__ import annotations

from agent.dotenv import load_dotenv


def test_load_sets_a_missing_key(tmp_path) -> None:
    path = tmp_path / ".env"
    path.write_text('# comment\nexport ANTHROPIC_API_KEY="abc"\nEMPTY=\n\n', encoding="utf-8")
    env: dict[str, str] = {}
    load_dotenv(path, environ=env)
    assert env == {"ANTHROPIC_API_KEY": "abc"}


def test_load_does_not_override_or_keep_an_empty_value(tmp_path) -> None:
    path = tmp_path / ".env"
    path.write_text("ANTHROPIC_API_KEY=from-file\nOTHER=\n", encoding="utf-8")
    env = {"ANTHROPIC_API_KEY": "already"}
    load_dotenv(path, environ=env)
    assert env == {"ANTHROPIC_API_KEY": "already"}


def test_inline_comment_is_not_part_of_the_value(tmp_path) -> None:
    path = tmp_path / ".env"
    path.write_text(
        'LLM_PROVIDER=gemini # gemini | groq\nGEMINI_API_KEY="keep#hash"\n',
        encoding="utf-8",
    )
    env: dict[str, str] = {}
    load_dotenv(path, environ=env)
    assert env == {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "keep#hash"}


def test_missing_file_changes_nothing(tmp_path) -> None:
    env: dict[str, str] = {}
    load_dotenv(tmp_path / "absent.env", environ=env)
    assert env == {}
