"""Tests for the settings loading."""

from pathlib import Path

import pytest

from app.settings import ScraperSettings, SiteSettings

TOML = """
[Scraper]
username = "someone"
relevant_topic = "released"

[Site]
templates_path = "templates"
static_path = "../public"
data_path = "data"
blog_path = "../blog"
cache_path = ""
"""


@pytest.fixture
def toml(tmp_path: Path) -> Path:
    path = tmp_path / "sub" / "settings.toml"
    path.parent.mkdir()
    path.write_text(TOML, encoding="utf-8")
    return path


def test_loads_with_defaults(toml: Path) -> None:
    settings = ScraperSettings.from_toml(toml)
    assert settings.username == "someone"
    assert settings.token == ""
    assert settings.interactive_topic == "interactive"
    assert settings.relevant_topic == "released"


def test_paths_are_relative_to_the_file(toml: Path) -> None:
    settings = SiteSettings.from_toml(toml)
    base = toml.parent.resolve()
    assert settings.templates_path == base / "templates"
    assert settings.static_path == (base / "../public").resolve()


def test_empty_path_is_unset(toml: Path) -> None:
    assert SiteSettings.from_toml(toml).cache_path is None


def test_env_overrides_strings(toml: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SCRAPER_TOKEN", "secret")
    monkeypatch.setenv("SCRAPER_USERNAME", "other")
    settings = ScraperSettings.from_toml(toml)
    assert settings.token == "secret"
    assert settings.username == "other"


def test_env_overrides_ints_and_bools(
    toml: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert SiteSettings.from_toml(toml).refresh_hours == 6
    assert SiteSettings.from_toml(toml).drafts is False
    monkeypatch.setenv("SITE_REFRESH_HOURS", "0")
    monkeypatch.setenv("SITE_DRAFTS", "true")
    settings = SiteSettings.from_toml(toml)
    assert settings.refresh_hours == 0
    assert settings.drafts is True


def test_env_rejects_bad_bools(toml: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SITE_DRAFTS", "maybe")
    with pytest.raises(ValueError, match="maybe"):
        SiteSettings.from_toml(toml)


def test_missing_section(tmp_path: Path) -> None:
    path = tmp_path / "s.toml"
    path.write_text("[Scraper]\nusername = 'x'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Section Site not found"):
        SiteSettings.from_toml(path)


def test_unknown_key(tmp_path: Path) -> None:
    path = tmp_path / "s.toml"
    path.write_text("[Scraper]\nusername = 'x'\nbogus = 1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="bogus"):
        ScraperSettings.from_toml(path)
