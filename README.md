# Gas Calorific Value (GCV)

Home Assistant integration for automatically retrieving monthly gas calorific values from network operators. First provider: inetz (Germany). This is an independent project, not affiliated with any network operator or Home Assistant.

**Development status: P1 prototype. No release yet. Do not install on production until tested.**

## Features (P1)

- UI setup: inetz or manual value, optional volume correction factor, optional fallback value.
- Daily retrieval of the preceding 12 completed months, local persistent cache, protection against missing/invalid responses. No authentication or extra service account.
- Separate sensors: latest calorific value (kWh/m³), month, data status, last successful retrieval, correction factor and effective conversion factor (kWh/m³). Optional factors show unknown until configured.
- Several independent entries, DE/EN translations, no changes to existing meters. Actual `m³` → `kWh` consumption accumulation is **planned in P2**, not implemented here.

## Install on a test instance (after P1 CI and review)

Use a custom HACS repository or copy `custom_components/gas_calorific_value` into the Home Assistant configuration directory under `custom_components/`, restart and add **Gas Calorific Value** in Devices & services. Target minimum version: HA 2025.8.0, subject to tests. No YAML.

Choose a name and a provider. For inetz, enter the 33-character metering location ID from the gas bill and optionally the volume correction factor (`Zustandszahl`). Set a manual fallback if desired. Changes to numeric inputs are available through Configure. To change the metering location or provider, add a separate entry or remove/re-add it.

## Data semantics

The inetz [website](https://www.inetz.de/messwesen/brennwerte/) calls a JSON endpoint that returns indicative monthly values. This endpoint is not a documented stable public API. The integration requests completed months only; the most recent published value is an estimate basis for the current month, not a contemporaneous billing value. Status `provisional` means the previous month's value; `outdated` means an older month's value; `cached` means the latest attempt returned no data or failed; `manual`/`manual_fallback` are user-supplied. The last successful fetch and reference month stay unchanged on API failure. No guarantee of reproducing a supplier's multi-month bill (network input-volume weighting).

History is stored locally with corrections from subsequent updates overriding corresponding months. The provider returns only requested months; the integration keeps previously cached months. No customer identifiers are included in diagnostics, tests, entity IDs, or application log messages. The actual configured metering location is stored by Home Assistant in the config entry and sent to inetz via HTTPS; protect your local backups. Network intermediaries or the provider may log request parameters. Do not share raw HTTP traces.

## Development

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q
```

Tests use synthetic data; CI never calls actual inetz endpoints. See [PROJECT.md](PROJECT.md) for the initial project plan. Additional providers and consumption accumulation will be handled in separate phases.
