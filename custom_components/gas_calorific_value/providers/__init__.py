"""Provider interface; adapters return normalized month/value mappings."""

from typing import Protocol


class ProviderError(Exception):
    """Sanitized provider failure. Never include request URLs or response bodies."""


class UnknownIdentifier(ProviderError):
    """A valid identifier is absent from the published mapping."""


class Provider(Protocol):
    async def fetch(self, start: str, end: str) -> dict[str, float]:
        """Fetch inclusive YYYYMM range; empty means no published data."""
        ...
