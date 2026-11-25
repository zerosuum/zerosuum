import unittest
from datetime import datetime, timezone, date
from xml.etree import ElementTree as ET
from scripts.fieldlog import aggregate, allocate, delta, count_delta, render_svg, FIELDS
NOW=datetime(2026,11,25,tzinfo=timezone.utc)
START=date(2026,10,26)
END=date(2026,11,25)

def group(name='owner/project',private=False,lang='Python',more=False,nodes=None):
    return {'repository':{'nameWithOwner':name,'isPrivate':private,'primaryLanguage':{'name':lang}},
            'contributions':{'pageInfo':{'hasNextPage':more},'nodes':nodes or []}}
def node(day='2026-11-24',count=3,restricted=False):
    return {'occurredAt':day+'T00:00:00Z','isRestricted':restricted,'commitCount':count}

class ProfileTests(unittest.TestCase):
    def test_aggregate_public_only_and_dates(self):
        data={k:[] for k in FIELDS}
        data[FIELDS[0]]=[group(nodes=[node(),node('2026-10-26',2),node('2026-11-25'),node(restricted=True)]),
                         group(private=True,nodes=[node(count=99)]),group(name='zerosuum/zerosuum',nodes=[node(count=99)])]
        data[FIELDS[1]]=[group(lang='TypeScript',nodes=[node()])]
        counts,days=aggregate(data,START,END)
        self.assertEqual(counts,{'Python':5,'TypeScript':1})
        self.assertEqual((len(days),days[0],days[-1],sum(days)),(30,2,4,6))
    def test_refuse_truncated(self):
        data={k:[] for k in FIELDS}
        data[FIELDS[0]]=[group(more=True)]
        with self.assertRaises(ValueError): aggregate(data,START,END)
    def test_allocate(self):
        self.assertEqual(allocate([1,1,1],1000),[334,333,333])
        self.assertEqual(sum(allocate([10,8,3],72)),72)
    def test_delta(self):
        self.assertEqual(sum(v for _,v in delta({'Python':3,'JS':1},{'Python':1,'Java':3})),0)
        self.assertEqual(dict(count_delta({'Python':3},{})),{'Python':3})
    def test_theme_and_copy(self):
        for theme in ('dark','light'):
            svg=render_svg({'Python':3,'JS':1},{'Python':1,'JS':3},[4]+[0]*29,NOW,theme)
            ET.fromstring(svg)
            self.assertIn('mostly figuring things out...',svg)
            self.assertIn('+50.0 pp',svg)
            self.assertIn('-50.0 pp',svg)
            self.assertNotIn('collecting a comparable baseline',svg)
    def test_empty_and_count_delta(self):
        svg=render_svg({'Python':3},{},[3]+[0]*29,NOW,'dark')
        self.assertIn('previous 30d / count',svg)
        self.assertIn('+3',svg)
        self.assertIn('no public contributions in either period',render_svg({}, {},[0]*30,NOW,'light'))
    def test_xml_escaping(self):
        ET.fromstring(render_svg({'A<B&':1},{},[1]+[0]*29,NOW,'light'))

if __name__=='__main__':
    unittest.main()
