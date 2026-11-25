import unittest
from datetime import date
from scripts.fieldlog import collect, render, render_index, repo_index, replace_section, START, END

TODAY = date(2026, 11, 25)


def event(ident, day, kind='PushEvent', repo='zerosuum/example'):
    return {'id': ident, 'created_at': f'2026-11-{day:02d}T00:00:00Z', 'type': kind, 'repo': {'name': repo}}


class FieldLogTests(unittest.TestCase):
    def test_window_deduplication_and_exclusion(self):
        events = [event('a', 18), event('a', 18), event('b', 24, 'IssuesEvent'),
                  event('c', 17), event('d', 25), event('e', 22, repo='zerosuum/zerosuum')]
        daily, kinds = collect(events, TODAY)
        self.assertEqual(sum(daily.values()), 2)
        self.assertEqual(kinds, {'PushEvent': 1, 'IssuesEvent': 1})

    def test_empty_window(self):
        self.assertIn('total events        0', render([], TODAY))

    def test_other_events_and_partial_data(self):
        out = render([event('x', 20, 'WatchEvent')], TODAY, True)
        self.assertIn('other events        1', out)
        self.assertIn('may be incomplete', out)
        self.assertIn('not commit counts', out)

    def test_preserve_surrounding_content(self):
        text = f'hello\n{START}\nold\n{END}\nbye\n'
        actual = replace_section(text, 'new')
        self.assertEqual(actual, f'hello\n{START}\nnew\n{END}\nbye\n')
        self.assertEqual(replace_section(actual, 'new'), actual)

    def test_reject_invalid_markers(self):
        for value in ('none', f'{END}{START}', f'{START}{START}{END}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace_section(value, 'new')

    def test_repo_inventory_filters_and_deduplicates(self):
        def repo(ident, name='project', private=False, fork=False, owner='zerosuum', lang='Python', stars=2):
            return {'id': ident, 'name': name, 'private': private, 'fork': fork,
                    'owner': {'login': owner}, 'language': lang, 'stargazers_count': stars}
        repos = [repo(1), repo(1), repo(2, name='zerosuum'), repo(3, private=True),
                 repo(4, fork=True), repo(5, owner='other'), repo(6, lang='TypeScript')]
        self.assertEqual(repo_index(repos), (2, 4, {'Python': 1, 'TypeScript': 1}))
        out = render_index([], repos, TODAY, True, True)
        self.assertIn('Python', out)
        self.assertIn('Repository API page cap reached', out)
        self.assertIn('not coding time', out)

    def test_explicit_private_event_is_ignored(self):
        private = event('secret', 20)
        private['public'] = False
        self.assertEqual(sum(collect([private], TODAY)[0].values()), 0)


if __name__ == '__main__':
    unittest.main()
