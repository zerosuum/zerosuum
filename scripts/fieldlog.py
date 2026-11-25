"""Render a compact, aggregate-only public repository composition."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from urllib.request import Request, urlopen

START = '<!-- FIELDLOG:START -->'
END = '<!-- FIELDLOG:END -->'
OWNER = 'zerosuum'
SYMBOLS = 'abcdefg'
MAX_CELLS = 36


def eligible(repos):
    unique = {}
    for repo in repos:
        if (repo.get('private') is not False or repo.get('fork') is not False
                or repo.get('owner', {}).get('login', '').lower() != OWNER
                or repo.get('name', '').lower() == OWNER):
            continue
        unique[repo['id']] = repo
    return list(unique.values())


def composition(repos):
    counts = Counter(r.get('language') or 'Unclassified' for r in eligible(repos))
    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return ordered if len(ordered) <= 7 else ordered[:6] + [('Other / unclassified', sum(n for _, n in ordered[6:]))]


def allocate(counts, size):
    """Largest remainder allocation, exact integer arithmetic and stable ties."""
    total = sum(counts)
    if total == 0:
        return [0] * len(counts)
    quotients = [divmod(n * size, total) for n in counts]
    result = [q for q, _ in quotients]
    order = sorted(range(len(counts)), key=lambda i: (-quotients[i][1], i))
    for i in order[:size - sum(result)]:
        result[i] += 1
    return result


def recent_push_count(repos, now):
    cutoff = now - timedelta(days=90)
    count = 0
    for repo in eligible(repos):
        pushed = repo.get('pushed_at')
        if pushed:
            instant = datetime.fromisoformat(pushed.replace('Z', '+00:00'))
            if cutoff <= instant <= now:
                count += 1
    return count


def render(repos, now, limited=False):
    parts = composition(repos)
    total = sum(n for _, n in parts)
    rows = ['zerosuum.', 'writing python for data, debugging drylabs.', '',
            'public code / language composition', '']
    if total:
        counts = [n for _, n in parts]
        cells = allocate(counts, min(total, MAX_CELLS))
        tenths = allocate(counts, 1000)
        marks = ''.join(symbol * n for symbol, n in zip(SYMBOLS, cells))
        # A unit grid preserves the whole, unlike independently scaled bars.
        for i in range(0, len(marks), 12):
            rows.append(' '.join(marks[i:i + 12]))
        rows.append('')
        for symbol, (lang, n), pct in zip(SYMBOLS, parts, tenths):
            label = ''.join(ch for ch in lang if ch.isascii() and (ch.isalnum() or ch in ' +#./-'))[:20] or 'Other'
            rows.append(f'{symbol}  {label:<20} {n:>3}  {pct / 10:>5.1f}%')
        rows.extend(['', f'   {"sum":<20} {total:>3}  100.0%',
                     '', f'pushed in last 90d  {recent_push_count(repos, now)} / {total}',
                     '', '1 cell = 1 repository' if total <= MAX_CELLS else '36 cells = 100% (rounded)'])
    else:
        rows.append('No eligible public repositories observed.')
    rows.extend(['owned public non-forks; primary language', 'not coding time; pushes may include others'])
    if limited:
        rows.append('API page cap reached; sample incomplete')
    rows.append(f'snapshot / {now:%Y-%m-%d} UTC')
    return '```text\n' + '\n'.join(rows) + '\n```'


def replace_section(text, snapshot):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError('Expected exactly one ordered field log marker pair')
    before, rest = text.split(START)
    _, after = rest.split(END)
    return before + START + '\n' + snapshot + '\n' + END + after


def fetch_repos():
    items = []
    for page in range(1, 11):
        url = f'https://api.github.com/users/{OWNER}/repos?type=owner&sort=full_name&per_page=100&page={page}'
        request = Request(url, headers={'Accept': 'application/vnd.github+json',
                          'User-Agent': 'zerosuum-fieldlog', 'X-GitHub-Api-Version': '2022-11-28'})
        with urlopen(request, timeout=20) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError('Expected GitHub repository array')
        items.extend(batch)
        if len(batch) < 100:
            return items, False
    return items, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / 'README.md'
    original = path.read_text(encoding='utf-8')
    replace_section(original, '')
    repos, limited = fetch_repos()
    snapshot = render(repos, datetime.now(timezone.utc), limited)
    if args.preview:
        print(snapshot)
        return
    new = replace_section(original, snapshot)
    if original != new:
        path.write_text(new, encoding='utf-8')


if __name__ == '__main__':
    main()
