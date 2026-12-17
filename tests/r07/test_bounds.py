from adagraph_nest.r07.bounds import judge_model_bounds
from adagraph_nest.r07.problem import parse


def test_exact_wall_and_gap_layout_not_pruned():
    rectangles = parse(b"""{"L":6000,"W":1500,"pieces":[
        {"id":"R","quantity":1,"vertices":[[0,0],[2999.5,0],[2999.5,1500],[0,1500]]}]}""")
    bound = judge_model_bounds(rectangles)
    assert bound.problem_digest == rectangles.problem_digest
    assert bound.upper == 2


def test_disk_fit_at_and_beyond_wall_equality():
    raw = b'{"L":6000,"W":1500,"pieces":[{"id":"C","quantity":1,"radius":750}]}'
    assert judge_model_bounds(parse(raw)).disk_fit is None
    assert judge_model_bounds(parse(raw.replace(b"750", b"751"))).upper == 0


def test_concave_shape_uses_true_area_and_hull_perimeter():
    shape = parse(b"""{"L":6000,"W":1500,"pieces":[
        {"id":"U","quantity":1,"vertices":[[0,0],[12,0],[12,12],[8,12],[8,3],[4,3],[4,12],[0,12]]}]}""")
    assert shape.a_kit_interval == (108, 108)
    bound = judge_model_bounds(shape)
    assert bound.area == 83_333
    assert bound.expanded_gap < bound.area
