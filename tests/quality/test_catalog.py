from quality.engine.validate_catalog import validate_catalog
from quality.engine.runner import load_rules


def test_catalog_valid():
    assert validate_catalog() == []


def test_rules_cover_required_types_for_gold():
    rules = load_rules()
    gold = [r for r in rules if r["table"].startswith("gold.")]
    types = {r["rule_type"] for r in gold}
    for required in [
        "completeness",
        "uniqueness",
        "referential_integrity",
        "volume_variance",
        "schema_conformance",
        "reconciliation",
    ]:
        assert required in types, f"missing {required} on gold"
