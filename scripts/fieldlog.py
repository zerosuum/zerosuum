"""Refresh the README's public activity section; no third-party dependencies."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

START = '<!-- FIELDLOG:START -->'
END = '<!-- FIELDLOG:END -->'
KINDS = {'PushEvent': 'pushes', 'PullRequestEvent': 'PR events',
         'PullRequestReviewEvent': 'reviews', 'IssuesEvent': 'issue events'}
OWNER = 'zerosuum'


def collect(events, today):
    first = today - timedelta(days=7)
    daily, kinds, seen = Counter(), Counter(), set()
    for event in events:
        ident = event['id']
        if ident in seen:
            continue
        seen.add(ident)
        day = datetime.fromisoformat(event['created_at'].replace('Z', '+00:00')).astimezone(timezone.utc).date()
        if event.get('public') is False:
            continue
        if event.get('repo', {}).get('name', '').lower() == f'{OWNER}/{OWNER}':
            continue
        if first <= day < today:
            daily[day] += 1
            kinds[event['type']] += 1
    return daily, kinds


def render(events, today, limited=False):
    first = today - timedelta(days=7)
    daily, kinds = collect(events, today)
    values = [daily[first + timedelta(days=i)] for i in range(7)]
    peak = max(values, default=0)
    bars = ' '.join('.' if n == 0 else '▁▂▃▄▅▆▇█'[(n * 8 - 1) // peak] for n in values)
    lines = [f'{first:%d %b %Y} — {today-timedelta(days=1):%d %b %Y} UTC', '',
             ' '.join(f'{first+timedelta(days=i):%a}' for i in range(7)),
             ' '.join(f'{bar:^3}' for bar in bars.split()), '',
             *(f'{label:<16}{kinds[key]:>5}' for key, label in KINDS.items()),
             f'{"other events":<16}{sum(kinds.values())-sum(kinds[k] for k in KINDS):>5}',
             f'{"total events":<16}{sum(kinds.values()):>5}']
    note = 'Observed public GitHub events only; excludes this profile repository and private work. Pushes are events, not commit counts or coding hours. GitHub may delay or omit events.'
    if limited:
        note += ' API page cap reached; this window may be incomplete.'
    return '```text\n' + '\n'.join(lines) + '\n```\n\n' + note


def replace_section(text, snapshot):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError('Expected exactly one ordered field log marker pair')
    before, rest = text.split(START)
    _, after = rest.split(END)
    return before + START + '\n' + snapshot + '\n' + END + after


def repo_index(repos):
    """Count owned, non-fork public repositories; language is repository count, not time."""
    unique = {}
    for repo in repos:
        if repo.get('private') is not False or repo.get('fork') or repo.get('owner', {}).get('login', '').lower() != OWNER:
            continue
        if repo.get('name', '').lower() == OWNER:
            continue
        unique[repo['id']] = repo
    languages = Counter(repo['language'] for repo in unique.values() if repo.get('language'))
    return len(unique), sum(repo.get('stargazers_count', 0) for repo in unique.values()), languages


def render_index(events, repos, today, events_limited=False, repos_limited=False):
    count, stars, languages = repo_index(repos)
    rows = [f'public original repositories  {count:>4}', f'stars received                {stars:>4}', '', 'primary language / repo count']
    for lang, n in sorted(languages.items(), key=lambda item: (-item[1], item[0]))[:6]:
        # Public API language strings are labels, never executable Markdown.
        label = ''.join(ch for ch in lang if ch.isalnum() or ch in ' +#.-')[:20] or 'Other'
        rows.append(f'{label:<21} {"#" * min(n, 18):<18} {n:>3}')
    if not languages:
        rows.append('No classified public repositories.')
    note = 'Repository inventory counts owned, non-fork public repos, excluding the profile. Primary language is not coding time or proficiency.'
    if repos_limited:
        note += ' Repository API page cap reached; counts may be incomplete.'
    return '```text\n' + '\n'.join(rows) + '\n```\n\n' + note + '\n\n' + render(events, today, events_limited)


def fetch_pages(endpoint, pages):
    items = []
    for page in range(1, pages + 1):
        sep = '&' if '?' in endpoint else '?'
        request = Request(f'https://api.github.com{endpoint}{sep}per_page=100&page={page}', headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'zerosuum-fieldlog', 'X-GitHub-Api-Version': '2022-11-28'})
        with urlopen(request, timeout=20) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError('Expected GitHub API array')
        items.extend(batch)
        if len(batch) < 100:
            return items, False
    return items, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', action='store_true', help='Print aggregate public data without writing the README')
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / 'README.md'
    original = path.read_text(encoding='utf-8')
    replace_section(original, '')
    events, events_limited = fetch_pages(f'/users/{OWNER}/events/public', 3)
    repos, repos_limited = fetch_pages(f'/users/{OWNER}/repos?type=owner&sort=full_name', 10)
    snapshot = render_index(events, repos, datetime.now(timezone.utc).date(), events_limited, repos_limited)
    if args.preview:
        print(snapshot)
        return
    new = replace_section(original, snapshot)
    if original != new:
        path.write_text(new, encoding='utf-8')


if __name__ == '__main__':
    main()
