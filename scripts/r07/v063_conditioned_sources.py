"""Stage exact previously verified sources for the C1 matched replacement panel."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from adagraph_nest.r07.framing import read_bounded_file
from adagraph_nest.r07.isolated_verify import _read_token
from adagraph_nest.r07.problem import MAX_INPUT_BYTES, MAX_OUTPUT_BYTES, parse, waste_area_interval
from v061_measure import read, sha
from v062_campaign import require
from v063_campaign import CHECKOUT, STAGE, _case_ids

REPAIR_WITNESSES = {"set_000592.json": 7, "set_000359.json": 9, "set_000855.json": 12}


def _local(workspace, file):
    source = Path(file)
    path = (workspace / source).resolve(strict=True)
    require(not source.is_absolute() and path.is_relative_to(workspace), "invalid local source provenance")
    return path


def _source(workspace, name, case):
    archived = case["sources"]
    if name in REPAIR_WITNESSES:
        reference, = [ref for ref in archived if ref["phase"] == "horizon120"
                      and ref["run"] == REPAIR_WITNESSES[name]]
    else:
        reference = archived[case["preferred_source_index"]]
    problem_path = _local(workspace, case["input"])
    staged = _local(workspace, reference["staged_input"])
    token_path = _local(workspace, reference["token"])
    candidate_path = _local(workspace, reference["candidate"])
    stdout_path = _local(workspace, reference["stdout"])
    problem = parse(read_bounded_file(problem_path, MAX_INPUT_BYTES))
    require(problem_path.name == name and problem.source_sha256 == case["input_sha256"] == sha(staged)
            and problem.problem_digest == case["problem_digest"], "historical source belongs to a different input")
    raw = read_bounded_file(candidate_path, MAX_OUTPUT_BYTES)
    digest = sha256(raw).hexdigest()
    token = _read_token(token_path)
    require(digest == reference["candidate_sha256"] == sha(stdout_path) == token.byte_sha256
            and sha(token_path) == reference["token_sha256"] and token.verdict == "VALID"
            and token.n == reference["n"] and token.n > 0 and token.problem_digest == problem.problem_digest
            and token.wa_interval == waste_area_interval(problem, token.n)
            and token.wa_interval == tuple(map(Fraction, reference["wa_interval_mm2"])),
            "historical source is not exactly bound to an independent verified score")
    return raw, reference


def stage(workspace, refs, registry, output):
    private = (workspace / STAGE / "private").resolve()
    require(not output.exists() and output.is_relative_to(private), "choose a new local conditioned source directory")
    data = read(refs)
    require(data["split"] == "development", "conditioned sources must be development layouts")
    names = [name + ".json" for name in _case_ids(registry, "C1")]
    staged = {name: _source(workspace, name, data["cases"][name]) for name in names}
    output.mkdir(parents=True)
    for name, (raw, _) in staged.items():
        (output / name).write_bytes(raw)
    (output / "source-receipt-private.json").write_text(json.dumps({
        "registry_sha256": sha(refs), "cases": {name: ref for name, (_, ref) in staged.items()},
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    return len(staged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--refs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--registry", type=Path, default=CHECKOUT / STAGE / "CASE_REGISTRY.json")
    args = parser.parse_args()
    try:
        count = stage(args.workspace.resolve(strict=True), args.refs.resolve(strict=True), read(args.registry), args.output.resolve())
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")
    print(f"Staged {count} exact development source witnesses for C1.")


if __name__ == "__main__":
    main()
