from __future__ import annotations

import os
import shutil
import subprocess
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import TypeVar

from devhub.ui import console

CONFIG_DIR = Path.home() / ".config" / "devhub"
CONFIG_PATH = CONFIG_DIR / "config.toml"

DEFAULT_CONFIG_TOML = """\
[scripts]
script_dirs = []
aliases = {}

[docker]
default_network = "bridge"
compose_dirs = []

[cron]

[ui]
prompt_style = "hub > "
color_theme = "dark"
"""


@dataclass
class ScriptsConfig:
    script_dirs: list[str] = field(default_factory=list)
    aliases: dict[str, str] = field(default_factory=dict)


@dataclass
class DockerConfig:
    default_network: str = "bridge"
    compose_dirs: list[str] = field(default_factory=list)


@dataclass
class UiConfig:
    prompt_style: str = "hub > "
    color_theme: str = "dark"


@dataclass
class Config:
    scripts: ScriptsConfig = field(default_factory=ScriptsConfig)
    docker: DockerConfig = field(default_factory=DockerConfig)
    ui: UiConfig = field(default_factory=UiConfig)


T = TypeVar("T")


def _construct(cls: type[T], data: dict) -> T:
    known = {f.name for f in fields(cls)}
    return cls(**{key: value for key, value in data.items() if key in known})


def _default_data() -> dict:
    return tomllib.loads(DEFAULT_CONFIG_TOML)


def _write_default_config() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(DEFAULT_CONFIG_TOML)


def _merge_defaults(data: dict) -> dict:
    """Fill in missing sections/keys from the defaults without overwriting existing values."""
    defaults = _default_data()
    merged = {}
    for section, section_defaults in defaults.items():
        section_data = data.get(section)
        if not isinstance(section_data, dict):
            section_data = {}
        merged[section] = {**section_defaults, **section_data}
    for section, value in data.items():
        merged.setdefault(section, value)
    return merged


def load_config() -> Config:
    if not CONFIG_PATH.exists():
        _write_default_config()
        data = _default_data()
    else:
        try:
            data = tomllib.loads(CONFIG_PATH.read_text())
        except tomllib.TOMLDecodeError as exc:
            console.print(
                f"[red]Config file at {CONFIG_PATH} is malformed ({exc}). "
                "Recreating it with defaults.[/red]"
            )
            _write_default_config()
            data = _default_data()

    data = _merge_defaults(data)

    return Config(
        scripts=_construct(ScriptsConfig, data["scripts"]),
        docker=_construct(DockerConfig, data["docker"]),
        ui=_construct(UiConfig, data["ui"]),
    )


def open_in_editor() -> None:
    if not CONFIG_PATH.exists():
        _write_default_config()
    editor = os.environ.get("EDITOR") or shutil.which("nano") or "nano"
    # No timeout: this blocks on an interactive editor session until the user quits it.
    subprocess.run([editor, str(CONFIG_PATH)], timeout=None)
