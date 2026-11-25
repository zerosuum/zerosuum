"""Render the profile as two deterministic, theme-aware SVG data graphics."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from xml.sax.saxutils import escape
from pathlib import Path
from urllib.request import Request, urlopen

START = '<!-- FIELDLOG:START -->'
END = '<!-- FIELDLOG:END -->'
OWNER = 'zerosuum'
CELLS = 48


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


def activity(events, now):
    """Count observed public events in thirty complete UTC days, not hours."""
    today = now.astimezone(timezone.utc).date()
    first = today - timedelta(days=30)
    days = [0] * 30
    seen = set()
    for event in events:
        if event.get('public') is not True or event.get('repo', {}).get('name', '').lower() == f'{OWNER}/{OWNER}':
            continue
        day = datetime.fromisoformat(event['created_at'].replace('Z', '+00:00')).astimezone(timezone.utc).date()
        i = (day - first).days
        if 0 <= i < 30 and event['id'] not in seen:
            seen.add(event['id'])
            days[i] += 1
    return days


def render_svg(repos, events, now, theme, repo_limited=False, event_limited=False):
    """One consistent mono type system; all chart geometry derives from data."""
    dark = theme == 'dark'
    bg, ink, muted, rule = ('#161b22', '#e6edf3', '#a5b09f', '#414b50') if dark else ('#f6f5ef', '#29302a', '#596747', '#c9cdbf')
    colors = (['#c3cbc0','#829b77','#c09b71','#83a6bb','#a392bc','#d1b5a6','#747d86'] if dark
              else ['#505f4d','#78915e','#a76b35','#577c94','#77638e','#a57968','#737a83'])
    parts = composition(repos)
    total = sum(n for _, n in parts)
    days = activity(events, now)
    first = now.astimezone(timezone.utc).date() - timedelta(days=30)
    last = first + timedelta(days=29)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="760" height="300" viewBox="0 0 760 300" role="img" aria-labelledby="title desc">']
    desc = 'Public original repository primary language composition: ' + ', '.join(f'{name} {n}' for name,n in parts) + f'. Observed public events in 30 complete UTC days: {sum(days)}. Not coding time.'
    out.append('<title id="title">zerosuum. / public code and activity</title><desc id="desc">' + escape(desc) + '</desc>')
    out.append(f'<rect width="760" height="300" rx="6" fill="{bg}"/><g font-family="ui-monospace,SFMono-Regular,Consolas,Liberation Mono,monospace" font-size="14" fill="{ink}">')
    def label(x, y, value, size=14, color=None, anchor='start', weight='400'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color or ink}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')
    label(24,32,'zerosuum.',22,weight='600')
    label(24,54,'writing python for data, debugging drylabs.',14,muted)
    label(24,88,'public code / language composition',15)
    label(24,108,'0',11,muted)
    label(736,108,'100%' if total else 'n/a',11,muted,'end')
    counts = [n for _,n in parts]
    idx = 0
    for color, cells in zip(colors,allocate(counts,CELLS)):
        for _ in range(cells):
            out.append(f'<rect x="{24+idx*(712/CELLS):.2f}" y="116" width="{712/CELLS-3:.2f}" height="19" fill="{color}"/>')
            idx += 1
    if not total:
        label(24,130,'No eligible repositories',12,muted)
    for i, ((name,n), pct) in enumerate(zip(parts,allocate(counts,1000))):
        x = 24 + (i%4)*180
        y = 155 + (i//4)*18
        name = 'Other' if name == 'Other / unclassified' else name[:13]
        out.append(f'<rect x="{x}" y="{y-9}" width="8" height="8" fill="{colors[i]}"/>')
        label(x+13,y,f'{name} {pct/10:.1f}%',11)
    label(24,200,'public activity / trailing 30 days',15)
    label(736,200,f'{sum(days)} events',12,muted,'end')
    x0,x1,y0,y1 = 24,736,212,252
    peak = max(days,default=0)
    out.append(f'<path d="M{x0} {y1}H{x1}" stroke="{rule}" fill="none"/>')
    if peak:
        points = ' '.join(f'{x0+(x1-x0)*i/29:.2f},{y1-(y1-y0)*n/peak:.2f}' for i,n in enumerate(days))
        out.append(f'<polyline points="{points}" stroke="{muted}" stroke-width="2" fill="none" stroke-linejoin="round" stroke-linecap="round"/>')
    else:
        label(24,236,'no public events observed',12,muted)
    label(24,266,first.strftime('%d %b'),10,muted)
    label(736,266,last.strftime('%d %b'),10,muted,'end')
    note = f'{total} public non-fork repos; primary language, not coding time'
    if repo_limited or event_limited:
        note = 'API page cap reached; data may be incomplete'
    label(24,286,note,10,muted)
    label(736,286,now.strftime('%Y-%m-%d UTC'),10,muted,'end')
    out.append('</g></svg>')
    return ''.join(out) + '\n'


def fetch_pages(endpoint, pages):
    items = []
    for page in range(1, pages + 1):
        sep = '&' if '?' in endpoint else '?'
        url = f'https://api.github.com{endpoint}{sep}per_page=100&page={page}'
        request = Request(url, headers={'Accept': 'application/vnd.github+json',
                          'User-Agent': 'zerosuum-fieldlog', 'X-GitHub-Api-Version': '2022-11-28'})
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
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args()
    repos, r_limited = fetch_pages(f'/users/{OWNER}/repos?type=owner&sort=full_name', 10)
    events, e_limited = fetch_pages(f'/users/{OWNER}/events/public', 3)
    now = datetime.now(timezone.utc)
    generated = {theme: render_svg(repos, events, now, theme, r_limited, e_limited) for theme in ('dark','light')}
    if args.preview:
        for theme, svg in generated.items():
            print(f'PROFILE_SVG_{theme.upper()} {svg.strip()}')
        return
    folder = Path(__file__).resolve().parents[1] / 'assets'
    folder.mkdir(exist_ok=True)
    for theme, svg in generated.items():
        path = folder / f'profile-{theme}.svg'
        if not path.exists() or path.read_text(encoding='utf-8') != svg:
            path.write_text(svg, encoding='utf-8')


if __name__ == '__main__':
    main()
