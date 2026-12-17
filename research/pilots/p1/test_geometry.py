import unittest,math,copy
from geometry import validate,rigid_fit
from sparrow_adapter import to_sparrow,from_sparrow,SHIFT
from solver import solve
def p(id='A',q=1,vs=None):return {'id':id,'quantity':q,'vertices':vs or [[0,0],[4,0],[4,3],[0,3]]}
def pl(t,x=0,y=0,k=1):return {'set_id':k,'piece_id':t['id'],'vertices':[[a+x,b+y] for a,b in t['vertices']]}
def data(*p):return {'L':100,'W':100,'pieces':list(p)}
class Test(unittest.TestCase):
 def test_touch_edge(self):
    a=p();self.assertTrue(validate(data(a),{'placements':[pl(a)]})['valid'])
 def test_gap(self):
    a=p();b=p('B')
    for x,valid in [(5,True),(4.999,False),(4,False),(3,False)]:
      z=validate(data(a,b),{'placements':[pl(a),pl(b,x)]});self.assertEqual(z['valid'],valid)
 def test_concavity(self):
    a=p('A',vs=[[0,0],[8,0],[8,2],[2,2],[2,8],[0,8]])
    b=p('B',vs=[[0,0],[3,0],[3,3],[0,3]])
    z=validate(data(a,b),{'placements':[pl(a),pl(b,3,3)]})
    self.assertTrue(z['valid']);self.assertGreater(z['narrow_checks'],0)
 def test_circle(self):
    a={'id':'C','quantity':2,'radius':3};d=data(a)
    for x,valid in [(10,True),(9.99,False),(6,False)]:
      z=validate(d,{'placements':[{'set_id':1,'piece_id':'C','center':[3,3]},{'set_id':1,'piece_id':'C','center':[x,3]}]})
      self.assertEqual(z['valid'],valid)
 def test_mixed_circle_polygon(self):
    a=p();b={'id':'B','quantity':1,'radius':2};d=data(a,b)
    for x,v in [(7,True),(6.999,False),(4,False)]:
      self.assertEqual(validate(d,{'placements':[pl(a),{'set_id':1,'piece_id':'B','center':[x,2]}]})['valid'],v)
 def test_rigid_rotation(self):
    a=p('A',vs=[[0,0],[4,0],[1,3]]);q=pl(a,10,10)
    q['vertices']=[[10+math.cos(.34)*x-math.sin(.34)*y,10+math.sin(.34)*x+math.cos(.34)*y] for x,y in a['vertices']]
    self.assertTrue(validate(data(a),{'placements':[q]})['valid'])
    q['vertices'][1][0]+=.001
    self.assertFalse(validate(data(a),{'placements':[q]})['valid'])
 def test_reflect(self):
    a=p('A',vs=[[0,0],[4,0],[1,3]])
    q=pl(a);q['vertices']=[[10-x,10+y] for x,y in a['vertices']]
    self.assertFalse(validate(data(a),{'placements':[q]})['valid'])
 def test_counts(self):
    a=p(q=2);self.assertFalse(validate(data(a),{'placements':[pl(a)]})['valid'])
 def test_outside(self):
    a=p();self.assertFalse(validate(data(a),{'placements':[pl(a,-.01)]})['valid'])
 def test_empty(self):self.assertTrue(validate(data(p()),{'placements':[]})['valid'])
 def test_adapter(self):
    a=p();b={'id':'C','quantity':1,'radius':2};d=data(a,b)
    x=to_sparrow(d,1);self.assertEqual(x['items'][0]['demand'],1)
    self.assertEqual(x['items'][0]['orientation']['rotation']['mode'],'continuous')
    x['solution']={'strip_width':30,'layout':{'placed_items':[{'item_id':0,'transformation':{'rotation':0,'translation':[-SHIFT,-SHIFT]}},{'item_id':1,'transformation':{'rotation':0,'translation':[10-SHIFT,5-SHIFT]}}]}}
    self.assertTrue(validate(d,from_sparrow(d,x,1))['valid'])
 def test_solver_circle(self):
    d={'L':30,'W':15,'pieces':[p(),{'id':'C','quantity':1,'radius':2}]}
    sol,meta=solve(d,1,'portfolio')
    self.assertGreater(meta['sets'],0);self.assertTrue(validate(d,sol)['valid'])
if __name__=='__main__':unittest.main()
