"""Onshore-export model — surplus-to-grid link with losses + grid-code constraints.

Each step takes a requested export power and returns what the link actually accepts
and what arrives onshore, after, in priority order:

1. **Availability** — the export ceiling is the lesser of the link's thermal
   ``export_capacity_kw`` and any **frequency**/**voltage** curtailment. Over-frequency
   (too much generation on the grid) or out-of-band voltage ramps the ceiling down
   linearly to zero; within band there is no curtailment.
2. **Ramp rate** — a grid-code limit on how much export may change per step.
3. **Losses** — a fixed converter fraction plus a resistive (I²R) term that grows
   with power, so ``delivered + loss == accepted`` and less arrives onshore than left.

The binding constraint is reported for traceability. Pure, UI-agnostic, provenance "S".
"""
from dataclasses import dataclass

from .schema import Provenance

PROVENANCE = Provenance.SYNTHETIC


@dataclass(frozen=True)
class GridParams:
    export_capacity_kw: float = 3_000.0
    converter_loss_frac: float = 0.02          # fixed converter loss, fraction of P
    resistive_loss_frac_at_rated: float = 0.03  # I²R loss at rated power, fraction
    max_ramp_kw_per_step: float = 1_000.0
    # frequency curtailment
    nominal_freq_hz: float = 50.0
    freq_band_hz: float = 0.2                  # dead-band around nominal
    freq_zero_hz: float = 0.5                  # Hz above the band where export -> 0
    # voltage curtailment
    nominal_voltage_pu: float = 1.0
    voltage_band_pu: float = 0.10
    voltage_zero_pu: float = 0.10              # pu beyond the band where export -> 0


@dataclass(frozen=True)
class GridConditions:
    frequency_hz: float = 50.0
    voltage_pu: float = 1.0


@dataclass(frozen=True)
class GridStep:
    accepted_kw: float            # power exported onto the link after all constraints
    delivered_kw: float           # power arriving onshore after losses
    loss_kw: float                # transmission loss
    curtailed_kw: float           # requested - accepted (constraint-limited)
    binding_constraint: str | None  # 'capacity'|'frequency'|'voltage'|'ramp'|None
    provenance: Provenance = PROVENANCE


class Grid:
    def __init__(self, params=None):
        self.params = params or GridParams()

    def _availability(self, conditions):
        """Export ceiling and its label, given frequency/voltage conditions."""
        p = self.params
        ceiling, label = p.export_capacity_kw, "capacity"

        over_f = conditions.frequency_hz - (p.nominal_freq_hz + p.freq_band_hz)
        if over_f > 0:
            frac = max(0.0, 1.0 - over_f / p.freq_zero_hz)
            if frac * p.export_capacity_kw < ceiling:
                ceiling, label = frac * p.export_capacity_kw, "frequency"

        dv = abs(conditions.voltage_pu - p.nominal_voltage_pu) - p.voltage_band_pu
        if dv > 0:
            frac = max(0.0, 1.0 - dv / p.voltage_zero_pu)
            if frac * p.export_capacity_kw < ceiling:
                ceiling, label = frac * p.export_capacity_kw, "voltage"

        return ceiling, label

    def _loss(self, accepted):
        p = self.params
        resistive = p.resistive_loss_frac_at_rated * accepted * (
            accepted / p.export_capacity_kw
        )
        return p.converter_loss_frac * accepted + resistive

    def step(self, request_kw, dt_h, conditions, prev_export_kw, max_export_kw=None):
        p = self.params
        request = max(0.0, request_kw)
        ceiling, ceiling_label = self._availability(conditions)
        # bus-supply ceiling (co-sim): can't export more power than is on the bus.
        # Like a curtailment, this is a hard limit and overrides the ramp-down rate.
        if max_export_kw is not None and max_export_kw < ceiling:
            ceiling, ceiling_label = max(0.0, max_export_kw), "supply"

        # 1. ramp-rate limit: how fast export may change from the previous step
        hi = prev_export_kw + p.max_ramp_kw_per_step
        lo = max(0.0, prev_export_kw - p.max_ramp_kw_per_step)
        ramped = min(max(request, lo), hi)
        # 2. hard availability ceiling (capacity/frequency/voltage). A protective
        #    curtailment overrides the ramp-down rate, so re-clamp *after* ramping —
        #    up-ramps stay bounded, only forced sheds can exceed the rate.
        accepted = min(ramped, ceiling)

        if accepted < ramped - 1e-9:
            binding = ceiling_label          # availability overrode (incl. forced shed)
        elif abs(ramped - request) > 1e-9:
            binding = "ramp"                 # change-rate limited above/below request
        else:
            binding = None

        loss = self._loss(accepted)
        return GridStep(
            accepted_kw=accepted,
            delivered_kw=accepted - loss,
            loss_kw=loss,
            curtailed_kw=max(0.0, request - accepted),
            binding_constraint=binding,
        )
