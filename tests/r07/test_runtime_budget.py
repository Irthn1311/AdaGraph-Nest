from adagraph_nest.r07.runtime_budget import VerificationTail, invocation_budget


def test_measured_runtime_retains_full_initial_verifier_cap():
    baseline = invocation_budget(10.0, 116.0, anytime=True, measured=False)
    candidate = invocation_budget(10.0, 116.0, anytime=True, measured=True)
    assert candidate.deadline == baseline.deadline
    assert candidate.verify_seconds == baseline.verify_seconds == 6.0
    assert candidate.dispatch_until == candidate.deadline > baseline.dispatch_until
    assert candidate.finish_reserve(1000) < baseline.finish_reserve(1000)
    assert candidate.finish_reserve(2000) > candidate.finish_reserve(1000)


def test_tail_reset_and_unseen_larger_target():
    tail = VerificationTail(6.0)
    for seconds in (0.7, 1.1, 1.8):
        tail.record(4, seconds, "committed")
    assert 2.9 < tail.reserve(4) < 3
    assert tail.reserve(5) == 6.0
    tail.record(4, 3.0, "verify_timeout")
    assert tail.reserve(4) == 6.0
