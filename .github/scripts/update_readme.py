import os
import requests
import re
from datetime import datetime, timezone

USER = os.environ.get('GITHUB_REPOSITORY', '').split('/')[0]
TOKEN = os.environ.get('GITHUB_TOKEN')
HEADERS = {'Authorization': f'token {TOKEN}'} if TOKEN else {}

def get_top_languages(limit=6):
    url = f'https://api.github.com/users/{USER}/repos?per_page=100&sort=updated'
    repos = requests.get(url, headers=HEADERS).json()
    if not isinstance(repos, list):
        return []
    lang_count = {}
    for repo in repos:
        if repo.get('fork'):
            continue
        lang = repo.get('language')
        if lang:
            lang_count[lang] = lang_count.get(lang, 0) + 1
    sorted_langs = sorted(lang_count.items(), key=lambda x: x[1], reverse=True)
    return [lang for lang, _ in sorted_langs[:limit]]

def get_recent_activities(limit=5):
    url = f'https://api.github.com/users/{USER}/events?per_page=10'
    events = requests.get(url, headers=HEADERS).json()
    if not isinstance(events, list):
        return []
    results = []
    for e in events[:limit]:
        etype = e['type']
        repo = e['repo']['name']
        created = e['created_at']
        dt = datetime.fromisoformat(created.replace('Z', '+00:00'))
        now = datetime.now(timezone.utc)
        diff = now - dt
        if diff.days > 0:
            ago = f"{diff.days}d"
        elif diff.seconds > 3600:
            ago = f"{diff.seconds // 3600}h"
        else:
            ago = f"{max(1, diff.seconds // 60)}m"

        if etype == 'PushEvent':
            desc = f"pushed to `{repo}`"
        elif etype == 'CreateEvent':
            desc = f"created `{repo}`"
        elif etype == 'WatchEvent':
            desc = f"starred `{repo}`"
        elif etype == 'IssuesEvent':
            desc = f"updated issue in `{repo}`"
        elif etype == 'PullRequestEvent':
            desc = f"opened PR in `{repo}`"
        else:
            desc = f"{etype.replace('Event', '')} in `{repo}`"
        results.append(f"- {desc} ({ago})")
    return results

def main():
    langs = get_top_languages()
    activities = get_recent_activities()

    tech_block = '\n'.join(f'- {lang}' for lang in langs) if langs else '- no data yet'
    activity_block = '\n'.join(activities) if activities else '- no recent activity'

    with open('README.md', 'r') as f:
        content = f.read()

    content = re.sub(
        r'(<!--START_TECH_STACK-->)(.*?)(<!--END_TECH_STACK-->)',
        rf'\1\n{tech_block}\n\3',
        content,
        flags=re.DOTALL
    )
    content = re.sub(
        r'(<!--START_ACTIVITY-->)(.*?)(<!--END_ACTIVITY-->)',
        rf'\1\n{activity_block}\n\3',
        content,
        flags=re.DOTALL
    )

    with open('README.md', 'w') as f:
        f.write(content)

if __name__ == '__main__':
    main()