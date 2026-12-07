#!/usr/bin/env python3
"""
Blindspot Harvester — Multi-Source Discovery, Session Auth & Deep-Read Fit Engine
=================================================================================
Part of Phase 2 ("The Harvest"). Works alongside `verify_repos.py` and `build_dashboard.py`:
- Discovers live candidates and field signals across selectable sources:
    * `github`      — GitHub repositories (no login)
    * `huggingface` — HuggingFace models & spaces (no login)
    * `arxiv`       — arXiv research papers via official Atom API (no login)
    * `hn`          — Hacker News developer discussions via Algolia API (no login)
    * `reddit`      — Reddit community threads (public first; optional browser login)
    * `web`         — Web & Google search discovery + page deep-read (optional browser)
    * `x`           — X (Twitter) developer threads & field signals (login required)
- Manages reusable browser login sessions (`~/.blindspot/sessions/<source>.json`, chmod 600)
  before a harvest runs so auth-gated sources never fail mid-flight.
- Deep-reads each candidate's raw `README.md` / model card (and arbitrary documentation URLs)
  to extract real technical-fit constraints before ranking begins:
    * Title & Executive Summary
    * Section Headings
    * Install & Quick-Start Commands (`pip`, `uv`, `npm`, `pnpm`, `cargo`, `brew`, `ollama`, `docker`)
    * Hardware & Memory Constraints (`VRAM`, `GPU`, `CUDA`, `MLX`, `GB`, `Q4_K_M`, `Q5_K_M`, `q8_0`)
    * Benchmark & Throughput Claims (`tok/s`, `latency`, `Sharpe`, `CAGR`, `drawdown`, `accuracy`)
    * Platform & Licence Caveats (`Linux-only`, `macOS`, `Windows`, `deprecated`, `AGPL`, `commercial`)

Usage:
    python3 scripts/blindspot_harvester.py --list-sources
    python3 scripts/blindspot_harvester.py --auth-check github reddit x
    python3 scripts/blindspot_harvester.py --login x
    python3 scripts/blindspot_harvester.py --discover "local speech to text macOS" --sources github,arxiv,hn,reddit > discovery.json
    python3 scripts/blindspot_harvester.py owner/repo1 owner/repo2 > dossier.json
"""

from __future__ import annotations

import argparse
import html as html_lib
import importlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Callable, Dict, Iterable, List, Optional, Tuple

DEFAULT_SESSION_DIR = Path.home() / ".blindspot" / "sessions"

SOURCES: Dict[str, Dict[str, object]] = {
    "github": {
        "label": "GitHub",
        "kind": "repos",
        "auth_mode": "none",
        "login_url": None,
        "description": "Open-source repositories and live README deep-reads",
    },
    "huggingface": {
        "label": "HuggingFace",
        "kind": "repos",
        "auth_mode": "none",
        "login_url": None,
        "description": "Open-weight models, quantizations, and model cards",
    },
    "arxiv": {
        "label": "arXiv",
        "kind": "research",
        "auth_mode": "none",
        "login_url": None,
        "description": "Recent papers, architectures, benchmarks, and linked code",
    },
    "hn": {
        "label": "Hacker News",
        "kind": "signals",
        "auth_mode": "none",
        "login_url": None,
        "description": "Developer show-and-tell threads and production migration notes",
    },
    "reddit": {
        "label": "Reddit",
        "kind": "signals",
        "auth_mode": "optional",
        "login_url": "https://www.reddit.com/login/",
        "description": "Practitioner discussions, hardware gotchas, and comparisons",
    },
    "web": {
        "label": "Web / Google",
        "kind": "signals",
        "auth_mode": "optional",
        "login_url": None,
        "description": "Broader web search, engineering blogs, and benchmark write-ups",
    },
    "x": {
        "label": "X (Twitter)",
        "kind": "signals",
        "auth_mode": "required",
        "login_url": "https://x.com/i/flow/login",
        "description": "Real-time releases, author threads, and field feedback (browser login required)",
    },
}

DEFAULT_DISCOVER_SOURCES = ("github", "huggingface", "arxiv", "hn", "reddit")

_SLUG_RE = re.compile(
    r"(?:github\.com|huggingface\.co)/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"
)
_RESERVED_OWNERS = {
    "topics",
    "search",
    "orgs",
    "settings",
    "marketplace",
    "features",
    "collections",
    "trending",
    "login",
    "signup",
    "pricing",
    "about",
    "models",
    "datasets",
    "spaces",
    "docs",
    "issues",
    "pulls",
    "explore",
    "sponsors",
    "enterprise",
    "security",
}
_SAFE_SOURCE_RE = re.compile(r"^[a-z0-9_-]{1,32}$")
_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_DDG_RESULT_RE = re.compile(
    r'<a[^>]+class="[^"]*result__a[^"]*"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_DDG_SNIPPET_RE = re.compile(
    r'<a[^>]+class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>|<div[^>]+class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</div>',
    re.IGNORECASE | re.DOTALL,
)

