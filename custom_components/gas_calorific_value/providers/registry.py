"""Registry of remote sources and their configuration metadata."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from aiohttp import ClientSession

from ..const import (
    CONF_ADDRESS,
    CONF_DISTRICT,
    CONF_MALO,
    CONF_MELO,
    CONF_PROVIDER,
    PROVIDER_INETZ,
    PROVIDER_MANUAL,
    PROVIDER_MITNETZ,
)
from ..models import normalize_malo, normalize_melo
from . import Provider
from .bad_salzuflen import BadSalzuflenProvider
from .bonn import DISTRICTS as BONN_DISTRICTS
from .bonn import BonnProvider
from .eichstaett import EichstaettProvider
from .enm import EnmProvider, normalize_district
from .erfurt import DISTRICTS as ERFURT_DISTRICTS
from .erfurt import ErfurtProvider
from .inetz import InetzProvider
from .leipzig import DISTRICTS as LEIPZIG_DISTRICTS
from .leipzig import LeipzigProvider
from .magdeburg import DISTRICTS as MAGDEBURG_DISTRICTS
from .magdeburg import MagdeburgProvider
from .mainz import DISTRICTS as MAINZ_DISTRICTS
from .mainz import MainzProvider
from .mitnetz import MitnetzProvider
from .netze_bw import NetzeBwProvider, normalize_address
from .neuss import DISTRICTS as NEUSS_DISTRICTS
from .neuss import NeussProvider
from .stade import StadeProvider
from .wesernetz import DISTRICTS as WESERNETZ_DISTRICTS
from .wesernetz import WesernetzProvider


@dataclass(frozen=True)
class ProviderSpec:
    identifier_field: str | None
    normalize: Callable[[str], str]
    invalid_error: str
    factory: Callable[[ClientSession, str], Provider]
    display_name: str
    districts: Mapping[str, str] | None = None

    @property
    def public(self) -> bool:
        return self.identifier_field in (None, CONF_DISTRICT)


def _district_validator(districts):
    def normalize(value):
        if not isinstance(value, str) or value not in districts:
            raise ValueError("Invalid district")
        return value

    return normalize


def _no_identifier(value):
    if value != "":
        raise ValueError("Unexpected identifier")
    return value


PROVIDERS = {
    PROVIDER_INETZ: ProviderSpec(
        CONF_MELO, normalize_melo, "invalid_identifier", InetzProvider, "inetz GmbH"
    ),
    PROVIDER_MITNETZ: ProviderSpec(
        CONF_MALO, normalize_malo, "invalid_malo", MitnetzProvider, "MITNETZ GAS"
    ),
    "wesernetz": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(WESERNETZ_DISTRICTS),
        "invalid_district",
        WesernetzProvider,
        "wesernetz",
        WESERNETZ_DISTRICTS,
    ),
    "swm_magdeburg": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(MAGDEBURG_DISTRICTS),
        "invalid_district",
        MagdeburgProvider,
        "SWM Magdeburg",
        MAGDEBURG_DISTRICTS,
    ),
    "stadtwerke_stade": ProviderSpec(
        None,
        _no_identifier,
        "invalid_provider",
        StadeProvider,
        "Stadtwerke Stade",
    ),
    "stadtwerke_eichstaett": ProviderSpec(
        None,
        _no_identifier,
        "invalid_provider",
        EichstaettProvider,
        "Stadtwerke Eichstätt",
    ),
    "stadtwerke_bad_salzuflen": ProviderSpec(
        None,
        _no_identifier,
        "invalid_provider",
        BadSalzuflenProvider,
        "Stadtwerke Bad Salzuflen",
    ),
    "mainzer_netze": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(MAINZ_DISTRICTS),
        "invalid_district",
        MainzProvider,
        "Mainzer Netze",
        MAINZ_DISTRICTS,
    ),
    "netz_leipzig": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(LEIPZIG_DISTRICTS),
        "invalid_district",
        LeipzigProvider,
        "Netz Leipzig",
        LEIPZIG_DISTRICTS,
    ),
    "bonn_netz": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(BONN_DISTRICTS),
        "invalid_district",
        BonnProvider,
        "Bonn-Netz",
        BONN_DISTRICTS,
    ),
    "stadtwerke_neuss": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(NEUSS_DISTRICTS),
        "invalid_district",
        NeussProvider,
        "Stadtwerke Neuss",
        NEUSS_DISTRICTS,
    ),
    "swe_erfurt": ProviderSpec(
        CONF_DISTRICT,
        _district_validator(ERFURT_DISTRICTS),
        "invalid_district",
        ErfurtProvider,
        "SWE Erfurt Netz",
        ERFURT_DISTRICTS,
    ),
    "energienetze_mittelrhein": ProviderSpec(
        CONF_DISTRICT,
        normalize_district,
        "invalid_district",
        EnmProvider,
        "Energienetze Mittelrhein",
    ),
    "netze_bw": ProviderSpec(
        CONF_ADDRESS,
        normalize_address,
        "invalid_address",
        NetzeBwProvider,
        "Netze BW",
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
    spec = PROVIDERS[provider_id]
    return spec.factory(session, spec.normalize(identifier))


def provider_from_entry(data: Mapping, session: ClientSession) -> Provider:
    provider = data[CONF_PROVIDER]
    field = PROVIDERS[provider].identifier_field
    return create_provider(provider, session, data[field] if field else "")
