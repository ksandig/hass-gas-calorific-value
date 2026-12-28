"""Registry of remote sources and their configuration metadata."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from aiohttp import ClientSession

from ..const import (
    CONF_MALO,
    CONF_MELO,
    CONF_PROVIDER,
    PROVIDER_INETZ,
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


def create_provider(
    provider_id: str, session: ClientSession, identifier: str
) -> Provider:
    return PROVIDERS[provider_id].factory(session, identifier)


def provider_from_entry(data: Mapping, session: ClientSession) -> Provider:
    provider = data[CONF_PROVIDER]
    return create_provider(
        provider, session, data[PROVIDERS[provider].identifier_field]
    )
