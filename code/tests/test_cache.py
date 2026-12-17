"""Response-cache key (EC-AGENT-13)."""

from __future__ import annotations

from agent.llm.cache import ResponseCache, cache_key


def _key(**overrides):
    base = dict(
        model="claude-opus-5-5",
        effort="low",
        system="You extract facts.",
        messages=[{"role": "user", "content": "How many?"}],
        tools=None,
        output_schema={"type": "object", "properties": {"n": {"type": "integer"}}},
    )
    base.update(overrides)
    return cache_key(**base)


def test_key_is_stable() -> None:
    assert _key() == _key()
    assert _key(tools=[]) == _key(tools=None)
    assert _key(output_schema={"b": 1, "a": {"d": 2, "c": 3}}) == _key(
        output_schema={"a": {"c": 3, "d": 2}, "b": 1}
    )


def test_key_changes() -> None:
    original = _key()
    changed = {
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "system": "You extract different facts.",
        "messages": [{"role": "user", "content": "How many exactly?"}],
        "tools": [{"name": "check_plan"}],
        "output_schema": {"type": "object", "properties": {"n": {"type": "number"}}},
    }
    for field, value in changed.items():
        assert _key(**{field: value}) != original, field
    # List order is part of the prompt. Dict key order is not.
    assert _key(tools=[{"name": "a"}, {"name": "b"}]) != _key(tools=[{"name": "b"}, {"name": "a"}])
    assert _key(messages=[
        {"role": "user", "content": "first"},
        {"role": "user", "content": "second"},
    ]) != _key(messages=[
        {"role": "user", "content": "second"},
        {"role": "user", "content": "first"},
    ])


def test_image_bytes_change_the_key() -> None:
    left = _key(messages=[{"role": "user", "content": [{"type": "image", "data": b"one"}]}])
    right = _key(messages=[{"role": "user", "content": [{"type": "image", "data": b"two"}]}])
    assert left != right
    assert left == _key(messages=[{"role": "user", "content": [{"type": "image", "data": b"one"}]}])


def test_corrupt_file_is_a_miss(tmp_path) -> None:
    cache = ResponseCache(tmp_path)
    key = _key()
    cache.put(key, {"message": {"id": "msg_test"}})
    assert cache.get(key) == {"message": {"id": "msg_test"}}
    cache._path(key).write_text("{", encoding="utf-8")
    assert cache.get(key) is None
