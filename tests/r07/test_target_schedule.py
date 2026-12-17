from adagraph_nest.r07.target_schedule import TargetSchedule


def test_schedule_jumps_recovers_and_retries_without_pruning_unproved_targets():
    schedule = TargetSchedule(("D0", "D6"), start=1, upper=20, seed=11)
    first = schedule.next_action(0)
    assert (first.engine, first.target_k, first.seed, first.prefer_source) == ("D0", 1, 11, True)
    assert [schedule.next_action(8).target_k for _ in range(4)] == [12, 12, 9, 9]
    retry = schedule.next_action(8)
    assert retry.target_k == 9 and not retry.prefer_source
    assert schedule.next_action(9).target_k == 13
    assert schedule.next_action(20) is None


def test_initial_target_cannot_exceed_local_upper():
    schedule = TargetSchedule(("D0",), start=9, upper=2, seed=0)
    assert schedule.next_action(0).target_k == 2
    assert schedule.next_action(0).target_k == 1
    assert schedule.next_action(2) is None
