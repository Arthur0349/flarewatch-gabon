"""Load YAML settings so no number is hard-coded in the pipeline."""
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def load_settings() -> dict:
    return yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())


def load_fields() -> list[dict]:
    return yaml.safe_load((ROOT / "config" / "fields.yaml").read_text())["fields"]
