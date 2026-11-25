import unittest
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from scripts.fieldlog import eligible, composition, allocate, activity, render_svg

NOW = datetime(2026, 11, 25, tzinfo=timezone.utc)

def repo(i, language='Python', **kwargs):
    return dict(id=i,name='project',private=False,fork=False,owner={'login':'zerosuum'},language=language) | kwargs

def event(i, day, **kwargs):
    return dict(id=i,public=True,created_at=day,repo={'name':'zerosuum/project'}) | kwargs

class ProfileTests(unittest.TestCase):
    def test_inventory_filter(self):
        rows = [repo(1),repo(1),repo(2,private=True),repo(3,fork=True),repo(4,name='zerosuum'),repo(5,language=None)]
        self.assertEqual(composition(rows), [('Python',1),('Unclassified',1)])

    def test_exact_allocation(self):
        self.assertEqual(allocate([1,1,1],1000),[334,333,333])
        self.assertEqual(sum(allocate([10,8,3,2,2,1,3],48)),48)
        self.assertEqual(allocate([0,0],48),[0,0])

    def test_grouping(self):
        self.assertEqual(sum(n for _,n in composition([repo(i,str(i)) for i in range(12)])),12)
        self.assertEqual(len(composition([repo(i,str(i)) for i in range(12)])),7)

    def test_activity_boundaries_and_privacy(self):
        events = [event('a','2026-10-26T00:00:00Z'),event('a','2026-10-26T00:00:00Z'),
                  event('b','2026-11-24T23:59:59Z'),event('c','2026-11-25T00:00:00Z'),
                  event('d','2026-10-25T23:59:59Z'),event('e','2026-11-10T00:00:00Z',public=False),
                  event('f','2026-11-10T00:00:00Z',repo={'name':'zerosuum/zerosuum'})]
        values = activity(events,NOW)
        self.assertEqual((len(values),values[0],values[-1],sum(values)),(30,1,1,2))

    def test_real_geometry_and_themes(self):
        for theme in ('dark','light'):
            svg = render_svg([repo(1),repo(2,'Kotlin')],[event('a','2026-11-24T00:00:00Z')],NOW,theme)
            root=ET.fromstring(svg)
            ns={'s':'http://www.w3.org/2000/svg'}
            self.assertEqual(len(root.findall('.//s:rect',ns)),51)
            self.assertIsNotNone(root.find('.//s:polyline',ns))
            self.assertIn('1 events',svg)
            self.assertNotIn('zerosuum/project',svg)

    def test_empty_does_not_fabricate_curve(self):
        svg=render_svg([],[],NOW,'dark',False,True)
        self.assertIn('no public events observed',svg)
        self.assertIn('data may be incomplete',svg)
        self.assertNotIn('<polyline',svg)

    def test_xml_escaping(self):
        ET.fromstring(render_svg([repo(1,'A<B&')],[],NOW,'light'))

if __name__ == '__main__':
    unittest.main()
