#!/usr/bin/env python3
"""Render a component-harvest dashboard from a ranking spec plus verified GitHub metadata.

The split matters: **you write the judgement, this writes the facts.** The spec file holds the rankings and
the reasoning — which candidate sits where, why, and what would promote it — while every number on the page
comes from `verify_repos.py`, which fetched it. A dashboard whose star counts were recalled looks identical to
one whose star counts are real, which is exactly why the two have to come from different places.

Usage:
    python3 verify_repos.py owner/a owner/b ... > verified.json
    python3 build_dashboard.py harvest.json verified.json out.html [template.html]

The page's look lives in `assets/dashboard_template.html`, not in this file, so a dashboard comes out
consistent every run instead of being reinvented — and so it can be reskinned by editing HTML rather than
Python. Placeholders in it are $-style: $title $subtitle $target $components $ranked $consult $signals
$excluded $checked $sources_note $chips $sections.

Spec format (`harvest.json`):

    {
      "title": "Project component harvest",
      "subtitle": "Ranked open-source candidates for each part.",
      "target_stack": "Rust · Tauri · Apple Silicon, local-first",
      "sources_used": ["GitHub", "HuggingFace", "arXiv", "Hacker News", "Reddit", "X"],
      "components": [
        {
          "id": "queue",
          "title": "Durable task queue",
          "job": "One queue across projects that survives a reboot.",
          "ranked": [
            {"repo": "owner/name",
             "why":     "the trade-off that puts it at this position",
             "promote": "the condition under which the user should switch to it",
             "fit":     "how it sits in the target stack"}
          ],
          "consult": [
            {"repo": "owner/name",
             "why_not": "why it cannot be adopted",
             "take": "what specifically to extract, and from where"},
            {"title": "arXiv 2601.01234 — Paper title",
             "source": "arXiv",
             "url": "https://arxiv.org/abs/2601.01234",
             "why_not": "research paper, not a drop-in library",
             "take": "Algorithm 2's retry back-off schedule"}
          ],
          "signals": [
            {"source": "Reddit",
             "title": "r/rust — Real-world SQLite queue gotchas",
             "url": "https://www.reddit.com/r/rust/comments/example",
             "takeaway": "WAL checkpoints stall under concurrent writes unless batched."}
          ],
          "excluded": [{"name": "owner/name or a non-repo option", "why": "reason"}]
        }
      ]
    }

Rank at least three deep. A component with one survivor is a component with no fallback, and the whole point
of the list is that when the first choice hits a wall the second is already evaluated.

`consult` is for candidates that cannot be adopted but are still worth reading — an AGPL product, an archived
project, a commercially licensed model, or a research paper. Each needs a specific extraction target, because
"worth a look" is a note nobody actions. `signals` holds field intelligence from Reddit, X, Hacker News, arXiv,
or web write-ups. `excluded` is then the genuinely small category: wrong problem, or nothing to take.

A `repo` the verifier could not confirm still renders — labelled `unverified`, with no invented numbers. A
repo that has been renamed shows the slug it moved from, because a stale slug in someone's notes is how a
dead reference survives for years.

Standard library only.
"""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from string import Template
from urllib.parse import urlparse
from verify_repos import slug as repository_slug


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def safe_http_url(url: str) -> str | None:
    """Allow only http(s) URLs with a host; reject javascript:, data:, and malformed hrefs."""
    raw = (url or "").strip()
    if not raw:
        return None
    parsed = urlparse(raw)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return raw
    return None


def license_label(row):
    return row.get("license") or row.get("license_note") or "no licence detected"


def repo_link(row):
    # Never trust supplied hrefs: a dashboard is executable HTML opened by the user.
    return "https://github.com/" + repository_slug(row["repo"])


def index(verified: list) -> dict:
    """Look-up by canonical name *and* by the slug asked for, so renames resolve either way."""
    out = {}
    for row in verified:
        if (isinstance(row, dict) and row.get("verified") is True and
                isinstance(row.get("repo"), str) and repository_slug(row["repo"]) and
                type(row.get("stars")) is int and row["stars"] >= 0):
            row = dict(row)
            row["repo"] = repository_slug(row["repo"])
            row["freshness"] = row.get("freshness") if row.get("freshness") in ("active", "maintained", "stale", "unknown") else "unknown"
            out.setdefault(row["repo"].lower(), row)
            alias = repository_slug(row.get("input", ""))
            if alias:
                out.setdefault(alias.lower(), row)
    return out


