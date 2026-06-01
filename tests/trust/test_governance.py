"""Governance conformance mapping — which regulation each trust mechanism satisfies.

Each mechanism in the trust layer (autonomy ladder, audit trail, uncertainty,
drift, explainability) is mapped to the specific EU AI Act / NIS2 / IEC 62443
clauses it helps satisfy. `assess` takes the set of mechanisms actually wired
into an app and reports covered vs. uncovered requirements — the workshop's
governance panel and a gap check in one.
"""
import pytest

from ops_pred.trust.governance import (
    ComplianceReport,
    ControlMapping,
    Framework,
    MAPPINGS,
    REQUIREMENTS,
    Requirement,
    all_mechanisms,
    assess,
    mechanisms_for,
    requirements_for,
)


# ----------------------------------------------------------- registry integrity
def test_registry_is_populated_with_unique_ids():
    assert len(REQUIREMENTS) > 0
    assert len(MAPPINGS) > 0
    ids = list(REQUIREMENTS.keys())
    assert len(ids) == len(set(ids))
    assert all(isinstance(r, Requirement) for r in REQUIREMENTS.values())


def test_every_mapping_references_a_known_requirement():
    for m in MAPPINGS:
        assert isinstance(m, ControlMapping)
        for rid in m.requirement_ids:
            assert rid in REQUIREMENTS, f"{m.mechanism} -> unknown requirement {rid}"


def test_all_three_frameworks_are_represented():
    frameworks = {r.framework for r in REQUIREMENTS.values()}
    assert frameworks == set(Framework)


def test_every_requirement_is_mapped_by_some_mechanism():
    # No orphan clauses: each requirement in the registry is satisfied by >=1 mechanism.
    mapped = {rid for m in MAPPINGS for rid in m.requirement_ids}
    assert set(REQUIREMENTS) == mapped


# ------------------------------------------------------------------- lookups
def test_autonomy_maps_to_human_oversight():
    reqs = requirements_for("autonomy")
    clauses = {r.id for r in reqs}
    assert "EU_AI_ACT.ART_14" in clauses  # human oversight


def test_audit_maps_to_record_keeping_across_frameworks():
    reqs = requirements_for("audit")
    frameworks = {r.framework for r in reqs}
    ids = {r.id for r in reqs}
    assert "EU_AI_ACT.ART_12" in ids  # record-keeping / logging
    # audit evidence spans regulation + sector security standards
    assert Framework.NIS2 in frameworks
    assert Framework.IEC_62443 in frameworks


def test_drift_maps_to_post_market_monitoring():
    ids = {r.id for r in requirements_for("drift")}
    assert "EU_AI_ACT.ART_72" in ids  # post-market monitoring


def test_reverse_lookup_finds_mechanisms_for_a_requirement():
    mechs = mechanisms_for("EU_AI_ACT.ART_14")
    assert "autonomy" in mechs


def test_unknown_mechanism_has_no_requirements():
    assert requirements_for("does_not_exist") == []


# ------------------------------------------------------------- coverage report
def test_full_coverage_when_all_mechanisms_implemented():
    report = assess(all_mechanisms())
    assert isinstance(report, ComplianceReport)
    assert report.uncovered == ()
    assert report.coverage_ratio == pytest.approx(1.0)


def test_partial_coverage_flags_gaps():
    report = assess(["autonomy"])
    covered_ids = {r.id for r in report.covered}
    uncovered_ids = {r.id for r in report.uncovered}
    assert "EU_AI_ACT.ART_14" in covered_ids
    assert len(uncovered_ids) > 0
    assert 0.0 < report.coverage_ratio < 1.0


def test_empty_implementation_covers_nothing():
    report = assess([])
    assert report.covered == ()
    assert report.coverage_ratio == pytest.approx(0.0)
    assert len(report.uncovered) == len(REQUIREMENTS)


def test_by_framework_breakdown_sums_to_totals():
    report = assess(all_mechanisms())
    # each framework reports (covered, total); fully implemented -> covered == total
    for fw, (covered, total) in report.by_framework.items():
        assert isinstance(fw, Framework)
        assert covered == total
        assert total > 0
