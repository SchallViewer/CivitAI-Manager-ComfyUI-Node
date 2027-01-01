"""Regression for ComfyUI returning 404 for extension URLs with spaces."""

import tomllib
from pathlib import Path


def test_web_extension_uses_a_space_free_project_name():
    root = Path(__file__).resolve().parents[1]
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert " " not in config["project"]["name"]
    web = root / config["tool"]["comfy"]["web"]
    assert (web / "lora_stack.js").is_file()
    assert (web / "sync.js").is_file()
