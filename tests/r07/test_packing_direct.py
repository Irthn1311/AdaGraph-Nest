import json

import pytest

from adagraph_nest.r07.packing_direct import complete_candidate, fixed_sheet_instance
from adagraph_nest.r07.problem import ContractError, parse, serialize
from adagraph_nest.r07.verifier import verify_bytes


def test_d2_conversion_mixed_geometry_and_rejects_incomplete_or_mirror():
    problem = parse(b"""{"L":6000,"W":1500,"pieces":[
        {"id":"L","quantity":1,"vertices":[[7,11],[27,11],[27,16],[12,16],[12,31],[7,31]]},
        {"id":"C","quantity":1,"radius":3}]}""")
    instance = json.loads(fixed_sheet_instance(problem, 1))
    assert instance["parameters"]["item_item_minimum_spacing"] == 1
    assert instance["bin_types"][0]["item_bin_minimum_spacing"] == 0
    assert instance["item_types"][1]["type"] == "circle"

    certificate = b"""{"bins":[{"id":0,"copies":1,"items":[
        {"id":0,"x":9.437822173508927,"y":-13.026279441628827,"angle":30.0,"mirror":false},
        {"id":1,"x":5997.0,"y":5.196152422706636,"angle":0.0,"mirror":false}]}]}"""
    poses = complete_candidate(problem, 1, certificate)
    assert (poses[0].anchor_x_mm, poses[0].anchor_y_mm) == pytest.approx((10, 0))
    assert verify_bytes(problem, serialize(problem, poses)).verdict == "VALID"
    with pytest.raises(ContractError, match="incomplete"):
        complete_candidate(problem, 2, certificate)
    with pytest.raises(ContractError, match="mirrored"):
        complete_candidate(problem, 1, certificate.replace(b"false", b"true", 1))
