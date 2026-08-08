from typing import Protocol

from physics_review.contracts.reporting import (
    FormalizationReportContext,
    ReportArtifact,
    ReportOptions,
)
from physics_review.contracts.review import ReviewSnapshot


class ReportRenderer(Protocol):
    def render(
        self,
        snapshot: ReviewSnapshot,
        options: ReportOptions,
        *,
        formalization: FormalizationReportContext | None = None,
    ) -> ReportArtifact: ...
