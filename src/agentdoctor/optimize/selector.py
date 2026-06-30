"""Accept or reject optimizer candidates from before/after metrics."""

from __future__ import annotations

from dataclasses import dataclass

from agentdoctor.config import OptimizerConfig
from agentdoctor.models import EvalRunSummary
from agentdoctor.optimize.candidate_generator import InstructionCandidate


@dataclass(frozen=True)
class CandidateDecision:
    """Selection result for one candidate."""

    candidate: InstructionCandidate
    accepted: bool
    reason: str
    train_summary: EvalRunSummary
    holdout_summary: EvalRunSummary | None = None


def _high_risk_rate(summary: EvalRunSummary) -> float:
    if not summary.results:
        return 0.0
    high = sum(1 for result in summary.results if result.risk_score >= 60)
    return high / len(summary.results)


def _patch_bloat(summary: EvalRunSummary) -> float:
    if not summary.results:
        return 0.0
    values = [
        result.loc_changed / max(1, result.files_touched)
        for result in summary.results
        if result.files_touched
    ]
    return sum(values) / len(values) if values else 0.0


def select_candidate(
    *,
    candidate: InstructionCandidate,
    baseline: EvalRunSummary,
    train_summary: EvalRunSummary,
    config: OptimizerConfig,
) -> CandidateDecision:
    """Decide whether a candidate improved enough to evaluate/apply."""

    visible_delta = train_summary.visible_pass_rate - baseline.visible_pass_rate
    hidden_delta = train_summary.hidden_pass_rate - baseline.hidden_pass_rate
    risk_delta = train_summary.average_risk_score - baseline.average_risk_score
    high_risk_delta = _high_risk_rate(train_summary) - _high_risk_rate(baseline)
    baseline_bloat = _patch_bloat(baseline)
    train_bloat = _patch_bloat(train_summary)
    bloat_ratio = train_bloat / baseline_bloat if baseline_bloat else 1.0

    if visible_delta < -0.02:
        return CandidateDecision(
            candidate=candidate,
            accepted=False,
            reason=f"visible pass rate degraded by {abs(visible_delta):.1%}",
            train_summary=train_summary,
        )
    if config.reject_if_patch_bloat_worsens and bloat_ratio > 1.10:
        return CandidateDecision(
            candidate=candidate,
            accepted=False,
            reason=f"patch bloat worsened by {(bloat_ratio - 1):.1%}",
            train_summary=train_summary,
        )

    hidden_improved = hidden_delta >= config.min_improvement_abs
    risk_improved = risk_delta <= -5 or high_risk_delta <= -0.10
    if hidden_improved or risk_improved:
        reason = (
            f"hidden delta {hidden_delta:+.1%}, risk delta {risk_delta:+.1f}, "
            f"high-risk delta {high_risk_delta:+.1%}"
        )
        return CandidateDecision(
            candidate=candidate,
            accepted=True,
            reason=reason,
            train_summary=train_summary,
        )

    return CandidateDecision(
        candidate=candidate,
        accepted=False,
        reason=(
            f"no material improvement: hidden delta {hidden_delta:+.1%}, "
            f"risk delta {risk_delta:+.1f}"
        ),
        train_summary=train_summary,
    )
