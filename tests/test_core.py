import pytest
from adagraph_nest.core import parse,validate,solve
from adagraph_nest.router import route

DATA={"L":21,"W":10,"pieces":[{"id":"a","quantity":1,"vertices":[[0,0],[10,0],[10,10],[0,10]]}]}

def test_clearance():
    L,W,p=parse(DATA)
    a={"id":"a","x":0,"y":0,"angle":0}
    assert validate(L,W,p,[a,dict(a,x=11)])==2
    with pytest.raises(ValueError):
        validate(L,W,p,[a,dict(a,x=10.9)])

def test_solver():
    L,W,p=parse(DATA)
    assert validate(L,W,p,solve(DATA,1))>=1
    assert route(DATA,1)["sets"]>=1

def test_incomplete():
    data=dict(DATA,pieces=[dict(DATA["pieces"][0],quantity=2)])
    L,W,p=parse(data)
    with pytest.raises(ValueError):
        validate(L,W,p,[{"id":"a","x":0,"y":0,"angle":0}])
