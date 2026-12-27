"""Adapter registry; the coordinator never depends on specific providers."""

from collections.abc import Callable

from aiohttp import ClientSession

from ..const import PROVIDER_INETZ
from . import Provider
from .inetz import InetzProvider

FACTORIES: dict[str, Callable[[ClientSession, str], Provider]] = {
    PROVIDER_INETZ: InetzProvider,
}


def create_provider(
    provider_id: str, session: ClientSession, identifier: str
) -> Provider:
    return FACTORIES[provider_id](session, identifier)
