import contextlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_repos as vr
import build_dashboard as bd
import blindspot_harvester as bh


class DOM(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.elements, self.words = [], []
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))
    def handle_data(self, data):
        self.words.append(data)


class Helpers(unittest.TestCase):
    def row(self):
        return {'input': 'owner/old', 'repo': 'owner/new', 'verified': True, 'stars': 3,
                'freshness': 'active', 'html_url': 'javascript:alert(1)', 'license': None,
                'license_note': 'present but unrecognised — read it', 'checked_at': '2026-09-23'}

    def test_slug_rejects_unrelated_urls_and_partial_matches(self):
        for bad in ('https://evil.test/owner/repo', 'prefix owner/repo', '/owner/repo', 'owner/..'):
            self.assertIsNone(vr.slug(bad))
        for good in ('owner/repo', 'https://github.com/owner/repo.git', 'git@github.com:owner/repo.git'):
            self.assertEqual(vr.slug(good), 'owner/repo')

    def test_strict_returns_failure_but_preserves_json(self):
        with patch.object(vr, 'verify', return_value={'input': 'x/y', 'verified': False}):
            for flags, expected in (([], 0), (['--strict'], 1)):
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(vr.main(['verify', *flags, 'x/y']), expected)
                self.assertFalse(json.loads(out.getvalue())[0]['verified'])

    def test_empty_input_file_is_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'repos'
            p.write_text('# nothing\n')
            with self.assertRaises(SystemExit) as e, contextlib.redirect_stderr(io.StringIO()):
                vr.main(['verify', '--strict', '--file', str(p)])
            self.assertEqual(e.exception.code, 2)

    def test_malformed_api_payload_never_verified(self):
        for payload in ([], {}, {'full_name': 'x/y'}, {'message': 'error'}):
            with patch.object(vr, '_via_gh', return_value=payload), patch.object(vr, '_via_http', return_value=(payload, '')):
                self.assertFalse(vr.verify('x/y')['verified'])

    def test_realistic_metadata_and_unrecognized_license(self):
        payload = {'full_name': 'owner/new', 'stargazers_count': 2, 'forks_count': 1,
                   'open_issues_count': 0, 'archived': False, 'license': {'spdx_id': 'NOASSERTION'}}
        with patch.object(vr, '_via_gh', return_value=payload):
            row = vr.verify('owner/old')
        self.assertTrue(row['verified'])
        self.assertIsNone(row['license'])
        self.assertEqual(row['html_url'], 'https://github.com/owner/new')
        self.assertIn('unrecognised', row['license_note'])

    def test_html_preserves_license_and_ignores_executable_urls(self):
        row = self.row()
        row['freshness'] = 'active" onclick="alert(1)'
        row['description'] = '<img src=x onerror=alert(1)>'
        rendered = bd.candidate_html(1, {'repo': 'owner/old', 'why': '<script>bad</script>'}, bd.index([row]))
        dom = DOM(rendered)
        links = [a['href'] for t, a in dom.elements if t == 'a']
        self.assertEqual(links, ['https://github.com/owner/new'])
        self.assertFalse(any(t in ('img', 'script') or 'onclick' in a for t, a in dom.elements))
        self.assertIn('present but unrecognised', ''.join(dom.words))

    def test_alias_full_url_resolves(self):
        repos = bd.index([self.row()])
        dom = DOM(bd.candidate_html(1, {'repo': 'https://github.com/owner/old'}, repos))
        self.assertTrue(any(t == 'a' for t, a in dom.elements))

    def test_unverified_consult_label_and_mixed_dates(self):
        self.assertIn('unverified', ''.join(DOM(bd.consult_html({'repo': 'x/y'}, {})).words))
        row = self.row()
        other = dict(row, repo='owner/second', input='owner/second', checked_at='2026-09-22')
        page = bd.build({'components': []}, [row, other])
        words = ''.join(DOM(page).words)
        self.assertIn('2026-09-22', words)
        self.assertIn('2026-09-23', words)

    def test_invalid_count_is_unverified_not_crash(self):
        row = dict(self.row(), stars=None)
        self.assertEqual(bd.index([row]), {})

    def test_blindspot_harvester_extracts_slugs_and_digests_readme(self):
        raw_html = (
            '<a href="https://github.com/langchain-ai/langgraph">LangGraph</a> '
            '<a href="https://github.com/topics/python">Topic</a> '
            '<a href="https://huggingface.co/mlx-community/whisper-large-v3-turbo">HF</a>'
        )
        slugs = bh.extract_repo_slugs(raw_html)
        self.assertEqual(slugs, ['langchain-ai/langgraph', 'mlx-community/whisper-large-v3-turbo'])

        sample_md = (
            "# Fast-Engine\n\nA fast engine for local inference.\n\n"
            "```bash\npip install fast-engine\n```\n"
            "Requires 6GB VRAM on RTX GPUs with Q5_K_M quantization.\n"
            "Achieves 65 tok/s throughput with low latency.\n"
            "Note: Linux-only kernel module.\n"
        )
        dossier = bh.harvest_repo_dossier('owner/fast-engine', fetcher_fn=lambda u: (sample_md, 'mock'))
        self.assertTrue(dossier['readme_fetched'])
        self.assertIn('pip install fast-engine', dossier['install_commands'])
        self.assertTrue(any('VRAM' in n for n in dossier['hardware_and_vram_notes']))
        self.assertTrue(any('tok/s' in n for n in dossier['benchmark_and_perf_notes']))
        self.assertTrue(any('Linux-only' in n for n in dossier['platform_and_license_caveats']))

    def test_auth_check_flags_missing_x_session_and_passes_when_saved(self):
        with tempfile.TemporaryDirectory() as d:
            sdir = Path(d)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = bh.main(['--auth-check', 'github', 'reddit', 'twitter', '--session-dir', str(sdir)])
            self.assertEqual(code, 3)
            report = json.loads(out.getvalue())
            self.assertFalse(report['all_ready'])
            self.assertEqual(report['login_needed'], ['x'])

            # Save a valid Playwright-compatible storage_state file for x
            (sdir / 'x.json').write_text(json.dumps({
                'cookies': [{'name': 'auth_token', 'value': 'dummy', 'domain': '.x.com', 'path': '/'}],
                'origins': [],
            }))
            out2 = io.StringIO()
            with contextlib.redirect_stdout(out2):
                code2 = bh.main(['--auth-check', 'github', 'x', '--session-dir', str(sdir)])
            self.assertEqual(code2, 0)
            report2 = json.loads(out2.getvalue())
            self.assertTrue(report2['all_ready'])
            self.assertEqual(report2['login_needed'], [])

    def test_multi_source_discovery_aggregates_repos_and_signals(self):
        arxiv_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<feed xmlns="http://www.w3.org/2005/Atom">'
            '<entry><id>http://arxiv.org/abs/2601.00001v1</id>'
            '<title>Fast Local Voice</title><published>2026-01-10T00:00:00Z</published>'
            '<author><name>Ada Lovelace</name></author>'
            '<summary>Code at https://github.com/acme/fast-voice for Apple Silicon.</summary>'
            '</entry></feed>'
        )
        hn_json = json.dumps({
            'hits': [{'objectID': '42', 'title': 'Show HN: Local Queue',
                      'url': 'https://github.com/acme/local-queue', 'points': 180,
                      'num_comments': 44, 'created_at': '2026-10-01T12:00:00Z'}]
        })
        reddit_json = json.dumps({
            'data': {'children': [{'data': {
                'title': 'Switching to acme/fast-voice on M3',
                'subreddit_name_prefixed': 'r/LocalLLaMA',
                'url': 'https://github.com/acme/fast-voice',
                'permalink': '/r/LocalLLaMA/comments/abc/switching/',
                'score': 95, 'num_comments': 21,
                'selftext': 'Works great, see https://github.com/acme/mlx-helper too.'
            }}]}
        })
        ddg_html = (
            '<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fbench">Bench</a>'
            '<a class="result__snippet">Compared https://github.com/acme/bench-tool on macOS</a>'
        )
        gh_json = json.dumps({'items': [{'full_name': 'acme/gh-pick', 'stargazers_count': 500, 'language': 'Rust'}]})
        hf_json = json.dumps([{'id': 'acme/voice-model-gguf', 'downloads': 9000, 'likes': 42}])

        def mock_fetch(url):
            if 'api.github.com' in url:
                return gh_json, 'mock'
            if 'huggingface.co/api' in url:
                return hf_json, 'mock'
            if 'export.arxiv.org' in url:
                return arxiv_xml, 'mock'
            if 'hn.algolia.com' in url:
                return hn_json, 'mock'
            if 'reddit.com' in url:
                return reddit_json, 'mock'
            if 'duckduckgo.com' in url:
                return ddg_html, 'mock'
            raise RuntimeError(f'unexpected url {url}')

        with tempfile.TemporaryDirectory() as d:
            sdir = Path(d)
            res = bh.discover_candidates(
                'local voice',
                fetcher_fn=mock_fetch,
                sources=['github', 'huggingface', 'arxiv', 'hn', 'reddit', 'google', 'x'],
                session_dir=sdir,
            )
            self.assertEqual(res['auth_blocked_sources'], ['x'])
            self.assertEqual(res['by_source']['x']['status'], 'auth_required')
            for expected_slug in ('acme/gh-pick', 'acme/voice-model-gguf', 'acme/fast-voice',
                                  'acme/local-queue', 'acme/mlx-helper', 'acme/bench-tool'):
                self.assertIn(expected_slug, res['candidates'])

            # Now test X with a saved session + mocked stealth browser
            (sdir / 'x.json').write_text(json.dumps({'cookies': [{'name': 'auth_token', 'value': 'ok'}]}))
            x_html = '<div data-testid="tweetText">Tried https://github.com/acme/x-gem on M4, 0 crashes.</div>'
            x_res = bh.discover_x('local voice', session_dir=sdir, browser_fetcher_fn=lambda u, s: (x_html, 'mock_browser'))
            self.assertEqual(x_res['status'], 'ok')
            self.assertEqual(x_res['candidates'], ['acme/x-gem'])
            self.assertEqual(len(x_res['items']), 1)

    def test_dashboard_renders_signals_and_sanitizes_urls(self):
        spec = {
            'title': 'Multi-source harvest',
            'sources_used': ['GitHub', 'arXiv', 'Reddit', 'X'],
            'components': [{
                'id': 'voice',
                'title': 'Local Speech',
                'job': 'Transcribe on macOS.',
                'ranked': [{'repo': 'owner/old', 'why': 'Best latency'}],
                'consult': [
                    {'title': 'arXiv 2601.00001', 'source': 'arXiv',
                     'url': 'https://arxiv.org/abs/2601.00001',
                     'why_not': 'Paper only', 'take': 'Chunking boundary algorithm'},
                    {'title': 'Bad link paper', 'url': 'javascript:alert(1)',
                     'why_not': 'Unsafe link test', 'take': 'Should not emit href'},
                ],
                'signals': [
                    {'source': 'Reddit', 'title': 'r/LocalLLaMA thread',
                     'url': 'https://www.reddit.com/r/LocalLLaMA/comments/abc/',
                     'takeaway': 'Watch out for 16GB RAM spike.'},
                    {'source': 'X', 'title': 'Bad xss link',
                     'url': 'javascript:alert(2)', 'takeaway': 'Must not link.'},
                ],
            }],
        }
        page = bd.build(spec, [self.row()])
        dom = DOM(page)
        hrefs = [a.get('href', '') for t, a in dom.elements if t == 'a']
        self.assertIn('https://arxiv.org/abs/2601.00001', hrefs)
        self.assertIn('https://www.reddit.com/r/LocalLLaMA/comments/abc/', hrefs)
        self.assertFalse(any(h.startswith('javascript:') for h in hrefs))
        words = ''.join(dom.words)
        self.assertIn('Field signals', words)
        self.assertIn('Harvest sources: GitHub, arXiv, Reddit, X.', words)

    def test_public_files_keep_blindspot_harvester_branding(self):
        root = Path(__file__).resolve().parents[1]
        forbidden = 'scrap' + 'ling'
        for rel in ('SKILL.md', 'README.md', 'CHANGELOG.md',
                    'references/harvest.md', 'references/plan.md',
                    'scripts/blindspot_harvester.py', 'scripts/build_dashboard.py',
                    'assets/dashboard_template.html'):
            text = (root / rel).read_text(encoding='utf-8').lower()
            self.assertNotIn(forbidden, text, f'Unexpected brand leak in {rel}')

    def test_fetch_url_rejects_non_http_schemes(self):
        for bad in ('file:///tmp/example', 'javascript:alert(1)', 'ftp://example.com/file', 'relative/path'):
            with self.subTest(url=bad):
                with self.assertRaises(ValueError):
                    bh.fetch_url(bad)
                with self.assertRaises(ValueError):
                    bh.fetch_url_browser(bad)


if __name__ == '__main__':
    unittest.main()
