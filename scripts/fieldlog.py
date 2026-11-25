"""Refresh the README's public activity section; no third-party dependencies."""
from collections import Counter
from datetime import datetime, timedelta, timezone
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


def fetch():
    events = []
    for page in range(1, 4):
        request = Request(f'https://api.github.com/users/{OWNER}/events/public?per_page=100&page={page}', headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'zerosuum-fieldlog', 'X-GitHub-Api-Version': '2022-11-28'})
        with urlopen(request, timeout=20) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError('Expected GitHub event array')
        events.extend(batch)
        if len(batch) < 100:
            return events, False
    return events, True


def main():
    path = Path(__file__).resolve().parents[1] / 'README.md'
    original = path.read_text(encoding='utf-8')
    # Validate boundaries before fetching. Any API error leaves the README unchanged.
    replace_section(original, '')
    events, limited = fetch()
    new = replace_section(original, render(events, datetime.now(timezone.utc).date(), limited))
    if original != new:
        path.write_text(new, encoding='utf-8')


if __name__ == '__main__':
    main()
