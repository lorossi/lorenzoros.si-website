"""Typed settings, loaded from a TOML file and overridable via environment."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Self

TRUE_VALUES = {"1", "true", "yes", "on"}
FALSE_VALUES = {"0", "false", "no", "off", ""}


def _parse_bool(value: str) -> bool:
    """Parse a boolean from an environment variable.

    Args:
        value (str): the value, e.g. "true" or "0".

    Returns:
        bool: the parsed value.

    Raises:
        ValueError: if the value is not a recognised boolean.
    """
    lowered = value.strip().lower()
    if lowered not in TRUE_VALUES | FALSE_VALUES:
        raise ValueError(f"Not a boolean: {value!r}")
    return lowered in TRUE_VALUES


# how to parse an environment override, by field type (as a string, since
# annotations are not evaluated)
ENV_PARSERS: dict[str, Callable[[str], Any]] = {
    "str": str,
    "int": int,
    "bool": _parse_bool,
}


@dataclass(frozen=True)
class _Section:
    """Base class for a settings section.

    The section name in the TOML file is the class name without the "Settings"
    suffix. Fields typed as `str`, `int` or `bool` can be overridden by an
    environment variable named `<SECTION>_<FIELD>` (e.g. `SCRAPER_TOKEN`).
    Fields typed as `Path` are resolved relative to the folder containing the
    TOML file; an empty path is treated as unset.
    """

    @classmethod
    def section_name(cls) -> str:
        """Return the name of the section in the TOML file.

        Returns:
            str: the section name.
        """
        return cls.__name__.removesuffix("Settings")

    @classmethod
    def from_toml(cls, path: Path) -> Self:
        """Load the section from a TOML file, applying environment overrides.

        Args:
            path (Path): path to the TOML file.

        Returns:
            Self: the loaded settings.

        Raises:
            ValueError: if the section is missing or contains unknown keys.
        """
        with path.open("rb") as f:
            data = tomllib.load(f)

        name = cls.section_name()
        if name not in data:
            raise ValueError(f"Section {name} not found in {path}")

        values = dict(data[name])
        unknown = set(values) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown keys in section {name}: {sorted(unknown)}")

        base_dir = path.resolve().parent
        for f in fields(cls):
            env_value = os.environ.get(f"{name.upper()}_{f.name.upper()}")
            parser = ENV_PARSERS.get(str(f.type))
            if env_value is not None and parser is not None:
                values[f.name] = parser(env_value)
            elif f.name in values and f.type.startswith("Path"):
                raw = values[f.name]
                values[f.name] = (base_dir / raw).resolve() if raw else None

        return cls(**values)


@dataclass(frozen=True)
class ScraperSettings(_Section):
    """GitHub scraper settings."""

    username: str
    token: str = ""
    relevant_topic: str = "released"
    interactive_topic: str = "interactive"
    preview_path: str = ".github/preview.png"
    # commits whose message contains one of these (case-insensitive) are not
    # counted as an update of an interactive repo (e.g. preview image changes)
    ignored_commit_messages: list[str] = field(default_factory=lambda: ["preview"])


@dataclass(frozen=True)
class SiteSettings(_Section):
    """Web application settings."""

    templates_path: Path
    static_path: Path
    data_path: Path
    blog_path: Path
    cache_path: Path
    # hours between two refreshes of the GitHub data, 0 to never refresh
    refresh_hours: int = 6
    # if True, draft articles are published too (for previewing)
    drafts: bool = False
