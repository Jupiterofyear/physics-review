from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.review import ReviewSnapshot


class GetReviewSnapshot:
    def __init__(self, repository: ReviewRepository) -> None:
        self._repository = repository

    def execute(self, document_id: str) -> ReviewSnapshot:
        return self._repository.get_snapshot(document_id)
