"""Verify distributable metadata, translation parity, and provider documentation."""

import json
import re
import struct
from importlib.metadata import version
from pathlib import Path

from packaging.requirements import Requirement

from custom_components.gas_calorific_value.const import DOMAIN
from custom_components.gas_calorific_value.providers.registry import PROVIDERS

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / DOMAIN


def test_manifest_and_runtime_dependencies():
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    hacs = json.loads((ROOT / "hacs.json").read_text())
    assert manifest["domain"] == DOMAIN
    assert manifest["name"] == hacs["name"]
    assert hacs["homeassistant"] == "2025.8.0"
    assert manifest["config_flow"]
    assert manifest["integration_type"] == "service"
    assert manifest["codeowners"]
    assert manifest["version"] in (ROOT / "CHANGELOG.md").read_text()
    test_requirements = {
        parsed.name: parsed
        for line in (ROOT / "requirements-test.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
        for parsed in (Requirement(line),)
    }
    for raw in manifest["requirements"]:
        requirement = Requirement(raw)
        assert requirement.name in test_requirements
        installed = version(requirement.name)
        assert installed in requirement.specifier
        assert installed in test_requirements[requirement.name].specifier
    # HA owns this dependency; a minimum allows its future upgrades.
    assert "defusedxml>=0.7.1" in manifest["requirements"]
    assert [p.name for p in (ROOT / "custom_components").iterdir() if p.is_dir()] == [
        DOMAIN
    ]


def test_brand_dimensions():
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        raw = (COMPONENT / "brand" / name).read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", raw[16:24]) == (size, size)


def test_translation_keys_and_placeholders_match():
    source = json.loads((COMPONENT / "strings.json").read_text())
    assert source == json.loads((COMPONENT / "translations/en.json").read_text())
    german = json.loads((COMPONENT / "translations/de.json").read_text())

    def check(a, b):
        if isinstance(a, dict):
            assert a.keys() == b.keys()
            for key, value in a.items():
                check(value, b[key])
        elif isinstance(a, str):
            assert set(re.findall(r"\{([^}]+)\}", a)) == set(
                re.findall(r"\{([^}]+)\}", b)
            )

    check(source, german)


def test_operator_lists_and_local_documentation_links():
    for name in ("README.md", "README.de.md"):
        content = (ROOT / name).read_text()
        assert all(spec.display_name in content for spec in PROVIDERS.values())
    for file in (
        ROOT / "README.md",
        ROOT / "README.de.md",
        ROOT / "CONTRIBUTING.md",
        *sorted((ROOT / "docs").glob("*.md")),
    ):
        for link in re.findall(r"\]\(([^ )]+)\)", file.read_text()):
            if not link.startswith(("https:", "http:", "#", "mailto:")):
                assert (file.parent / link.split("#")[0]).exists(), (file, link)
