"""Render example templates with strict undefined handling (no frontend needed)."""

from pathlib import Path

import pytest
import yaml
from jinja2 import Environment, StrictUndefined

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PERIODS = (
    "yesterday",
    "today",
    "last_week",
    "this_week",
    "last_month",
    "this_month",
    "last_year",
    "this_year",
)


@pytest.mark.parametrize("filename", sorted(EXAMPLES.glob("dashboard*.yaml")))
@pytest.mark.parametrize(
    "period,currency",
    [
        (None, None),
        ("missing_key", None),
        ("null_period", None),
        ({}, None),
        ({"m3": None, "kwh": None, "cost": None}, "EUR"),
        ({"m3": 0, "kwh": 0, "cost": 0}, "EUR"),
        ({"m3": 1.2, "kwh": 13.2, "estimated": True}, None),
        (
            {
                "m3": 1.2,
                "kwh": 13.2,
                "cost": 2.64,
                "cost_estimated": True,
                "cost_partial": True,
            },
            "USD",
        ),
    ],
)
def test_dashboard_examples(filename, period, currency):
    cards = yaml.safe_load(filename.read_text())["cards"]
    if filename.name == "dashboard-full-de.yaml":
        assert len(cards) == 9
        cards = cards[1:]
    assert len(cards) == 8

    def state_attr(_entity, attr):
        if attr == "periods":
            if period == "missing_key":
                return {}
            if period == "null_period":
                return {key: None for key in PERIODS}
            return None if period is None else {key: period for key in PERIODS}
        return currency if attr == "cost_currency" else None

    env = Environment(undefined=StrictUndefined)
    for card in cards:
        template = env.from_string(card.get("content", card.get("secondary")))
        result = template.render(
            state_attr=state_attr, config={"entity": card.get("entity")}
        )
        assert "m³" in result and "kWh" in result
        if not isinstance(period, dict) or period.get("m3") is None:
            assert "—" in result
        elif period["m3"] == 0:
            assert "0,00" in result
        if filename.name in (
            "dashboard-markdown-costs-de.yaml",
            "dashboard-full-de.yaml",
        ):
            assert card["grid_options"] == {"columns": 6, "rows": 2}
            if currency == "USD":
                assert "≈ 2,64" in result and "USD" in result and " *" in result
            elif not isinstance(period, dict) or period.get("cost") is None:
                assert "—<small> €" in result


@pytest.mark.parametrize(
    "value,contact,black,red,unknown",
    [
        ("0", None, "00000", "00", False),
        ("103.1", None, "00103", "10", False),
        ("123456.78", None, "123456", "78", False),
        ("3388.515", None, "03388", "515", False),
        ("3388.51", "on", "03388", "515", False),
        ("3388.5100", "off", "03388", "510", False),
        ("3388.51", "unavailable", "03388", "51", True),
        ("3388.515", "off", "", "", True),
        ("unavailable", None, "", "", True),
        ("unknown", None, "", "", True),
        ("-1", None, "", "", True),
    ],
)
def test_nostalgic_meter(value, contact, black, red, unknown):
    import re

    card = yaml.safe_load((EXAMPLES / "dashboard-full-de.yaml").read_text())["cards"][0]
    env = Environment(undefined=StrictUndefined)
    env.filters["regex_match"] = lambda value, pattern: bool(re.match(pattern, value))

    def is_number(value):
        try:
            float(value)
            return True
        except (ValueError, TypeError):
            return False

    content = card["content"]
    if contact is not None:
        content = content.replace(
            "set contact_entity = ''", "set contact_entity = 'binary_sensor.test'"
        )
    result = env.from_string(content).render(
        states=lambda entity: contact if entity == "binary_sensor.test" else value,
        is_number=is_number,
    )
    digits = "".join(re.findall(r"mdi:numeric-(\d)-box", result))
    assert digits == black + red
    assert "m³" in result
    assert ("mdi:help-circle-outline" in result) is unknown
    if not black:
        assert "—" in result
