import unittest,json
from research.news_v20.trial import read,build
from research.news_v20.gate import calibrate
from research.news_v19.sources import packet
class FrozenGate(unittest.TestCase):
 def test_calibration_predeclared(self):
  a=calibrate();self.assertEqual(a,read('calibration.json'));self.assertFalse(any(x['enabled'] for x in a.values()))
 def test_disjoint_and_timing(self):
  d=read('releases.json');self.assertEqual(len(d),24)
  for v in (16,17,18,19):self.assertFalse(set(d)&set(read('../news_v%d/releases.json'%v)))
  for v in (14,15):self.assertFalse(any(c.zfill(10) in x['url'] for c in read('../news_v%d/releases.json'%v) for x in d.values()))
  _,labels=build(d);self.assertEqual(len(labels),24)
  for r in labels:
   a=d[r['symbol']]['rows'];i=r['i'];self.assertGreaterEqual(a[i]['date'],'2026-01-01');self.assertLess(a[i]['date'],a[i+1]['date'])
 def test_no_future(self):
  d=read('releases.json'); f=d[next(iter(d))];a=packet(f,11);f['rows'][12:]=[];self.assertEqual(a,packet(f,11))