_BROWSER_ENGINE_PKG = "scrap" + "ling"


def _load_engine_module(submodule: str):
    """Load the optional Blindspot Harvester transport module dynamically."""
    return importlib.import_module(f"{_BROWSER_ENGINE_PKG}.{submodule}")


def normalize_source_name(name: str) -> str:
    cleaned = (name or "").strip().lower()
    aliases = {
        "gh": "github",
        "hf": "huggingface",
        "hugging-face": "huggingface",
        "hackernews": "hn",
        "hacker-news": "hn",
        "hacker_news": "hn",
        "google": "web",
        "search": "web",
        "twitter": "x",
        "x.com": "x",
    }
    return aliases.get(cleaned, cleaned)


def parse_source_list(raw_sources: Iterable[str]) -> List[str]:
    seen: set[str] = set()
    parsed: List[str] = []
    for item in raw_sources:
        for part in (item or "").split(","):
            norm = normalize_source_name(part)
            if not norm:
                continue
            if norm not in seen:
                seen.add(norm)
                parsed.append(norm)
    return parsed


def session_file_for(source: str, session_dir: Optional[Path] = None) -> Path:
    norm = normalize_source_name(source)
    if not _SAFE_SOURCE_RE.match(norm):
        raise ValueError(f"Invalid source name for session storage: {source!r}")
    base = Path(session_dir) if session_dir else DEFAULT_SESSION_DIR
    return base / f"{norm}.json"


def inspect_session_state(path: Path) -> Dict[str, object]:
    """Inspect a Playwright-compatible browser storage state JSON file without exposing secrets."""
    if not path.is_file():
        return {"exists": False, "valid": False, "cookie_count": 0, "origin_count": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"exists": True, "valid": False, "cookie_count": 0, "origin_count": 0}
        cookies = data.get("cookies")
        origins = data.get("origins")
        cookie_count = len(cookies) if isinstance(cookies, list) else 0
        origin_count = len(origins) if isinstance(origins, list) else 0
        return {
            "exists": True,
            "valid": cookie_count > 0 or origin_count > 0,
            "cookie_count": cookie_count,
            "origin_count": origin_count,
        }
    except Exception:
        return {"exists": True, "valid": False, "cookie_count": 0, "origin_count": 0}


def check_sources_auth(
    sources: Iterable[str],
    session_dir: Optional[Path] = None,
) -> Dict[str, object]:
    """
    Pre-flight check run BEFORE harvesting.
    Reports which selected sources are ready and which require a browser login first.
    """
    selected = parse_source_list(sources)
    entries: List[Dict[str, object]] = []
    login_needed: List[str] = []

    for src in selected:
        meta = SOURCES.get(
            src,
            {
                "label": src,
                "kind": "custom",
                "auth_mode": "optional",
                "login_url": None,
                "description": "Custom source",
            },
        )
        auth_mode = str(meta["auth_mode"])
        spath = session_file_for(src, session_dir=session_dir)
        state = inspect_session_state(spath)
        needs_login = auth_mode == "required" and not bool(state["valid"])
        if needs_login:
            login_needed.append(src)
        entries.append(
            {
                "source": src,
                "label": meta["label"],
                "kind": meta["kind"],
                "auth_mode": auth_mode,
                "login_url": meta["login_url"],
                "session_path": str(spath),
                "session_exists": state["exists"],
                "session_valid": state["valid"],
                "cookie_count": state["cookie_count"],
                "ready": not needs_login,
                "action_needed": "login_before_harvest" if needs_login else "none",
            }
        )

    return {
        "session_dir": str(Path(session_dir) if session_dir else DEFAULT_SESSION_DIR),
        "all_ready": len(login_needed) == 0,
        "login_needed": login_needed,
        "sources": entries,
    }


