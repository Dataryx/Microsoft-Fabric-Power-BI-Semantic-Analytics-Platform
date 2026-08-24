from scripts.bootstrap_env import bootstrap


def test_bootstrap_creates_schemas():
    lh = bootstrap("dev")
    schemas = {
        r[0]
        for r in lh.execute(
            "SELECT schema_name FROM information_schema.schemata"
        ).fetchall()
    }
    for required in ["bronze", "silver", "gold", "ctl", "qa", "support", "ops"]:
        assert required in schemas
    # idempotent
    lh2 = bootstrap("dev")
    n = lh2.execute("SELECT COUNT(*) FROM ctl.schema_migrations").fetchone()[0]
    assert n >= 1
    lh.close()
    lh2.close()
