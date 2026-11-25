import unittest
from datetime import datetime, timezone
from scripts.fieldlog import eligible, composition, allocate, recent_push_count, render, replace_section, START, END

NOW = datetime(2026, 11, 25, tzinfo=timezone.utc)


def repo(i, name='project', private=False, fork=False, owner='zerosuum', language='Python', pushed='2026-11-01T00:00:00Z'):
    return {'id': i, 'name': name, 'private': private, 'fork': fork,
            'owner': {'login': owner}, 'language': language, 'pushed_at': pushed}


class CompositionTests(unittest.TestCase):
    def test_filter_and_deduplicate(self):
        items = [repo(1), repo(1), repo(2, name='zerosuum'), repo(3, private=True),
                 repo(4, fork=True), repo(5, owner='other'), repo(6, language=None)]
        self.assertEqual(len(eligible(items)), 2)
        self.assertEqual(composition(items), [('Python', 1), ('Unclassified', 1)])

    def test_exact_sum_and_determinism(self):
        self.assertEqual(allocate([1, 1, 1], 1000), [334, 333, 333])
        self.assertEqual(allocate([10, 8, 3, 2, 2, 1, 3], 29), [10, 8, 3, 2, 2, 1, 3])
        self.assertEqual(sum(allocate([99, 1, 1], 36)), 36)
        self.assertEqual(allocate([0, 0], 36), [0, 0])

    def test_grouping_keeps_denominator(self):
        items = [repo(i, language=f'Lang{i}') for i in range(12)]
        parts = composition(items)
        self.assertEqual(len(parts), 7)
        self.assertEqual(sum(n for _, n in parts), 12)

    def test_recent_push_boundaries(self):
        items = [repo(1, pushed='2026-08-27T00:00:00Z'),
                 repo(2, pushed='2026-08-26T23:59:59Z'),
                 repo(3, pushed='2026-11-26T00:00:00Z'),
                 repo(4, pushed=None), repo(5, private=True)]
        self.assertEqual(recent_push_count(items, NOW), 1)

    def test_render_compact_and_no_names(self):
        out = render([repo(1, name='do-not-display'), repo(2, language='Kotlin')], NOW)
        self.assertIn('a b', out)
        self.assertIn('100.0%', out)
        self.assertNotIn('do-not-display', out)
        self.assertEqual(out.count('```'), 2)
        self.assertNotIn('stars', out)

    def test_large_and_empty_inventory(self):
        self.assertIn('36 cells = 100%', render([repo(i) for i in range(50)], NOW))
        self.assertIn('No eligible', render([], NOW, True))
        self.assertIn('sample incomplete', render([], NOW, True))

    def test_marker_safety_and_idempotence(self):
        original = f'before\n{START}\nold\n{END}\nafter'
        updated = replace_section(original, 'new')
        self.assertEqual(updated, f'before\n{START}\nnew\n{END}\nafter')
        self.assertEqual(replace_section(updated, 'new'), updated)
        for invalid in ('none', f'{END}{START}', f'{START}{START}{END}'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                replace_section(invalid, 'new')


if __name__ == '__main__':
    unittest.main()
