"""Registry of remote sources and their configuration metadata."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from aiohttp import ClientSession

from ..const import (
    CONF_MALO,
    CONF_MELO,
    CONF_PROVIDER,
    PROVIDER_INETZ,
    PROVIDER_MANUAL,
    PROVIDER_MITNETZ,
)
from ..models import normalize_malo, normalize_melo
from . import Provider
from .inetz import InetzProvider
from .mitnetz import MitnetzProvider


@dataclass(frozen=True)
class ProviderSpec:
    identifier_field: str
    normalize: Callable[[str], str]
    invalid_error: str
    factory: Callable[[ClientSession, str], Provider]
    display_name: str


PROVIDERS = {
    PROVIDER_INETZ: ProviderSpec(
        CONF_MELO, normalize_melo, "invalid_identifier", InetzProvider, "inetz GmbH"
    ),
    PROVIDER_MITNETZ: ProviderSpec(
        CONF_MALO, normalize_malo, "invalid_malo", MitnetzProvider, "MITNETZ GAS"
    ),
}


def provider_label(provider_id: str, language: str) -> str:
    """Display names are presentation only; stored IDs remain stable."""
    if provider_id == PROVIDER_MANUAL:
        return "Manuell" if language == "de" else "Manual"
    return PROVIDERS[provider_id].display_name


def provider_choices(language: str) -> dict[str, str]:
    """Visible labels as UI values, mapped back to stored provider IDs."""
    choices = {
        spec.display_name: key
        for key, spec in sorted(
            PROVIDERS.items(), key=lambda item: item[1].display_name.casefold()
        )
    }
    manual = provider_label(PROVIDER_MANUAL, language)
    if len(choices) != len(PROVIDERS) or manual in choices:
        raise ValueError("Duplicate provider display names")
    choices[manual] = PROVIDER_MANUAL
    return choices


def create_provider(
    provider_id: str, session: ClientSession, identifier: str
) -> Provider:
    return PROVIDERS[provider_id].factory(session, identifier)


def provider_from_entry(data: Mapping, session: ClientSession) -> Provider:
    provider = data[CONF_PROVIDER]
    return create_provider(
        provider, session, data[PROVIDERS[provider].identifier_field]
    )
