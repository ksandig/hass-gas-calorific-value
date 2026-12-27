from datetime import date

import pytest

from custom_components.gas_calorific_value.models import (
    calorific_value,
    correction_factor,
    month_key,
    normalize_melo,
    select_snapshot,
    valid_month,
)


@pytest.mark.parametrize("bad", [None, True, False, "nan", "inf", "-1", 0, 31, [], {}])
def test_invalid_calorific_value(bad):
    with pytest.raises(ValueError):
        calorific_value(bad)


def test_number_validation():
    assert calorific_value("11,55") == 11.55
    assert correction_factor("0,92") == 0.92
    assert normalize_melo("de" + "0" * 31) == "DE" + "0" * 31
    with pytest.raises(ValueError):
        normalize_melo("DE123")


def test_months_and_rollover():
    assert month_key(date(2027, 1, 1), -1) == "202612"
    assert month_key(date(2027, 1, 31), -12) == "202601"
    assert not valid_month("202613")
    assert not valid_month(None)


def test_snapshot_policy():
    now = date(2027, 1, 4)
    history = {"202611": 11.1, "202612": 11.2, "202701": 11.3}
    s = select_snapshot(history, now, None)
    assert (s.month, s.value, s.status) == ("202612", 11.2, "provisional")
    assert "202701" not in s.history
    assert select_snapshot(history, now, None, failed=True).status == "cached"
    assert select_snapshot({"202611": 11.1}, now, None).status == "outdated"
    assert select_snapshot({}, now, None) is None
    assert select_snapshot({}, now, None, fallback=11.4).status == "manual_fallback"