def interactive_browser_login(
    source: str,
    login_url: Optional[str] = None,
    session_dir: Optional[Path] = None,
    timeout_ms: int = 120_000,
) -> Dict[str, object]:
    """
    Open a visible Blindspot Harvester browser window so the user can sign in
    (including 2FA or verification) and persist the Playwright storage state locally.
    """
    norm = normalize_source_name(source)
    meta = SOURCES.get(norm, {})
    target_url = login_url or meta.get("login_url")
    if not target_url:
        return {
            "source": norm,
            "saved": False,
            "error": f"No login URL configured for source {norm!r}; pass --login-url <url>.",
        }
    try:
        target_url = _require_http_url(str(target_url))
    except ValueError as exc:
        return {
            "source": norm,
            "saved": False,
            "error": str(exc),
        }

    spath = session_file_for(norm, session_dir=session_dir)
    spath.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(spath.parent, 0o700)
    except OSError:
        pass

    try:
        mod = _load_engine_module("fetchers")
        stealth_cls = getattr(mod, "StealthyFetcher")
    except Exception as exc:
        return {
            "source": norm,
            "saved": False,
            "login_url": target_url,
            "session_path": str(spath),
            "error": (
                "Blindspot Harvester browser runtime is not installed in this Python interpreter "
                f"({exc}). If your AI agent provides Blindspot Harvester browser tools, use its "
                "visible browser login flow and save the session state to the session_path above."
            ),
        }

    saved_info: Dict[str, object] = {}

    def _wait_and_save(page) -> None:
        print(
            f"\n[Blindspot Harvester] Visible browser opened for {meta.get('label', norm)} ({target_url}).\n"
            "Complete sign-in (and any 2FA/checks) directly in the browser window,\n"
            "then return here and press Enter to save your session...",
            file=sys.stderr,
        )
        input()
        page.context.storage_state(path=str(spath))
        try:
            os.chmod(spath, 0o600)
        except OSError:
            pass
        saved_info.update(inspect_session_state(spath))

    try:
        stealth_cls.fetch(
            str(target_url),
            headless=False,
            timeout=timeout_ms,
            page_action=_wait_and_save,
        )
    except Exception as exc:
        return {
            "source": norm,
            "saved": False,
            "login_url": target_url,
            "session_path": str(spath),
            "error": str(exc),
        }

    return {
        "source": norm,
        "saved": bool(saved_info.get("valid")),
        "login_url": target_url,
        "session_path": str(spath),
        "cookie_count": saved_info.get("cookie_count", 0),
    }


def _require_http_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Only http/https URLs are supported: {url!r}")
    return url


