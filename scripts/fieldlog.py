"""Render the profile as two deterministic, theme-aware SVG data graphics."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from xml.sax.saxutils import escape
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = 'zerosuum'
CELLS = 72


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


def inventory(repos):
    return dict(sorted(Counter(r.get('language') or 'Unclassified' for r in eligible(repos)).items()))


def record(history, current, now):
    day = now.astimezone(timezone.utc).date()
    cutoff = day - timedelta(days=90)
    rows = {k: v for k, v in history.items() if cutoff.isoformat() <= k <= day.isoformat()}
    rows[day.isoformat()] = current
    return dict(sorted(rows.items()))


def baseline(history, now):
    day = now.astimezone(timezone.utc).date()
    candidates = []
    for key, counts in history.items():
        age = (day - datetime.fromisoformat(key).date()).days
        if 28 <= age <= 35 and sum(counts.values()) > 0:
            candidates.append((abs(age - 30), key, counts))
    return min(candidates, key=lambda x: (x[0], x[1]))[1:] if candidates else (None, None)


def delta(current, previous):
    """Common categories, exact integer rounding; share changes sum to zero."""
    if not previous or not sum(current.values()) or not sum(previous.values()):
        return []
    keys = sorted(set(current) | set(previous), key=lambda k: (-current.get(k,0)-previous.get(k,0), k))
    def grouped(values):
        if len(keys) <= 7:
            return [values.get(k,0) for k in keys]
        return [values.get(k,0) for k in keys[:6]] + [sum(values.get(k,0) for k in keys[6:])]
    names = keys if len(keys) <= 7 else keys[:6] + ['Other / unclassified']
    a, b = allocate(grouped(current),1000), allocate(grouped(previous),1000)
    return sorted(zip(names,(x-y for x,y in zip(a,b))), key=lambda x: (-abs(x[1]),x[0]))


def render_svg(repos, events, now, theme, repo_limited=False, event_limited=False, history=None):
    dark = theme == 'dark'
    bg, ink, muted, rule = ('#161b22','#e6edf3','#a5b09f','#414b50') if dark else ('#f6f5ef','#29302a','#596747','#c9cdbf')
    colors = (['#c3cbc0','#829b77','#c09b71','#83a6bb','#a392bc','#d1b5a6','#747d86'] if dark
              else ['#505f4d','#78915e','#a76b35','#577c94','#77638e','#a57968','#737a83'])
    parts = composition(repos)
    total = sum(n for _,n in parts)
    days = activity(events, now)
    current = inventory(repos)
    old_date, old = baseline(history or {},now)
    changes = delta(current,old) if not repo_limited else []
    height = 344 + max(0,len(changes)-1)*24 if changes else 344
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}" role="img" aria-labelledby="title desc">']
    desc = 'Mostly figuring things out. Spectrum: public repository primary language composition: ' + ', '.join(f'{name} {n}' for name,n in parts) + f'. Signal: {sum(days)} observed public events in thirty complete UTC days. Not coding time. Delta: ' + (f'repository share changes since {old_date}: ' + ', '.join(f'{name} {n/10:+.1f} percentage points' for name,n in changes) if changes else 'comparable baseline not available.')
    out.append('<title id="title">Public code statistics</title><desc id="desc">'+escape(desc)+'</desc>')
    out.append(f'<rect width="760" height="{height}" rx="6" fill="{bg}"/><g font-family="ui-monospace,SFMono-Regular,Consolas,Liberation Mono,monospace" font-size="14" fill="{ink}">')
    def label(x,y,value,size=14,color=None,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color or ink}" text-anchor="{anchor}">{escape(str(value))}</text>')
    def line(x1,y1,x2,y2,color=rule,dash=''):
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    label(24,33,'mostly figuring things out...',19,muted)
    line(24,51,736,51)
    label(24,77,'spectrum',17)
    label(736,77,'primary language / public repos',13,muted,'end')
    counts = [n for _,n in parts]
    idx = 0
    for color,cells in zip(colors,allocate(counts,CELLS)):
        for _ in range(cells):
            out.append(f'<rect x="{24+idx*712/CELLS:.2f}" y="90" width="{712/CELLS-2.6:.2f}" height="28" fill="{color}"/>')
            idx += 1
    if not total:
        label(24,108,'no eligible public repositories',13,muted)
    for i,((name,n),pct) in enumerate(zip(parts,allocate(counts,1000))):
        x,y = 24+(i%4)*180,139+(i//4)*20
        name = 'Other' if name == 'Other / unclassified' else name[:13]
        out.append(f'<rect x="{x}" y="{y-9}" width="8" height="8" fill="{colors[i]}"/>')
        label(x+13,y,f'{name} {pct/10:.1f}%',12,muted)
    label(24,190,'signal',17)
    label(736,190,f'public events / 30d / {sum(days)}',13,muted,'end')
    center,peak = 232,max(days,default=0)
    line(24,center,736,center,rule,'2 4')
    for i,n in enumerate(days):
        x = 24+(i+.5)*712/30
        amplitude = 26*n/peak if peak else 0
        # Each mirror bar is one daily count, symmetric for visual rhythm.
        if n:
            out.append(f'<rect x="{x-4:.2f}" y="{center-amplitude:.2f}" width="8" height="{2*amplitude:.2f}" fill="{muted}"/>')
        else:
            out.append(f'<rect x="{x-2:.2f}" y="{center-1:.2f}" width="4" height="2" fill="{rule}"/>')
    label(24,271,'delta',17)
    if changes:
        label(736,271,f'vs. {old_date} / pp',13,muted,'end')
        max_change = max(abs(n) for _,n in changes) or 1
        line(425,282,425,282+24*len(changes),rule,'3 3')
        for i,(name,n) in enumerate(changes):
            y = 300+24*i
            label(24,y,name[:23],13)
            if n:
                width = abs(n)*180/max_change
                color = colors[1] if n>0 else colors[2]
                out.append(f'<rect x="{425 if n>0 else 425-width:.2f}" y="{y-12}" width="{width:.2f}" height="14" fill="{color}"/>')
            label(736,y,f'{n/10:+.1f} pp',13,muted,'end')
    else:
        label(736,271,'repository share / ~30d',13,muted,'end')
        label(24,301,'collecting a comparable baseline' if not repo_limited else 'incomplete repository sample',13,muted)
    line(24,height-31,736,height-31)
    note = f'{total} public repos / not coding time'
    if repo_limited or event_limited:
        note = 'API cap reached / sample may be incomplete'
    label(24,height-12,note,11,muted)
    label(736,height-12,now.strftime('%Y-%m-%d UTC'),11,muted,'end')
    out.append('</g></svg>')
    return ''.join(out)+'\n'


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
    repos, r_limited = fetch_pages(f'/users/{OWNER}/repos?type=owner&sort=full_name',10)
    events, e_limited = fetch_pages(f'/users/{OWNER}/events/public',3)
    now = datetime.now(timezone.utc)
    folder = Path(__file__).resolve().parents[1] / 'assets'
    history_path = folder / 'inventory.json'
    history = json.loads(history_path.read_text(encoding='utf-8')) if history_path.exists() else {}
    if not r_limited:
        history = record(history, inventory(repos), now)
    generated = {theme:render_svg(repos,events,now,theme,r_limited,e_limited,history) for theme in ('dark','light')}
    history_text = json.dumps(history,sort_keys=True,separators=(',',':'))+'\n'
    if args.preview:
        for theme,svg in generated.items():
            print(f'PROFILE_SVG_{theme.upper()} {svg.strip()}')
        print('PROFILE_HISTORY '+history_text.strip())
        return
    folder.mkdir(exist_ok=True)
    files = {folder / f'profile-{theme}.svg':svg for theme,svg in generated.items()}
    files[history_path] = history_text
    for path,value in files.items():
        if not path.exists() or path.read_text(encoding='utf-8') != value:
            path.write_text(value,encoding='utf-8')


if __name__ == '__main__':
    main()
