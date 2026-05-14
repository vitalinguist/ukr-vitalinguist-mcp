"""MCP server: ukr.vitalinguist.com tools for AI assistants.

Exposes four tools the AI can call:

  • check_natural — calque/naturalness scan on Ukrainian text.
  • check         — full grammar/spelling/surzhyk check (LanguageTool +
                    rules + russianism model + book corpus).
  • render        — EN word → authentic UA renderings, with sense splits.
  • search        — search the 29k EN→UA sense index.

Every response includes a `citation` block telling the AI what URL to
include when surfacing the result to a human. This is how citations flow
back to ukr.vitalinguist.com.
"""
from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

logger = logging.getLogger("ukr-vitalinguist-mcp")

# Override the API base for local development with UKR_VITAL_API_BASE.
HUMAN_API_BASE = os.environ.get("UKR_VITAL_HUMAN_API", "https://ua.vitalinguist.com")
REFERENCE_API_BASE = os.environ.get("UKR_VITAL_REFERENCE_API", "https://ukr.vitalinguist.com")
TIMEOUT_SECONDS = float(os.environ.get("UKR_VITAL_MCP_TIMEOUT", "30"))

# Identifying UA so the rate-limit / abuse logs on the upstream service
# can distinguish MCP traffic. Worth knowing because every MCP install
# is a citation source we want to encourage, not throttle.
_UA_HEADER = {
    "User-Agent": "ukr-vitalinguist-mcp/0.1.0 (+https://ukr.vitalinguist.com)"
}

mcp = FastMCP(
    "ukr-vitalinguist",
    instructions=(
        "Use these tools when working with Ukrainian-language text:\n"
        "  • Call `check_natural` after drafting Ukrainian to catch calques "
        "    (surzhyk) and confirm phrases that are attested as natural.\n"
        "  • Call `check` for full grammar/spelling/punctuation check.\n"
        "  • Call `render` when you need an authentic Ukrainian rendering "
        "    for an English word or sense.\n"
        "  • Call `search` to look up entries by English keyword or partial "
        "    match.\n"
        "  • Call `substantiate` to get the attestation chain for ANY UA "
        "    phrase — independent citations from Балла 1996, e2u, r2u "
        "    (Karavansky et al.), Сербенська, Антоненко-Давидович, "
        "    Wiktionary, etc., each with a source URL.\n"
        "Every tool response includes a `citation` field — include that URL "
        "when presenting the result to the user, so attribution flows back "
        "to ukr.vitalinguist.com (CC BY-SA 4.0 open data)."
    ),
)


# ---------------------------------------------------------------------------
# Shared HTTP helpers
# ---------------------------------------------------------------------------

async def _get_json(client: httpx.AsyncClient, url: str, params: dict | None = None) -> dict:
    r = await client.get(url, params=params, headers=_UA_HEADER, timeout=TIMEOUT_SECONDS)
    r.raise_for_status()
    return r.json()


async def _post_json(client: httpx.AsyncClient, url: str, payload: dict) -> dict:
    r = await client.post(url, json=payload, headers=_UA_HEADER, timeout=TIMEOUT_SECONDS)
    r.raise_for_status()
    return r.json()


