import unittest,time
from augment import window_candidates,PoseSearch,reassign
from geometry import validate

def rect(i,w,h,x=0,y=0):
    return {'piece_id':i,'vertices':[[x,y],[x+w,y],[x+w,y+h],[x,y+h]]}
def instance(L,W,types):
    return {'L':L,'W':W,'pieces':[{'id':i,'quantity':q,'vertices':rect(i,w,h)['vertices']} for i,w,h,q in types]}

class TestAugment(unittest.TestCase):
    def test_harvest_oversize(self):
        d=instance(10,5,[('A',2,2,1),('B',2,2,1)])
        p=[rect('A',2,2,-3,1),rect('B',2,2,0,1),rect('A',2,2,3,1),rect('B',2,2,6,1),rect('A',2,2,9,1)]
        ws=window_candidates(d,{'placements':p},1)
        self.assertEqual(ws[0]['sets'],1) # four 2-wide pieces on 3 pitch exceed 10 with safety wall
        self.assertTrue(validate(d,reassign(d,ws[0]['parts']))['valid'])
    def test_multiset(self):
        d=instance(12,8,[('A',2,2,2),('B',2,2,1)])
        p=[rect('A',2,2,0,0),rect('A',2,2,3.1,0),rect('B',2,2,6.2,0),rect('A',2,2,0,3.1),rect('A',2,2,3.1,3.1),rect('B',2,2,6.2,3.1),rect('B',2,2,15,0)]
        w=window_candidates(d,{'placements':p},1)[0]
        self.assertEqual(w['sets'],2)
        self.assertEqual(validate(d,reassign(d,w['parts']))['sets'],2)
    def test_insert(self):
        d=instance(10,8,[('A',2,2,1),('B',2,2,1)])
        search=PoseSearch(d,time.monotonic()+2,555)
        out=search.fill([rect('A',2,2,.1,.1)],1)
        self.assertIsNotNone(out)
        self.assertEqual(validate(d,reassign(d,out))['sets'],1)
    def test_cannot_insert(self):
        d=instance(4,4,[('A',4,4,1),('B',2,2,1)])
        search=PoseSearch(d,time.monotonic()+2,555)
        self.assertIsNone(search.fill([rect('A',4,4)],1))
    def test_blocker_candidates(self):
        d=instance(10,10,[('A',4,4,1),('B',4,4,1)])
        search=PoseSearch(d,time.monotonic()+2,555)
        p=search.candidates('B',[rect('A',4,4,3,3)],max_blockers=1)
        self.assertTrue(p)
        self.assertTrue(all(len(x.blockers)<=1 for x in p))
    def test_circle_window(self):
        d={'L':8,'W':6,'pieces':[{'id':'C','quantity':1,'radius':1}]}
        w=window_candidates(d,{'placements':[{'piece_id':'C','center':[11,3]},{'piece_id':'C','center':[14.1,3]}]},0)[0]
        self.assertEqual(validate(d,reassign(d,w['parts']))['sets'],2)

if __name__=='__main__':unittest.main()
