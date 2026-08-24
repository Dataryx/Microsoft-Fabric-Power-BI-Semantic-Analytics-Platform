from support.automation.seed_and_kpi import resolution_rate, seed_tickets
from support.automation.escalation import open_problem_if_threshold
from scripts.bootstrap_env import bootstrap


def test_seeded_resolution_rate_meets_commitment():
    lh = bootstrap("dev")
    seed_tickets(lh)
    rate = resolution_rate(lh, window_days=40)
    # With 1 deliberate breach among ~10 due tickets, rate should stay >= 0.95
    assert rate >= 0.95, rate
    lh.close()


def test_problem_opened_on_recurrence_threshold():
    lh = bootstrap("dev")
    seed_tickets(lh)
    pid = open_problem_if_threshold(
        lh, "gate:silver_to_gold:SL_SALES_BIZ_001", threshold=3, window_days=60
    )
    assert pid is not None
    lh.close()
