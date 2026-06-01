"""Case B assembly pipeline — wires the wind core into one render-ready result.

build_case_b runs load -> features -> classifier + conformal RUL -> gated agent ->
gated EMS co-sim -> figures -> governance, returning a CaseBResult the Streamlit app
displays. This is the seam that smoke-tests the whole Case B flow without a browser:
models train on a turbine-disjoint split and everything is shown on a held-out turbine.
"""
import plotly.graph_objects as go
import pytest

from ops_pred.case_b_wind.pipeline import CaseBResult, build_case_b
from ops_pred.case_b_wind.schema import Component
from ops_pred.case_b_wind.model import RULMetrics
from ops_pred.trust.governance import ComplianceReport, Framework

FIGURE_KEYS = {
    "power_curve", "degradation_trend", "shap_drivers", "rul_band",
    "gate_timeline", "soc_trajectory", "dispatch_timeline", "energy_yield_panel",
}


@pytest.fixture(scope="module")
def result():
    return build_case_b(root="data/raw_wind/__absent__", seed=0)


def test_falls_back_to_synthetic_and_assembles(result):
    assert isinstance(result, CaseBResult)
    assert result.data_source == "synthetic"
    assert result.rep_turbine in ("T03", "T04")        # a held-out turbine


def test_all_eight_figures_are_plotly_objects(result):
    assert set(result.figures) == FIGURE_KEYS
    assert all(isinstance(f, go.Figure) for f in result.figures.values())


def test_classifier_separates_heldout_components(result):
    assert set(result.trained_components) == {Component.GEARBOX,
                                              Component.GENERATOR_BEARING}
    assert result.classifier_metrics                    # at least one evaluable
    for comp, m in result.classifier_metrics.items():
        assert m.auc > 0.7, f"{comp} AUC {m.auc}"


def test_rul_band_has_target_conformal_coverage(result):
    assert isinstance(result.rul_metrics, RULMetrics)
    assert result.rul_metrics.coverage >= 0.8


def test_governance_covers_all_five_frameworks(result):
    gov = result.governance
    assert isinstance(gov, ComplianceReport)
    assert gov.coverage_ratio == pytest.approx(1.0)
    assert set(gov.by_framework) == set(Framework)      # incl. IEC 61400 + grid code


def test_pipeline_produces_gated_decisions_and_audit_chain(result):
    assert len(result.agent_decisions) > 0
    assert len(result.ems_decisions) > 0
    # agent decisions and EMS dispatch share one hash-chained audit trail
    assert len(result.audit) == len(result.agent_decisions) + len(result.ems_decisions)
    assert result.audit.verify().ok is True


def test_energy_balance_conserved_across_the_run(result):
    e = result.energy
    rhs = (e["delivered"] + e["grid_loss"] + e["stored_delta"]
           + e["battery_loss"] + e["curtailed"])
    assert e["turbine"] == pytest.approx(rhs, abs=1e-6)
