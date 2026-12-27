import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(recorder_db_url, enable_custom_integrations):
    """Allow HA to load this custom component in the test fixture."""