def candidate_html(rank: int, entry: dict, repos: dict) -> str:
    slug = entry.get("repo", "")
    row = repos.get((repository_slug(slug) or slug).lower())
    why = esc(entry.get("why", ""))
    promote = esc(entry.get("promote", ""))
    fit = esc(entry.get("fit", ""))

    if not row:
        return f"""<li class="cand"><div class="rank">{rank}</div><div class="body">
        <div class="name">{esc(slug)} <span class="badge warn">unverified</span></div>
        <p class="why"><b>Why {rank}:</b> {why}</p>
        {f'<p class="promote"><b>Promote when:</b> {promote}</p>' if promote else ''}
        {f'<p class="fit"><b>Fit:</b> {fit}</p>' if fit else ''}
        </div></li>"""

    renamed = row["repo"].lower() != slug.lower()
    licence = license_label(row)
    badges = [
        f'<span class="badge {row["freshness"]}">{row["freshness"]} · {esc((row.get("pushed_at") or "")[:10])}</span>',
        f'<span class="badge {"warn" if not row.get("license") else ""}">{esc(licence)}</span>',
    ]
    if row.get("archived"):
        badges.insert(0, '<span class="badge bad">archived</span>')
    moved = f'<span class="badge warn">moved from {esc(slug)}</span>' if renamed else ""

    return f"""<li class="cand"><div class="rank">{rank}</div><div class="body">
      <div class="name"><a href="{esc(repo_link(row))}" target="_blank" rel="noopener">{esc(row['repo'])}</a>{moved}</div>
      <div class="facts"><span class="stat"><b>{row['stars']:,}</b> stars</span>
        {''.join(badges)}<span class="lang">{esc(row.get('language') or '—')}</span></div>
      <p class="desc">{esc(row.get('description') or '')}</p>
      <p class="why"><b>Why {rank}:</b> {why}</p>
      {f'<p class="promote"><b>Promote when:</b> {promote}</p>' if promote else ''}
      {f'<p class="fit"><b>Fit:</b> {fit}</p>' if fit else ''}
    </div></li>"""


def consult_html(entry: dict, repos: dict) -> str:
    """A candidate that cannot be adopted but is worth reading, with the extraction named.

    Supports verified GitHub repos (`repo`) as well as non-repo references such as arXiv papers
    (`title` + safe `url` + optional `source` badge).
    """
    slug = entry.get("repo", "")
    row = repos.get((repository_slug(slug) or slug).lower()) if slug else None
    if row:
        head = (f'<a href="{esc(repo_link(row))}" target="_blank" rel="noopener">{esc(row["repo"])}</a>'
                f'<span class="badge">{row["stars"]:,} ★</span>'
                f'<span class="badge {"warn" if not row.get("license") else ""}">'
                f'{esc(license_label(row))}</span>'
                + ('<span class="badge bad">archived</span>' if row.get("archived") else ""))
    elif slug:
        head = esc(slug) + ' <span class="badge warn">unverified</span>'
    else:
        label = esc(entry.get("title") or entry.get("name") or "Untitled reference")
        href = safe_http_url(entry.get("url", ""))
        src = entry.get("source")
        src_badge = f'<span class="badge">{esc(src)}</span>' if src else ""
        head = (f'<a href="{esc(href)}" target="_blank" rel="noopener">{label}</a>{src_badge}'
                if href else f'{label}{src_badge}')

    return (f'<li><div class="cname">{head}</div>'
            f'<p class="whynot"><b>Cannot adopt:</b> {esc(entry.get("why_not", ""))}</p>'
            f'<p class="take"><b>Take:</b> {esc(entry.get("take", ""))}</p></li>')


def signal_html(entry: dict) -> str:
    """Render one field-intelligence signal (Reddit, X, HN, arXiv, Web) with safe URL validation."""
    source = esc(entry.get("source") or "Web")
    title = esc(entry.get("title") or entry.get("url") or "Field note")
    href = safe_http_url(entry.get("url", ""))
    takeaway = esc(entry.get("takeaway") or entry.get("summary") or "")
    head = (f'<span class="badge sig-src">{source}</span>'
            + (f'<a href="{esc(href)}" target="_blank" rel="noopener">{title}</a>' if href else title))
    note = f'<p class="sig-note">{takeaway}</p>' if takeaway else ""
    return f'<li><div class="sname">{head}</div>{note}</li>'


