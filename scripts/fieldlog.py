"""Render the profile as two deterministic, theme-aware SVG data graphics."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import os
from xml.sax.saxutils import escape
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = 'zerosuum'
CELLS = 72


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


# GitHub counts commit contributions by day and other contributions as individual items.
FIELDS = ('commitContributionsByRepository','issueContributionsByRepository',
          'pullRequestContributionsByRepository','pullRequestReviewContributionsByRepository')
QUERY = '''
query($login:String!, $from:DateTime!, $to:DateTime!) {
  user(login:$login) {
    contributionsCollection(from:$from,to:$to) {
      restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
      commitContributionsByRepository(maxRepositories:100) {
        repository { nameWithOwner isPrivate primaryLanguage { name } }
        contributions(first:100) { pageInfo { hasNextPage } nodes { occurredAt isRestricted commitCount } }
      }
      issueContributionsByRepository(maxRepositories:100) {
        repository { nameWithOwner isPrivate primaryLanguage { name } }
        contributions(first:100) { pageInfo { hasNextPage } nodes { occurredAt isRestricted } }
      }
      pullRequestContributionsByRepository(maxRepositories:100) {
        repository { nameWithOwner isPrivate primaryLanguage { name } }
        contributions(first:100) { pageInfo { hasNextPage } nodes { occurredAt isRestricted } }
      }
      pullRequestReviewContributionsByRepository(maxRepositories:100) {
        repository { nameWithOwner isPrivate primaryLanguage { name } }
        contributions(first:100) { pageInfo { hasNextPage } nodes { occurredAt isRestricted } }
      }
    }
  }
}
'''


def aggregate(collection, start, end):
    counts, daily = Counter(), [0]*(end-start).days
    for field in FIELDS:
        groups = collection[field]
        if len(groups)>=100:
            raise ValueError('Repository query limit reached; refusing incomplete snapshot')
        for group in groups:
            repo=group['repository']
            if repo.get('isPrivate') is not False or repo['nameWithOwner'].lower()==f'{OWNER}/{OWNER}':
                continue
            connection=group['contributions']
            if connection['pageInfo']['hasNextPage']:
                raise ValueError('Contribution query limit reached; refusing incomplete snapshot')
            language=(repo.get('primaryLanguage') or {}).get('name') or 'Unclassified'
            for node in connection['nodes']:
                if node.get('isRestricted') is not False:
                    continue
                day=datetime.fromisoformat(node['occurredAt'].replace('Z','+00:00')).date()
                if start<=day<end:
                    n=node['commitCount'] if field==FIELDS[0] else 1
                    counts[language]+=n
                    daily[(day-start).days]+=n
    return dict(counts), daily


def aggregate_shared(collection, start, end):
    """Reconcile profile-visible calendar counts with public language details.

    Restricted counts are GitHub's opt-in anonymized totals, not private repo
    metadata. Other visible contributions may include repository creation or
    activity in repos accessible to the workflow but excluded from language data.
    """
    public, _ = aggregate(collection, start, end)
    calendar = collection['contributionCalendar']
    daily = {}
    for week in calendar['weeks']:
        for row in week['contributionDays']:
            day = datetime.fromisoformat(row['date']).date()
            if start <= day < end:
                if day in daily or type(row['contributionCount']) is not int or row['contributionCount'] < 0:
                    raise ValueError('Invalid calendar day')
                daily[day] = row['contributionCount']
    dates = [start + timedelta(days=i) for i in range((end-start).days)]
    if any(day not in daily for day in dates):
        raise ValueError('Calendar coverage incomplete; previous graphics preserved')
    values = [daily[day] for day in dates]
    total = sum(values)
    restricted = collection['restrictedContributionsCount']
    if type(restricted) is not int or restricted < 0 or total != calendar['totalContributions']:
        raise ValueError('Calendar totals inconsistent; previous graphics preserved')
    remaining = total - sum(public.values()) - restricted
    if remaining < 0:
        raise ValueError('Contribution categories exceed calendar total; previous graphics preserved')
    counts = dict(public)
    if restricted:
        counts['Restricted'] = restricted
    if remaining:
        counts['Other visible'] = remaining
    return counts, values


def ordered_keys(current, previous=None):
    previous = previous or {}
    keys = sorted(set(current) | set(previous), key=lambda k:(-current.get(k,0)-previous.get(k,0),k))
    # Never hide the anonymized contribution category in the remainder.
    if 'Restricted' in keys and keys.index('Restricted') >= 6 and len(keys) > 7:
        keys.remove('Restricted')
        keys.insert(5,'Restricted')
    return keys


def fetch_window(start,end,token):
    # End inclusive at the last second of the last complete UTC date.
    variables={'login':OWNER,'from':start.isoformat()+'T00:00:00Z',
               'to':(end-timedelta(days=1)).isoformat()+'T23:59:59Z'}
    request=Request('https://api.github.com/graphql',data=json.dumps({'query':QUERY,'variables':variables}).encode(),
                    headers={'Authorization':f'Bearer {token}','Content-Type':'application/json','User-Agent':'zerosuum-fieldlog'})
    with urlopen(request,timeout=45) as response:
        payload=json.load(response)
    if payload.get('errors') or not payload.get('data',{}).get('user'):
        raise RuntimeError('GitHub contribution query failed; existing graphics preserved')
    return aggregate_shared(payload['data']['user']['contributionsCollection'],start,end)


def count_delta(current,previous):
    keys=ordered_keys(current,previous)
    rows=[(k,current.get(k,0)-previous.get(k,0)) for k in keys]
    if len(rows)>7:
        rows=rows[:6]+[('Other / unclassified',sum(v for _,v in rows[6:]))]
    return sorted(rows,key=lambda x:(-abs(x[1]),x[0]))


def delta(current, previous):
    """Common categories, exact integer rounding; share changes sum to zero."""
    if not previous or not sum(current.values()) or not sum(previous.values()):
        return []
    keys = ordered_keys(current,previous)
    def grouped(values):
        if len(keys) <= 7:
            return [values.get(k,0) for k in keys]
        return [values.get(k,0) for k in keys[:6]] + [sum(values.get(k,0) for k in keys[6:])]
    names = keys if len(keys) <= 7 else keys[:6] + ['Other / unclassified']
    a, b = allocate(grouped(current),1000), allocate(grouped(previous),1000)
    return sorted(zip(names,(x-y for x,y in zip(a,b))), key=lambda x: (-abs(x[1]),x[0]))


def render_svg(current, previous, days, now, theme):
    dark = theme == 'dark'
    bg, ink, muted, rule = ('#161b22','#e6edf3','#a5b09f','#414b50') if dark else ('#f6f5ef','#29302a','#596747','#c9cdbf')
    colors = (['#c3cbc0','#829b77','#c09b71','#83a6bb','#a392bc','#d1b5a6','#747d86'] if dark
              else ['#505f4d','#78915e','#a76b35','#577c94','#77638e','#a57968','#737a83'])
    parts = [(k,current[k]) for k in ordered_keys(current)]
    if len(parts)>7:
        parts = parts[:6]+[('Other / unclassified',sum(n for _,n in parts[6:]))]
    total = sum(current.values())
    share_mode = bool(total and sum(previous.values()))
    changes = delta(current,previous) if share_mode else count_delta(current,previous)
    height = 344 + max(0,len(changes)-1)*24 if changes else 344
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}" role="img" aria-labelledby="title desc">']
    unit = 'pp' if share_mode else 'count'
    desc = 'Mostly figuring things out. Profile-visible GitHub contributions: public repository primary language, anonymized restricted counts, and other visible contributions: '+', '.join(f'{name} {n}' for name,n in parts)+f'. Signal: {sum(days)} contributions in 30 complete UTC dates. Delta: previous 30 dates, {unit}: '+', '.join(f'{name} {n/10 if share_mode else n:+g}' for name,n in changes)+'. Not coding time.'
    out.append('<title id="title">Profile-visible contribution statistics</title><desc id="desc">'+escape(desc)+'</desc>')
    out.append(f'<rect width="760" height="{height}" rx="6" fill="{bg}"/><g font-family="ui-monospace,SFMono-Regular,Consolas,Liberation Mono,monospace" font-size="14" fill="{ink}">')
    def label(x,y,value,size=14,color=None,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color or ink}" text-anchor="{anchor}">{escape(str(value))}</text>')
    def line(x1,y1,x2,y2,color=rule,dash=''):
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    label(24,33,'mostly figuring things out...',19,muted)
    line(24,51,736,51)
    label(24,77,'spectrum',17)
    label(736,77,'contribution mix / 30d',13,muted,'end')
    counts = [n for _,n in parts]
    idx = 0
    for color,cells in zip(colors,allocate(counts,CELLS)):
        for _ in range(cells):
            out.append(f'<rect x="{24+idx*712/CELLS:.2f}" y="90" width="{712/CELLS-2.6:.2f}" height="28" fill="{color}"/>')
            idx += 1
    if not total:
        label(24,108,'no shared contributions in this period',13,muted)
    for i,((name,n),pct) in enumerate(zip(parts,allocate(counts,1000))):
        x,y = 24+(i%4)*180,139+(i//4)*20
        name = 'Other' if name == 'Other / unclassified' else name[:13]
        out.append(f'<rect x="{x}" y="{y-9}" width="8" height="8" fill="{colors[i]}"/>')
        label(x+13,y,f'{name} {pct/10:.1f}%',12,muted)
    label(24,190,'signal',17)
    label(736,190,f'contributions / 30d / {sum(days)}',13,muted,'end')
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
        label(736,271,f'vs. previous 30d / {unit}',13,muted,'end')
        max_change = max(abs(n) for _,n in changes) or 1
        line(425,282,425,282+24*len(changes),rule,'3 3')
        for i,(name,n) in enumerate(changes):
            y = 300+24*i
            label(24,y,name[:23],13)
            if n:
                width = abs(n)*180/max_change
                color = colors[1] if n>0 else colors[2]
                out.append(f'<rect x="{425 if n>0 else 425-width:.2f}" y="{y-12}" width="{width:.2f}" height="14" fill="{color}"/>')
            label(736,y,f'{n/10:+.1f} pp' if share_mode else f'{n:+d}',13,muted,'end')
    else:
        label(736,271,'vs. previous 30d',13,muted,'end')
        label(24,301,'no shared contributions in either period',13,muted)
    line(24,height-31,736,height-31)
    note = 'shared counts only / not coding time'
    label(24,height-12,note,11,muted)
    label(736,height-12,now.strftime('%Y-%m-%d UTC'),11,muted,'end')
    out.append('</g></svg>')
    return ''.join(out)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    args=parser.parse_args()
    token=os.environ.get('GH_TOKEN')
    if not token:
        raise RuntimeError('GH_TOKEN is required for GitHub GraphQL')
    now=datetime.now(timezone.utc)
    end=now.date()
    start=end-timedelta(days=30)
    current,days=fetch_window(start,end,token)
    previous,_=fetch_window(start-timedelta(days=30),start,token)
    generated={theme:render_svg(current,previous,days,now,theme) for theme in ('dark','light')}
    if args.preview:
        for theme,svg in generated.items():
            print(f'PROFILE_SVG_{theme.upper()} {svg.strip()}')
        return
    folder=Path(__file__).resolve().parents[1]/'assets'
    for theme,svg in generated.items():
        path=folder/f'profile-{theme}.svg'
        if not path.exists() or path.read_text(encoding='utf-8')!=svg:
            path.write_text(svg,encoding='utf-8')


if __name__=='__main__':
    main()
