"""requirements.txt (used by Streamlit Cloud) must list every dependency declared in pyproject.toml."""
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def names(lines):
    return {re.split(r"[<>=\[ ;]", x.strip())[0].lower() for x in lines if x.strip() and not x.strip().startswith(("#", "-"))}


def test_requirements_cover_pyproject():
    p = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    wanted = set(names(p["dependencies"]))
    for extra in ("app", "osm"):
        wanted |= names(p["optional-dependencies"][extra])
    have = names((ROOT / "requirements.txt").read_text().splitlines())
    assert wanted <= have, f"missing from requirements.txt: {wanted - have}"