#: The page's look lives here rather than in this file, so it can be reskinned without touching Python — and
#: so every project's dashboard comes out looking the same instead of being reinvented per run.
DEFAULT_TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "dashboard_template.html"


def load_template(path: Path | None = None) -> str:
    chosen = Path(path) if path else DEFAULT_TEMPLATE
    if not chosen.is_file():
        raise SystemExit(f"template not found: {chosen}")
    return chosen.read_text(encoding="utf-8")


def build(spec: dict, verified: list, template_path: Path | None = None) -> str:
    repos = index(verified)
    dates = sorted({str(r.get("checked_at") or "date unknown") for r in repos.values()})
    checked = ", ".join(dates) if dates else "unverified"

    sections, ranked_total, excluded_total, consult_total, signals_total = [], 0, 0, 0, 0
    for comp in spec.get("components", []):
        ranked = comp.get("ranked", [])
        excluded = comp.get("excluded", [])
        ranked_total += len(ranked)
        excluded_total += len(excluded)

        items = "\n".join(candidate_html(i + 1, e, repos) for i, e in enumerate(ranked))

        consult = comp.get("consult", [])
        consult_total += len(consult)
        consult_block = ""
        if consult:
            rows = "\n".join(consult_html(c, repos) for c in consult)
            consult_block = (f'<details class="consult" open><summary>Cannot adopt, worth reading — '
                             f'{len(consult)}</summary><ul>{rows}</ul></details>')

        signals = comp.get("signals", [])
        signals_total += len(signals)
        signals_block = ""
        if signals:
            rows = "\n".join(signal_html(s) for s in signals)
            signals_block = (f'<details class="signals" open><summary>Field signals — '
                             f'{len(signals)}</summary><ul>{rows}</ul></details>')

        block = ""
        if excluded:
            rows = "\n".join(
                f"<li><b>{esc(e.get('name',''))}</b> — {esc(e.get('why',''))}</li>" for e in excluded)
            block = (f'<details class="excluded"><summary>Excluded — {len(excluded)}</summary>'
                     f"<ul>{rows}</ul></details>")

        sections.append(f"""<section class="component" data-id="{esc(comp.get('id',''))}">
          <header><h2>{esc(comp.get('title',''))}</h2>
          <p class="job">{esc(comp.get('job',''))}</p>
          <span class="depth">{len(ranked)} ranked</span></header>
          <ol class="cands">{items}</ol>{consult_block}{signals_block}{block}</section>""")

    chips = "\n".join(
        # `type` and `aria-pressed` on every generated chip, not just the hardcoded "All":
        # without them a screen reader hears "button" with no state, while a sighted reader sees
        # the active filter from a CSS class. The template's click handler keeps them in sync.
        f'<button class="chip" type="button" aria-pressed="false" '
        f'data-filter="{esc(c.get("id",""))}">{esc(c.get("title",""))}</button>'
        for c in spec.get("components", []))

    sources_used = spec.get("sources_used") or []
    sources_note = (
        f" Harvest sources: {esc(', '.join(str(s) for s in sources_used if str(s).strip()))}."
        if isinstance(sources_used, list) and any(str(s).strip() for s in sources_used)
        else ""
    )

    return Template(load_template(template_path)).safe_substitute(
        title=esc(spec.get("title", "Component harvest")),
        subtitle=esc(spec.get("subtitle", "")),
        target=esc(spec.get("target_stack", "")),
        components=len(spec.get("components", [])),
        ranked=ranked_total, excluded=excluded_total, consult=consult_total,
        signals=signals_total,
        checked=esc(checked), sources_note=sources_note, chips=chips, sections="\n".join(sections))


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    verified = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    out = Path(argv[3])
    template = Path(argv[4]) if len(argv) > 4 else None
    out.write_text(build(spec, verified, template), encoding="utf-8")

    thin = [c.get("title") for c in spec.get("components", []) if len(c.get("ranked", [])) < 3]
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")
    if thin:
        print(f"\n{len(thin)} component(s) ranked fewer than three deep — these have no real fallback, "
              f"say so in the summary:", file=sys.stderr)
        for name in thin:
            print(f"  {name}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
