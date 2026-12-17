"""Free-tier ceilings the client enforces before a call leaves the process.

Groq numbers are the free-plan table on console.groq.com/docs/rate-limits
(third-party copies of it checked 2026-12-13; the page itself was not reachable). Output caps are the published model-card figures for those
ids. Gemini's pricing page says the free tier is free of charge and does not
print RPM or RPD. The Gemini rows are a client-side ceiling from the
2026-12-10 rate-limit summary (5 or 10 RPM, 250_000 input TPM, 20 or 500 RPD).
AI Studio shows the live quota; this table is the cap we will not cross.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FreeLimit:
    """Zeros mean that dimension is not capped here."""

    rpm: int
    rpd: int
    tpm: int
    tpd: int
    max_output: int
    max_images: int | None
    # Groq counts the requested output cap against TPM and rejects a request
    # whose input plus max_tokens is over it. Gemini's TPM is input only.
    tpm_counts_output: bool = False


# max_images None: the provider did not publish a per-request image cap.
_GROQ = FreeLimit(
    rpm=30, rpd=1_000, tpm=8_000, tpd=200_000, max_output=65_536, max_images=0,
    tpm_counts_output=True,
)
_GROQ_VISION = FreeLimit(
    rpm=30, rpd=1_000, tpm=8_000, tpd=200_000, max_output=16_384, max_images=3,
    tpm_counts_output=True,
)
_GEMINI_LITE = FreeLimit(rpm=10, rpd=500, tpm=250_000, tpd=0, max_output=65_536, max_images=None)
_GEMINI_FLASH = FreeLimit(rpm=5, rpd=20, tpm=250_000, tpd=0, max_output=65_536, max_images=None)

FREE_LIMITS: dict[tuple[str, str], FreeLimit] = {
    ("groq", "qwen/qwen3.8-27b"): _GROQ_VISION,
    ("groq", "openai/gpt-oss-120b"): _GROQ,
    ("groq", "openai/gpt-oss-20b"): _GROQ,
    ("gemini", "gemini-3.5-flash-lite"): _GEMINI_LITE,
    ("gemini", "gemini-3.1-flash-lite"): _GEMINI_LITE,
    ("gemini", "gemini-3.8-flash"): _GEMINI_FLASH,
    ("gemini", "gemini-3.6-flash"): _GEMINI_FLASH,
}


def limit_for(provider: str, model: str) -> FreeLimit | None:
    """The published free ceiling for this pair, or None when we have no row."""
    return FREE_LIMITS.get((provider, model))