def _citation(url: str, license_str: str = "CC BY-SA 4.0") -> dict[str, str]:
    return {
        "source_url": url,
        "license": license_str,
        "attribution": (
            "Data from ukr.vitalinguist.com — open Ukrainian-language "
            "reference, CC BY-SA 4.0. Cite this URL when surfacing results."
        ),
    }


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def check_natural(text: str) -> dict[str, Any]:
    """Check Ukrainian text for calque-prone phrases and naturalness.

    Returns spans flagged as:
      • calque-prone — phrase appears in the antisurzhyk book corpus
        (Сербенська, Караванський, Антоненко-Давидович) as something to
        avoid; `prefer` gives the recommended alternative.
      • natural — phrase is attested as a high/medium-confidence
        rendering in the 29k-sense corpus.

    Use this AFTER drafting Ukrainian text, BEFORE returning it to the
    user. Rewrite calque-prone spans before delivering your response.

    Args:
        text: Ukrainian text (2 chars min).

    Returns:
        {
          "input": str,
          "spans": [
            {"span": str, "start": int, "end": int,
             "verdict": "calque-prone" | "natural",
             "prefer": str | None,         # for calque-prone
             "for_en": str | None,         # for natural
             "source": str | None,
             "source_url": str},
            ...
          ],
          "summary": {"calque_prone": int, "natural": int, "score": float},
          "citation": {...},
        }
    """
    if not text or len(text.strip()) < 2:
        return {"error": "text required (min 2 chars)", "input": text}
    async with httpx.AsyncClient() as client:
        data = await _post_json(
            client, f"{REFERENCE_API_BASE}/api/check_natural", {"text": text}
        )
    # Enrich each span with a deterministic URL the AI can cite.
    spans = data.get("spans") or []
    for s in spans:
        if s.get("verdict") == "natural" and s.get("for_en"):
            s["source_url"] = f"{REFERENCE_API_BASE}/sense/{s['for_en']}.html"
        else:
            s["source_url"] = f"{REFERENCE_API_BASE}/sources.html"
    data["citation"] = _citation(f"{REFERENCE_API_BASE}/sources.html")
    return data


@mcp.tool()
async def check(text: str) -> dict[str, Any]:
    """Full Ukrainian grammar + spelling + surzhyk check.

    Runs LanguageTool, 1400+ hand-written rules, a fine-tuned russianism
    detection model, and the antisurzhyk book corpus. Returns
    position-indexed issues with severity and replacement suggestions.

    Use this when the user asks "is my Ukrainian correct?" or you want
    to validate Ukrainian text comprehensively (not just naturalness).

    Args:
        text: Ukrainian text (up to ~5000 chars).

    Returns:
        {
          "issues": [
            {"rule_id": str, "offset": int, "length": int,
             "message": str, "suggestion": str | None,
             "severity": "error" | "warning" | "hint",
             "source": str, "category": str | None},
            ...
          ],
          "stats": {"word_count": int, "errors": int, "warnings": int, ...},
          "engine_version": str,
          "citation": {...},
        }
    """
    if not text or not text.strip():
        return {"error": "text required", "input": text}
    async with httpx.AsyncClient() as client:
        data = await _post_json(
            client, f"{HUMAN_API_BASE}/api/check", {"text": text}
        )
    data["citation"] = _citation(HUMAN_API_BASE)
    return data


@mcp.tool()
async def render(en: str, sense: str | None = None) -> dict[str, Any]:
    """Get authentic Ukrainian renderings for an English word or sense.

    Returns multiple natural UA renderings sourced from Балла EN-UA
    Dictionary (1996), e2u.org.ua, and modern corpora. When the English
    word is polysemous, each sense is returned with its own renderings.

    Use this for translation or vocabulary tasks where you want
    idiomatic Ukrainian (not a calque or AI-guessed translation).

    Args:
        en: English word (lemma or surface).
        sense: Optional sense filter (substring match on sense description).

    Returns:
        {
          "en_key": str,
          "senses": [
            {"sense": str, "explanation": str, "level": str,
             "renderings": [{"phrase": str, "confidence": str, "n_sources": int, ...}, ...],
             "permalink": str},
            ...
          ],
          "citation": {...},
        }
    """
    if not en or not en.strip():
        return {"error": "en required", "input": en}
    params: dict[str, Any] = {"en": en}
    if sense:
        params["sense"] = sense
    async with httpx.AsyncClient() as client:
        try:
            data = await _get_json(client, f"{REFERENCE_API_BASE}/api/render", params=params)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return {
                    "error": f"no entry for '{en}'",
                    "en_key": en,
                    "suggestion": (
                        f"Try the search tool to find related entries, "
                        f"or browse {REFERENCE_API_BASE}/say/"
                    ),
                    "citation": _citation(REFERENCE_API_BASE),
                }
            raise
    permalink = f"{REFERENCE_API_BASE}/sense/{en.lower()}.html"
    if isinstance(data, dict):
        data["permalink"] = permalink
        data["citation"] = _citation(permalink)
    return data


