"""Provider interface; adapters return normalized month/value mappings."""

from typing import Protocol


class ProviderError(Exception):
    """Sanitized provider failure. Never include request URLs or response bodies."""


class ProviderUnavailable(ProviderError):
    """Temporary transport or service failure; identity may be unverified."""


class UnknownIdentifier(ProviderError):
    """A valid identifier is absent from the published mapping."""


class MonthlyValues(dict[str, float]):
    """Published values plus isolated download/validation failures.

    The dict interface stays compatible with existing providers/consumers.
    A failed month is not an absent publication and must never be guessed.
    """

    def __init__(self) -> None:
        super().__init__()
        self.failed_months: dict[str, str] = {}


class Provider(Protocol):
    async def fetch(self, start: str, end: str) -> dict[str, float]:
        """Fetch inclusive YYYYMM range; empty means no published data."""
        ...