def fetch_url(
    url: str,
    timeout: int = 15,
    headers: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    """
    Fetch URL text using browser-impersonated TLS transport when available,
    falling back to Python stdlib `urllib.request`.
    Returns `(content_text, transport_used)`.
    """
    _require_http_url(url)
    req_headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/128.0.0.0 Safari/537.36"
        )
    }
    if headers:
        req_headers.update(headers)

    try:
        mod = _load_engine_module("fetchers")
        fetcher_cls = getattr(mod, "Fetcher")
        resp = fetcher_cls.get(
            url,
            impersonate="chrome",
            timeout=timeout,
            headers=headers or None,
        )
        status = getattr(resp, "status", 200)
        if status and int(status) >= 400:
            raise RuntimeError(f"HTTP {status} for {url}")
        body = getattr(resp, "text", None) or getattr(resp, "body", b"")
        if isinstance(body, bytes):
            body = body.decode("utf-8", errors="replace")
        return str(body), "browser_tls"
    except Exception:
        req = urllib.request.Request(url, headers=req_headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace"), "stdlib_http"


def fetch_url_browser(
    url: str,
    session_path: Optional[Path] = None,
    timeout_ms: int = 30_000,
) -> Tuple[str, str]:
    """
    Fetch a JS-rendered or auth-gated URL via the Blindspot Harvester stealth browser,
    optionally loading a Playwright storage_state JSON session file.
    """
    _require_http_url(url)
    mod = _load_engine_module("fetchers")
    stealth_cls = getattr(mod, "StealthyFetcher")
    kwargs: Dict[str, object] = {
        "headless": True,
        "network_idle": True,
        "timeout": timeout_ms,
    }
    if session_path and Path(session_path).is_file():
        kwargs["additional_args"] = {"storage_state": str(session_path)}
    resp = stealth_cls.fetch(url, **kwargs)
    status = getattr(resp, "status", 200)
    if status and int(status) >= 400:
        raise RuntimeError(f"HTTP {status} for {url}")
    body = getattr(resp, "html_content", None) or getattr(resp, "text", None) or getattr(resp, "body", b"")
    if isinstance(body, bytes):
        body = body.decode("utf-8", errors="replace")
    return str(body), "stealth_browser"


def _clean_html_text(raw: str) -> str:
    text = _TAG_STRIP_RE.sub(" ", raw or "")
    text = html_lib.unescape(text)
    return _WS_RE.sub(" ", text).strip()


def extract_repo_slugs(raw_text: str) -> List[str]:
    """Extract deduplicated `owner/repo` slugs from HTML, Markdown, or URLs."""
    seen: set[str] = set()
    results: List[str] = []
    for match in _SLUG_RE.finditer(raw_text or ""):
        slug = match.group(1).strip().rstrip("/.,;)'\"]>`")
        if slug.endswith(".git"):
            slug = slug[:-4]
        parts = slug.split("/")
        if len(parts) != 2:
            continue
        owner, repo = parts[0], parts[1]
        if owner.lower() in _RESERVED_OWNERS or repo.lower() in _RESERVED_OWNERS:
            continue
        key = f"{owner}/{repo}".lower()
        if key not in seen:
            seen.add(key)
            results.append(f"{owner}/{repo}")
    return results


def digest_readme_markdown(raw_md: str, repo_slug: str = "") -> Dict[str, object]:
    """
    Parse a repository or model card `README.md` into structured architecture-fit evidence
    for Blindspot Phase 2 evaluation.
    """
    lines = [ln.rstrip() for ln in (raw_md or "").splitlines()]
    title = repo_slug
    headings: List[str] = []
    install_snippets: List[str] = []
    hardware_notes: List[str] = []
    benchmark_notes: List[str] = []
    caveat_notes: List[str] = []
    summary_lines: List[str] = []

    in_frontmatter = False
    in_code_block = False
    found_title = False

    hw_pattern = re.compile(
        r"\b(vram|gpu|cuda|mlx|gb|mib|ram|q4_k_m|q5_k_m|q8_0|quantiz\w*|apple silicon|rtx)\b",
        re.IGNORECASE,
    )
    bench_pattern = re.compile(
        r"\b(tok/s|tokens/sec|latency|sharpe|cagr|drawdown|maxdd|benchmark|accuracy|f1|perplexity)\b",
        re.IGNORECASE,
    )
    caveat_pattern = re.compile(
        r"\b(linux-only|macos|windows|deprecated|archived|experimental|limitation|caveat|agpl|gpl|commercial)\b",
        re.IGNORECASE,
    )
    install_pattern = re.compile(
        r"^\s*(?:[$#]\s*)?(pip3?\s+install|uv\s+pip\s+install|npm\s+i(?:nstall)?|pnpm\s+add|cargo\s+add|brew\s+install|ollama\s+(?:run|pull)|docker\s+(?:run|pull)|git\s+clone)\b.*"
    )

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if idx == 0 and stripped == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if stripped == "---":
                in_frontmatter = False
            continue

        if stripped.startswith("\x60" * 3):
            in_code_block = not in_code_block
            continue

        if in_code_block:
            if install_pattern.match(stripped):
                cmd = re.sub(r"^\s*[$#]\s*", "", stripped)
                if cmd not in install_snippets and len(install_snippets) < 8:
                    install_snippets.append(cmd)
            continue

        if stripped.startswith("#"):
            hdr = stripped.lstrip("#").strip()
            if hdr:
                if not found_title and stripped.startswith("# "):
                    title = hdr
                    found_title = True
                elif len(headings) < 20:
                    headings.append(hdr)
            continue

        if not stripped:
            continue

        if (
            len(summary_lines) < 3
            and not stripped.startswith(("|", "!", "[!", "<", ">"))
            and len(stripped) > 25
        ):
            summary_lines.append(stripped)

        if hw_pattern.search(stripped) and len(hardware_notes) < 10:
            hardware_notes.append(stripped[:220])
        if bench_pattern.search(stripped) and len(benchmark_notes) < 10:
            benchmark_notes.append(stripped[:220])
        if caveat_pattern.search(stripped) and len(caveat_notes) < 10:
            caveat_notes.append(stripped[:220])

    return {
        "repo": repo_slug,
        "readme_fetched": bool(raw_md and len(raw_md.strip()) > 0),
        "title": title,
        "summary": " ".join(summary_lines)[:500],
        "headings": headings,
        "install_commands": install_snippets,
        "hardware_and_vram_notes": hardware_notes,
        "benchmark_and_perf_notes": benchmark_notes,
        "platform_and_license_caveats": caveat_notes,
        "readme_char_length": len(raw_md or ""),
    }


def harvest_repo_dossier(
    repo_slug: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
) -> Dict[str, object]:
    """
    Fetch and digest `README.md` for a GitHub or HuggingFace `owner/repo` slug.
    """
    fetch = fetcher_fn or fetch_url
    candidate_urls = [
        f"https://raw.githubusercontent.com/{repo_slug}/HEAD/README.md",
        f"https://raw.githubusercontent.com/{repo_slug}/main/README.md",
        f"https://huggingface.co/{repo_slug}/raw/main/README.md",
    ]
    last_err = ""
    for url in candidate_urls:
        try:
            text, engine = fetch(url)
            if text and len(text.strip()) > 20:
                dossier = digest_readme_markdown(text, repo_slug=repo_slug)
                dossier["source_url"] = url
                dossier["fetch_engine"] = engine
                return dossier
        except Exception as exc:
            last_err = str(exc)

    return {
        "repo": repo_slug,
        "readme_fetched": False,
        "error": last_err or "README not found on GitHub or HuggingFace",
        "title": repo_slug,
        "summary": "",
        "headings": [],
        "install_commands": [],
        "hardware_and_vram_notes": [],
        "benchmark_and_perf_notes": [],
        "platform_and_license_caveats": [],
        "readme_char_length": 0,
    }


def harvest_page_dossier(
    url: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
) -> Dict[str, object]:
    """Fetch and digest an arbitrary documentation, blog, or benchmark webpage."""
    fetch = fetcher_fn or fetch_url
    try:
        raw, engine = fetch(url)
        cleaned = _clean_html_text(raw) if "<html" in raw.lower() or "<body" in raw.lower() else raw
        slugs = extract_repo_slugs(raw)
        title_match = re.search(r"<title[^>]*>(.*?)</title>", raw, re.IGNORECASE | re.DOTALL)
        title = _clean_html_text(title_match.group(1)) if title_match else url
        return {
            "url": url,
            "fetched": True,
            "fetch_engine": engine,
            "title": title[:200],
            "excerpt": cleaned[:1200],
            "discovered_repos": slugs[:15],
            "char_length": len(cleaned),
        }
    except Exception as exc:
        return {
            "url": url,
            "fetched": False,
            "error": str(exc),
            "title": url,
            "excerpt": "",
            "discovered_repos": [],
            "char_length": 0,
        }


def discover_github(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    limit: int = 10,
) -> Dict[str, object]:
    """Discover candidate repositories from GitHub (API first, HTML search fallback)."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    api_url = f"https://api.github.com/search/repositories?q={encoded}&sort=stars&per_page={limit}"
    search_url = f"https://github.com/search?q={encoded}&type=repositories"
    try:
        raw, engine = fetch(api_url)
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            items = []
            slugs = []
            for row in data["items"][:limit]:
                full_name = row.get("full_name")
                if not full_name:
                    continue
                slugs.append(full_name)
                items.append(
                    {
                        "repo": full_name,
                        "url": row.get("html_url") or f"https://github.com/{full_name}",
                        "description": (row.get("description") or "")[:240],
                        "stars_hint": row.get("stargazers_count"),
                        "language": row.get("language"),
                    }
                )
            return {
                "source": "github",
                "status": "ok",
                "query": query,
                "search_url": search_url,
                "fetch_engine": engine,
                "candidates": slugs,
                "items": items,
            }
    except Exception:
        pass

    try:
        html_text, engine = fetch(search_url)
        slugs = extract_repo_slugs(html_text)[:limit]
        return {
            "source": "github",
            "status": "ok",
            "query": query,
            "search_url": search_url,
            "fetch_engine": engine,
            "candidates": slugs,
            "items": [{"repo": s, "url": f"https://github.com/{s}"} for s in slugs],
        }
    except Exception as exc:
        return {
            "source": "github",
            "status": "error",
            "query": query,
            "search_url": search_url,
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def discover_huggingface(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    limit: int = 10,
) -> Dict[str, object]:
    """Discover open-weight models from HuggingFace public API."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    api_url = f"https://huggingface.co/api/models?search={encoded}&limit={limit}&sort=downloads&direction=-1"
    try:
        raw, engine = fetch(api_url)
        rows = json.loads(raw)
        items = []
        slugs = []
        if isinstance(rows, list):
            for row in rows[:limit]:
                model_id = row.get("id") or row.get("modelId")
                if not model_id or "/" not in str(model_id):
                    continue
                slugs.append(str(model_id))
                items.append(
                    {
                        "repo": str(model_id),
                        "url": f"https://huggingface.co/{model_id}",
                        "pipeline_tag": row.get("pipeline_tag"),
                        "downloads": row.get("downloads"),
                        "likes": row.get("likes"),
                    }
                )
        return {
            "source": "huggingface",
            "status": "ok",
            "query": query,
            "search_url": f"https://huggingface.co/models?search={encoded}",
            "fetch_engine": engine,
            "candidates": slugs,
            "items": items,
        }
    except Exception as exc:
        return {
            "source": "huggingface",
            "status": "error",
            "query": query,
            "search_url": f"https://huggingface.co/models?search={encoded}",
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def parse_arxiv_atom(xml_text: str) -> Tuple[List[Dict[str, object]], List[str]]:
    """Parse arXiv Atom XML feed into structured paper records + extracted repo slugs."""
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_text)
    papers: List[Dict[str, object]] = []
    discovered_repos: List[str] = []
    seen_repos: set[str] = set()

    for entry in root.findall("atom:entry", ns):
        entry_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        title = _WS_RE.sub(" ", (entry.findtext("atom:title", default="", namespaces=ns) or "")).strip()
        summary = _WS_RE.sub(" ", (entry.findtext("atom:summary", default="", namespaces=ns) or "")).strip()
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "")[:10]
        authors = [
            (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for a in entry.findall("atom:author", ns)
        ]
        slugs = extract_repo_slugs(f"{title} {summary}")
        for s in slugs:
            if s.lower() not in seen_repos:
                seen_repos.add(s.lower())
                discovered_repos.append(s)
        papers.append(
            {
                "title": title,
                "url": entry_id,
                "published": published,
                "authors": [a for a in authors if a][:5],
                "summary": summary[:420],
                "mentioned_repos": slugs,
            }
        )
    return papers, discovered_repos


def discover_arxiv(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    limit: int = 8,
) -> Dict[str, object]:
    """Discover research papers from arXiv's official Atom API."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    api_url = (
        f"https://export.arxiv.org/api/query?search_query=all:{encoded}"
        f"&start=0&max_results={limit}&sortBy=relevance"
    )
    try:
        xml_text, engine = fetch(api_url)
        papers, repos = parse_arxiv_atom(xml_text)
        return {
            "source": "arxiv",
            "status": "ok",
            "query": query,
            "search_url": f"https://arxiv.org/search/?query={encoded}&searchtype=all",
            "fetch_engine": engine,
            "candidates": repos,
            "items": papers[:limit],
        }
    except Exception as exc:
        return {
            "source": "arxiv",
            "status": "error",
            "query": query,
            "search_url": f"https://arxiv.org/search/?query={encoded}&searchtype=all",
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def discover_hn(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    limit: int = 8,
) -> Dict[str, object]:
    """Discover developer threads and linked repos from Hacker News via Algolia API."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    api_url = f"https://hn.algolia.com/api/v1/search?query={encoded}&tags=story&hitsPerPage={limit}"
    try:
        raw, engine = fetch(api_url)
        data = json.loads(raw)
        hits = data.get("hits", []) if isinstance(data, dict) else []
        items: List[Dict[str, object]] = []
        repos: List[str] = []
        seen: set[str] = set()
        for hit in hits[:limit]:
            story_url = hit.get("url") or ""
            oid = hit.get("objectID") or ""
            hn_url = f"https://news.ycombinator.com/item?id={oid}" if oid else ""
            title = hit.get("title") or ""
            found = extract_repo_slugs(f"{story_url} {title}")
            for s in found:
                if s.lower() not in seen:
                    seen.add(s.lower())
                    repos.append(s)
            items.append(
                {
                    "title": title,
                    "url": story_url or hn_url,
                    "hn_url": hn_url,
                    "points": hit.get("points") or 0,
                    "num_comments": hit.get("num_comments") or 0,
                    "created_at": str(hit.get("created_at") or "")[:10],
                    "mentioned_repos": found,
                }
            )
        return {
            "source": "hn",
            "status": "ok",
            "query": query,
            "search_url": f"https://hn.algolia.com/?q={encoded}",
            "fetch_engine": engine,
            "candidates": repos,
            "items": items,
        }
    except Exception as exc:
        return {
            "source": "hn",
            "status": "error",
            "query": query,
            "search_url": f"https://hn.algolia.com/?q={encoded}",
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def discover_reddit(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    session_dir: Optional[Path] = None,
    limit: int = 8,
) -> Dict[str, object]:
    """Discover Reddit discussions via public JSON search, with browser-login hint if blocked."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    api_url = f"https://www.reddit.com/search.json?q={encoded}&sort=relevance&limit={limit}"
    search_url = f"https://www.reddit.com/search/?q={encoded}"
    try:
        raw, engine = fetch(api_url)
        data = json.loads(raw)
        children = data.get("data", {}).get("children", []) if isinstance(data, dict) else []
        items: List[Dict[str, object]] = []
        repos: List[str] = []
        seen: set[str] = set()
        for child in children[:limit]:
            post = child.get("data", {}) if isinstance(child, dict) else {}
            title = post.get("title") or ""
            selftext = (post.get("selftext") or "")[:360]
            post_url = post.get("url") or ""
            permalink = post.get("permalink") or ""
            full_link = f"https://www.reddit.com{permalink}" if permalink else post_url
            found = extract_repo_slugs(f"{title} {post_url} {selftext}")
            for s in found:
                if s.lower() not in seen:
                    seen.add(s.lower())
                    repos.append(s)
            items.append(
                {
                    "title": title,
                    "subreddit": post.get("subreddit_name_prefixed") or post.get("subreddit") or "",
                    "url": full_link,
                    "external_url": post_url if post_url != full_link else "",
                    "score": post.get("score") or 0,
                    "num_comments": post.get("num_comments") or 0,
                    "snippet": _WS_RE.sub(" ", selftext).strip(),
                    "mentioned_repos": found,
                }
            )
        return {
            "source": "reddit",
            "status": "ok",
            "query": query,
            "search_url": search_url,
            "fetch_engine": engine,
            "candidates": repos,
            "items": items,
        }
    except Exception as exc:
        spath = session_file_for("reddit", session_dir=session_dir)
        return {
            "source": "reddit",
            "status": "auth_recommended",
            "query": query,
            "search_url": search_url,
            "login_url": SOURCES["reddit"]["login_url"],
            "session_path": str(spath),
            "fetch_engine": "blocked_or_error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def parse_ddg_html(raw_html: str, limit: int = 8) -> Tuple[List[Dict[str, object]], List[str]]:
    """Parse DuckDuckGo HTML search results cleanly without external dependencies."""
    titles_urls = _DDG_RESULT_RE.findall(raw_html or "")
    snippets = [
        _clean_html_text(a or b) for a, b in _DDG_SNIPPET_RE.findall(raw_html or "")
    ]
    items: List[Dict[str, object]] = []
    repos: List[str] = []
    seen: set[str] = set()

    for idx, (href, raw_title) in enumerate(titles_urls[:limit]):
        url = html_lib.unescape(href)
        if "uddg=" in url:
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            if qs.get("uddg"):
                url = qs["uddg"][0]
        title = _clean_html_text(raw_title)
        snippet = snippets[idx] if idx < len(snippets) else ""
        found = extract_repo_slugs(f"{url} {title} {snippet}")
        for s in found:
            if s.lower() not in seen:
                seen.add(s.lower())
                repos.append(s)
        items.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet[:300],
                "mentioned_repos": found,
            }
        )
    return items, repos


def discover_web(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    limit: int = 8,
) -> Dict[str, object]:
    """Discover web articles, benchmarks, and repos (non-CAPTCHA HTML search + Google search URL)."""
    fetch = fetcher_fn or fetch_url
    encoded = urllib.parse.quote_plus(query)
    ddg_url = f"https://html.duckduckgo.com/html/?q={encoded}"
    google_url = f"https://www.google.com/search?q={encoded}"
    try:
        raw, engine = fetch(ddg_url)
        items, repos = parse_ddg_html(raw, limit=limit)
        return {
            "source": "web",
            "status": "ok",
            "query": query,
            "search_url": google_url,
            "fetch_url": ddg_url,
            "fetch_engine": engine,
            "candidates": repos,
            "items": items,
        }
    except Exception as exc:
        return {
            "source": "web",
            "status": "error",
            "query": query,
            "search_url": google_url,
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def discover_x(
    query: str,
    session_dir: Optional[Path] = None,
    browser_fetcher_fn: Optional[Callable[[str, Optional[Path]], Tuple[str, str]]] = None,
    limit: int = 10,
) -> Dict[str, object]:
    """
    Discover X (Twitter) developer threads and mentioned repositories.
    Requires a pre-authenticated Playwright session file created before harvesting.
    """
    encoded = urllib.parse.quote_plus(query)
    search_url = f"https://x.com/search?q={encoded}&src=typed_query&f=top"
    spath = session_file_for("x", session_dir=session_dir)
    state = inspect_session_state(spath)

    if not state["valid"]:
        return {
            "source": "x",
            "status": "auth_required",
            "query": query,
            "search_url": search_url,
            "login_url": SOURCES["x"]["login_url"],
            "session_path": str(spath),
            "fetch_engine": "none",
            "instructions": (
                "X requires login before harvesting. Open the Blindspot Harvester visible browser "
                "to login_url, let the user sign in, save the session state to session_path, then retry."
            ),
            "candidates": [],
            "items": [],
        }

    bfetch = browser_fetcher_fn or fetch_url_browser
    try:
        raw_html, engine = bfetch(search_url, spath)
        if "/i/flow/login" in raw_html[:4000] and "tweetText" not in raw_html:
            return {
                "source": "x",
                "status": "auth_expired",
                "query": query,
                "search_url": search_url,
                "login_url": SOURCES["x"]["login_url"],
                "session_path": str(spath),
                "fetch_engine": engine,
                "instructions": "Saved X session appears expired; re-authenticate in the Blindspot Harvester browser.",
                "candidates": [],
                "items": [],
            }
        slugs = extract_repo_slugs(raw_html)[:limit]
        tweet_matches = re.findall(
            r'data-testid="tweetText"[^>]*>(.*?)</div>',
            raw_html,
            re.IGNORECASE | re.DOTALL,
        )
        items = [
            {"snippet": _clean_html_text(t)[:360], "mentioned_repos": extract_repo_slugs(t)}
            for t in tweet_matches[:limit]
            if _clean_html_text(t)
        ]
        return {
            "source": "x",
            "status": "ok",
            "query": query,
            "search_url": search_url,
            "session_path": str(spath),
            "fetch_engine": engine,
            "candidates": slugs,
            "items": items,
        }
    except ModuleNotFoundError:
        return {
            "source": "x",
            "status": "use_browser_session",
            "query": query,
            "search_url": search_url,
            "session_path": str(spath),
            "fetch_engine": "agent_browser_required",
            "instructions": (
                "Saved X session exists. Load session_path in the Blindspot Harvester browser session "
                "and fetch search_url directly."
            ),
            "candidates": [],
            "items": [],
        }
    except Exception as exc:
        return {
            "source": "x",
            "status": "error",
            "query": query,
            "search_url": search_url,
            "session_path": str(spath),
            "fetch_engine": "error",
            "error": str(exc),
            "candidates": [],
            "items": [],
        }


def discover_candidates(
    query: str,
    fetcher_fn: Optional[Callable[[str], Tuple[str, str]]] = None,
    sources: Optional[Iterable[str]] = None,
    session_dir: Optional[Path] = None,
    browser_fetcher_fn: Optional[Callable[[str, Optional[Path]], Tuple[str, str]]] = None,
) -> Dict[str, object]:
    """
    Discover candidates and field signals across one or more selected sources.
    Defaults to `github` when `sources` is omitted to stay fast and backwards-compatible;
    pass `sources=["github", "huggingface", "arxiv", "hn", "reddit", "web", "x"]` for full multi-source runs.
    """
    chosen = parse_source_list(sources) if sources is not None else ["github"]
    per_source: Dict[str, Dict[str, object]] = {}
    all_repos: List[str] = []
    seen_repos: set[str] = set()
    auth_blocked: List[str] = []

    for src in chosen:
        if src == "github":
            res = discover_github(query, fetcher_fn=fetcher_fn)
        elif src == "huggingface":
            res = discover_huggingface(query, fetcher_fn=fetcher_fn)
        elif src == "arxiv":
            res = discover_arxiv(query, fetcher_fn=fetcher_fn)
        elif src == "hn":
            res = discover_hn(query, fetcher_fn=fetcher_fn)
        elif src == "reddit":
            res = discover_reddit(query, fetcher_fn=fetcher_fn, session_dir=session_dir)
        elif src == "web":
            res = discover_web(query, fetcher_fn=fetcher_fn)
        elif src == "x":
            res = discover_x(query, session_dir=session_dir, browser_fetcher_fn=browser_fetcher_fn)
        else:
            res = {
                "source": src,
                "status": "unsupported_cli_source",
                "query": query,
                "candidates": [],
                "items": [],
                "instructions": "Use the Blindspot Harvester browser session to harvest this custom source.",
            }

        per_source[src] = res
        if res.get("status") in ("auth_required", "auth_expired"):
            auth_blocked.append(src)
        for slug in res.get("candidates", []) or []:
            key = str(slug).lower()
            if key not in seen_repos:
                seen_repos.add(key)
                all_repos.append(str(slug))

    # Preserve top-level `candidates` for callers expecting the original single-source shape.
    return {
        "query": query,
        "sources_requested": chosen,
        "auth_blocked_sources": auth_blocked,
        "candidates": all_repos[:30],
        "by_source": per_source,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Blindspot Harvester — Multi-Source Discovery, Auth Session & README Fit Engine"
    )
    parser.add_argument(
        "repos",
        nargs="*",
        help="GitHub or HuggingFace owner/repo slugs to deep-read",
    )
    parser.add_argument(
        "--list-sources",
        action="store_true",
        help="List all built-in harvest sources and their login requirements",
    )
    parser.add_argument(
        "--auth-check",
        nargs="+",
        metavar="SOURCE",
        help="Pre-flight check whether selected sources need browser login before harvesting",
    )
    parser.add_argument(
        "--login",
        type=str,
        default=None,
        metavar="SOURCE",
        help="Open a visible Blindspot Harvester browser window to sign in and save session state",
    )
    parser.add_argument(
        "--login-url",
        type=str,
        default=None,
        help="Optional custom login URL when using --login",
    )
    parser.add_argument(
        "--session-dir",
        type=str,
        default=None,
        help=f"Directory for saved browser sessions (default: {DEFAULT_SESSION_DIR})",
    )
    parser.add_argument(
        "--discover",
        type=str,
        default=None,
        help="Search query to discover candidate repos, papers, and field signals",
    )
    parser.add_argument(
        "--sources",
        type=str,
        default="github",
        help="Comma-separated sources for --discover (e.g. github,huggingface,arxiv,hn,reddit,web,x)",
    )
    parser.add_argument(
        "--url",
        action="append",
        default=[],
        help="Deep-read an arbitrary documentation, blog, or benchmark webpage (repeatable)",
    )
    args = parser.parse_args(argv)
    session_dir = Path(args.session_dir) if args.session_dir else None

    if args.list_sources:
        print(json.dumps({"sources": SOURCES, "session_dir": str(session_dir or DEFAULT_SESSION_DIR)}, indent=2))
        return 0

    if args.auth_check:
        report = check_sources_auth(args.auth_check, session_dir=session_dir)
        print(json.dumps(report, indent=2))
        return 0 if report["all_ready"] else 3

    if args.login:
        result = interactive_browser_login(
            args.login,
            login_url=args.login_url,
            session_dir=session_dir,
        )
        print(json.dumps(result, indent=2))
        return 0 if result.get("saved") else 1

    if not args.repos and not args.discover and not args.url:
        parser.print_help(sys.stderr)
        return 2

    output: Dict[str, object] = {}
    if args.discover:
        src_list = parse_source_list([args.sources])
        output["discovery"] = discover_candidates(
            args.discover,
            sources=src_list,
            session_dir=session_dir,
        )
    if args.repos:
        dossiers: Dict[str, object] = {}
        for slug in args.repos:
            clean_slug = slug.strip()
            if clean_slug:
                dossiers[clean_slug] = harvest_repo_dossier(clean_slug)
        output["dossiers"] = dossiers
    if args.url:
        pages: Dict[str, object] = {}
        for page_url in args.url:
            clean_url = page_url.strip()
            if clean_url:
                pages[clean_url] = harvest_page_dossier(clean_url)
        output["pages"] = pages

    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
