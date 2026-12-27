# P1 – Practical acceptance (HA-Test only)

Precondition: automated CI passed for the exact prototype commit. No production installation or release approval yet. Download the source at the verified feature commit; copy `custom_components/gas_calorific_value` to HA-Test; restart HA. Follow with the device/service setup below. Do not copy real identifiers into an issue, log excerpt or public test report.

| ID | Test | Expected result |
|---|---|---|
| P1.01 | Add integration, select inetz | German/English flow available, no YAML |
| P1.02 | Incorrect ID then correct it | Validation error without printing ID; valid input accepted |
| P1.03 | Enter actual inetz ID and correction factor from invoice | Six sensor entities, no changes to old gas entities |
| P1.04 | Check data | Latest published monthly value, correct reference month, provisional/outdated status, timestamp |
| P1.05 | Compare factor | Latest value × correction factor, no consumption sensor yet |
| P1.06 | Configure correction factor to a different valid number, revert | Same entity IDs, factor updated, cache preserved |
| P1.07 | Clear optional correction factor | Factor and correction sensor unknown; monthly value unaffected |
| P1.08 | Reload integration and restart HA | Values restored and stable entity IDs |
| P1.09 | Simulate unavailable endpoint (isolated test only), reload | Last cached valid value and timestamp, cached status; no real ID in logs |
| P1.10 | Restore connection and reload | Successful retrieval, status reflects data date |
| P1.11 | Add manual entry with different name | Independent manual/factor sensors, no network retrieval |
| P1.12 | Try duplicate inetz ID | Duplicate rejected |
| P1.13 | Download diagnostics | Provider, month, status, count only; no MeLo/MaLo, names or raw payloads |
| P1.14 | Delete manual entry and reload inetz | Only manual entry removed; no other entities changed |

P1 automated local baseline: HA 2025.8.0, Python 3.13, 34 passing tests, network blocked during tests. Practical acceptance and official HACS catalogue validation are open. P2 consumption conversion and Energy Dashboard work are explicitly out of scope.