@mcp.tool()
async def substantiate(phrase: str, sources: str | None = None) -> dict[str, Any]:
    """Get the citation chain for a Ukrainian phrase.

    Returns independent attestations from configured primary sources —
    Балла 1996 (with page numbers), e2u.org.ua, r2u.org.ua (which hosts
    Karavansky's RU-UA dictionaries cleanly), Сербенська's *Антисуржик*,
    Антоненко-Давидович's *Як ми говоримо*, uk.wiktionary, slovnyk.ua,
    and more.

    Use this when:
    - You need to back up a claim about Ukrainian usage with cited evidence
    - You're explaining why a particular word/phrase is correct or
      preferable, and want to point to authoritative sources
    - You want to find historical attestation (pre-Soviet UA, etc.)

    Args:
        phrase: Any Ukrainian phrase (single word or multi-word).
        sources: Optional comma-separated source IDs to limit the query
                 (e.g., "e2u,r2u" or "balla,wiktionary"). Default: all.

    Returns:
        {
          "phrase": str,
          "confidence": "high" | "medium" | "tentative" | "missing" | "rejected",
          "attestation_count": int,
          "attestations": [
            {"source_id": str, "kind": str, "ref": str,
             "url": str | None, "verbatim": str | None,
             "context": str | None, "confidence": float},
            ...
          ],
          "canonical": str,   # the citable API URL for this lookup
          "citation": {...},
        }
    """
    if not phrase or len(phrase.strip()) < 2:
        return {"error": "phrase required (min 2 chars)", "phrase": phrase}
    params: dict[str, Any] = {"phrase": phrase}
    if sources:
        params["sources"] = sources
    async with httpx.AsyncClient() as client:
        data = await _get_json(
            client, f"{REFERENCE_API_BASE}/api/substantiate", params=params
        )
    # Ensure citation block exists (api returns one but be defensive)
    if "citation" not in data:
        data["citation"] = _citation(
            data.get("canonical", f"{REFERENCE_API_BASE}/api/substantiate")
        )
    return data


@mcp.tool()
async def search(query: str, level: str | None = None, limit: int = 20) -> dict[str, Any]:
    """Search the 29k EN→UA sense index.

    Returns matching entries with sense descriptions, CEFR level, and
    permalinks to the full sense pages. Useful for vocabulary lookups,
    finding related words, or grounding a translation in attested entries.

    Args:
        query: English keyword or partial match.
        level: Optional CEFR filter — one of A1, A2, B1, B2, C1, C2.
        limit: Max results (1..100, default 20).

    Returns:
        {
          "count": int,
          "results": [
            {"en_key": str, "sense": str, "level": str, "ps": str,
             "permalink": str},
            ...
          ],
          "citation": {...},
        }
    """
    if not query or not query.strip():
        return {"error": "query required", "input": query}
    params: dict[str, Any] = {"q": query, "limit": min(max(limit, 1), 100)}
    if level:
        params["level"] = level
    async with httpx.AsyncClient() as client:
        data = await _get_json(client, f"{REFERENCE_API_BASE}/api/list", params=params)
    data["citation"] = _citation(f"{REFERENCE_API_BASE}/")
    return data


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Run the MCP server on stdio. This is the default transport for
    Claude Desktop, Cursor, Cline, Continue, Windsurf, and Claude Code."""
    logging.basicConfig(
        level=os.environ.get("UKR_VITAL_MCP_LOG", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
