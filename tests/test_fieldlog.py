import unittest
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
from scripts.fieldlog import composition, allocate, activity, inventory, record, baseline, delta, render_svg

NOW = datetime(2026,11,25,tzinfo=timezone.utc)
NS = {'s':'http://www.w3.org/2000/svg'}

def repo(i,language='Python',**kwargs):
    return dict(id=i,name='project',private=False,fork=False,owner={'login':'zerosuum'},language=language) | kwargs

def event(i,day,**kwargs):
    return dict(id=i,public=True,created_at=day,repo={'name':'zerosuum/project'}) | kwargs

class ProfileTests(unittest.TestCase):
    def test_inventory_filter(self):
        rows=[repo(1),repo(1),repo(2,private=True),repo(3,fork=True),repo(4,name='zerosuum'),repo(5,language=None)]
        self.assertEqual(inventory(rows),{'Python':1,'Unclassified':1})

    def test_allocation(self):
        self.assertEqual(allocate([1,1,1],1000),[334,333,333])
        self.assertEqual(sum(allocate([10,8,3,2,2,1,3],72)),72)
        self.assertEqual(allocate([0,0],72),[0,0])

    def test_activity_boundaries_and_privacy(self):
        rows=[event('a','2026-10-26T00:00:00Z'),event('a','2026-10-26T00:00:00Z'),
              event('b','2026-11-24T23:59:59Z'),event('c','2026-11-25T00:00:00Z'),
              event('d','2026-10-25T23:59:59Z'),event('e','2026-11-10T00:00:00Z',public=False),
              event('f','2026-11-10T00:00:00Z',repo={'name':'zerosuum/zerosuum'})]
        values=activity(rows,NOW)
        self.assertEqual((len(values),values[0],values[-1],sum(values)),(30,1,1,2))

    def test_baseline_selection_and_retention(self):
        history=record({'2026-08-01':{'Python':1},'2026-10-26':{'Python':2},'2026-10-27':{'Python':3}}, {'Python':4},NOW)
        self.assertNotIn('2026-08-01',history)
        self.assertEqual(baseline(history,NOW),('2026-10-26',{'Python':2}))
        self.assertEqual(baseline({'2026-11-25':{'Python':1}},NOW),(None,None))

    def test_delta_conservation(self):
        result=dict(delta({'Python':3,'Kotlin':1},{'Python':1,'Java':3}))
        self.assertEqual(result,{'Python':500,'Kotlin':250,'Java':-750})
        self.assertEqual(sum(result.values()),0)
        self.assertEqual(delta({'Python':1},{}),[])
        self.assertEqual(sum(v for _,v in delta({str(i):i+1 for i in range(12)},{str(i):12-i for i in range(12)})),0)

    def test_themes_and_empty_baseline(self):
        for theme in ('dark','light'):
            svg=render_svg([repo(1),repo(2,'Kotlin')],[event('a','2026-11-24T00:00:00Z')],NOW,theme)
            root=ET.fromstring(svg)
            self.assertEqual(len(root.findall('.//s:rect',NS)),105)
            self.assertIn('mostly figuring things out...',svg)
            self.assertIn('collecting a comparable baseline',svg)
            self.assertNotIn('zerosuum.',svg)
            self.assertNotIn('zerosuum/project',svg)
            self.assertNotIn('from zero',svg)

    def test_delta_render_and_incomplete_inventory(self):
        h={'2026-10-26':{'Python':1,'Java':1}}
        svg=render_svg([repo(1),repo(2)],[],NOW,'dark',history=h)
        ET.fromstring(svg)
        self.assertIn('+50.0 pp',svg)
        self.assertIn('-50.0 pp',svg)
        self.assertIn('incomplete repository sample',render_svg([repo(1)],[],NOW,'light',True,history=h))

    def test_empty_and_xml(self):
        ET.fromstring(render_svg([repo(1,'A<B&')],[],NOW,'light'))
        self.assertIn('no eligible public repositories',render_svg([],[],NOW,'dark'))

if __name__=='__main__':
    unittest.main()
