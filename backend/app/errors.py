"""Domain and provider failures, and the shared error taxonomy.

Messages are fixed strings per category. Provider exception text is never copied because it can
echo prompts, endpoints or credentials.
"""

from .contracts import ErrorCategory, TaxonomyEntry


class DomainError(Exception):
    """A client-facing error rendered as {"error": {"code", "message"}, "request_id"}."""

    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(code)


class ProviderError(Exception):
    """A normalised failure raised by a model adapter. Carries taxonomy category and retry flag."""

    def __init__(self, category: ErrorCategory, code: str, message: str, retryable: bool):
        self.category = category
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(f"{category}:{code}")


TAXONOMY: list[TaxonomyEntry] = [
    TaxonomyEntry(
        category="validation", retryable=False, http_status=422,
        meaning="The request shape or a policy value is invalid. Fix the input; do not retry as-is.",
    ),
    TaxonomyEntry(
        category="authentication", retryable=False, http_status=401,
        meaning="The X-API-Key is missing or unknown. No work was started.",
    ),
    TaxonomyEntry(
        category="authorization", retryable=False, http_status=403,
        meaning="The credential's tenant, caller or role does not allow this action.",
    ),
    TaxonomyEntry(
        category="conflict", retryable=False, http_status=409,
        meaning="The Idempotency-Key was reused with a different request, or a request is still in progress.",
    ),
    TaxonomyEntry(
        category="policy_denied", retryable=False, http_status=200,
        meaning="No catalogued model satisfies the hard policy constraints. Recorded as a failed route.",
    ),
    TaxonomyEntry(
        category="dependency_timeout", retryable=True, http_status=200,
        meaning="A model did not answer before the attempt or route deadline. Retried only if the endpoint is retry-safe.",
    ),
    TaxonomyEntry(
        category="dependency_unavailable", retryable=True, http_status=200,
        meaning="A model endpoint returned a server-side error. Falls back to the next candidate.",
    ),
    TaxonomyEntry(
        category="rate_limit", retryable=True, http_status=200,
        meaning="A model endpoint shed load. Falls back to the next candidate after the rejection.",
    ),
    TaxonomyEntry(
        category="unknown_remote_outcome", retryable=False, http_status=200,
        meaning="A non-retry-safe call timed out after being sent. The outcome is unknown, so the route stops and is never reported as success.",
    ),
    TaxonomyEntry(
        category="internal", retryable=False, http_status=500,
        meaning="An unexpected local failure. The message is generic by design.",
    ),
]
