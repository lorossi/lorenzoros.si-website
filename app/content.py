"""Everything the pages show, loaded at startup and refreshed in the background."""

from __future__ import annotations

import datetime
import hashlib
import logging
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.article import Article, group_by_tag, load_articles
from app.github import GitHub
from app.previews import PreviewFetcher
from app.repository import Repository
from app.scraper import Scraper
from app.settings import ScraperSettings, SiteSettings

logger = logging.getLogger(__name__)

PREVIEWS_URL = "/assets/previews/"
REPOS_FILE = "repos.json"
STATS_FILE = "stats.json"
RESERVED_SLUGS = {"tag"}  # used by the tag pages, /blog/tag/<tag>/


def compute_unique_id(static_path: Path) -> str:
    """Hash the static files, so the id changes only when they change.

    Args:
        static_path (Path): folder containing the static files.

    Returns:
        str: short hexadecimal hash.
    """
    digest = hashlib.sha256()
    for path in sorted(static_path.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(static_path).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def check_slugs(articles: list[Article]) -> None:
    """Check that no article uses a reserved name.

    Args:
        articles (list[Article]): articles to check.

    Raises:
        ValueError: if an article is named like a reserved folder.
    """
    reserved = sorted({a.slug for a in articles} & RESERVED_SLUGS)
    if reserved:
        msg = f"articles cannot be named {reserved}, the names are reserved"
        raise ValueError(msg)


@dataclass(frozen=True)
class Repos:
    """The GitHub repositories, as shown by the pages.

    A new instance replaces the old one at every refresh, so a request never
    sees a half-updated state.
    """

    interactive: list[Repository] = field(default_factory=list)
    by_language: dict[str, list[Repository]] = field(default_factory=dict)
    previews: dict[str, str] = field(default_factory=dict)  # url, by repo name
    total: int = 0
    updated: datetime.datetime | None = None

    @classmethod
    def from_scraper(
        cls,
        scraper: Scraper,
        fetcher: PreviewFetcher,
        updated: datetime.datetime,
    ) -> Repos:
        """Collect the repos of a scraper, with their cached previews.

        Args:
            scraper (Scraper): scraper with the repos already loaded.
            fetcher (PreviewFetcher): fetcher holding the preview cache.
            updated (datetime.datetime): when the repos were scraped.

        Returns:
            Repos: the snapshot.
        """
        interactive = scraper.interactive_repos
        previews = {
            # the modification time busts the browser cache when it changes
            name: f"{PREVIEWS_URL}{path.name}?v={path.stat().st_mtime_ns}"
            for name, path in fetcher.cached(interactive).items()
        }
        return cls(
            interactive=interactive,
            by_language=scraper.repos_list,
            previews=previews,
            total=len(scraper.repos),
            updated=updated,
        )


class Store:
    """Holds the content of the website.

    The articles and the contacts are loaded once, when the store is created:
    restart the app to publish a new article. The repositories come from
    GitHub; they are saved in the cache folder, so a restart does not need
    GitHub, and `refresh` downloads them again.
    """

    def __init__(
        self,
        site: SiteSettings,
        scraper: ScraperSettings,
        github: GitHub | None = None,
        fetcher: PreviewFetcher | None = None,
    ) -> None:
        """Load the articles, the contacts and the cached repos.

        Args:
            site (SiteSettings): site settings.
            scraper (ScraperSettings): GitHub scraper settings.
            github (GitHub | None, optional): GitHub client. If None, one is
                created from the settings. Defaults to None.
            fetcher (PreviewFetcher | None, optional): preview downloader. If
                None, one is created from the settings. Defaults to None.
        """
        self._site = site
        self._scraper_settings = scraper
        self._github = github or GitHub(scraper.username, scraper.token)
        self._fetcher = fetcher or PreviewFetcher(scraper, self.previews_path)

        self.articles = load_articles(site.blog_path, include_drafts=site.drafts)
        check_slugs(self.articles)
        self.articles_by_slug = {a.slug: a for a in self.articles}
        self.tags = group_by_tag(self.articles)
        self._sources = {
            a.slug: (site.blog_path / f"{a.slug}.md").read_text(encoding="utf-8")
            for a in self.articles
        }

        with (site.data_path / "contacts.toml").open("rb") as f:
            self.contacts: list[dict[str, Any]] = tomllib.load(f)["contacts"]

        self.previews_path.mkdir(parents=True, exist_ok=True)
        self.repos = Repos()
        self.load_cached_repos()

    @property
    def previews_path(self) -> Path:
        """Folder with the downloaded previews, served at PREVIEWS_URL."""
        return self._site.cache_path / "previews"

    @property
    def _repos_path(self) -> Path:
        return self._site.cache_path / REPOS_FILE

    def load_cached_repos(self) -> bool:
        """Load the repos saved by the last refresh, if any.

        Returns:
            bool: True if the cache existed and was loaded.
        """
        if not self._repos_path.is_file():
            logger.info("No cached repos in %s", self._repos_path)
            return False
        try:
            scraper = Scraper(self._scraper_settings, self._github)
            scraper.load_repos(self._repos_path)
        except OSError, ValueError, KeyError, TypeError:
            logger.exception("The cached repos in %s are broken", self._repos_path)
            return False
        updated = datetime.datetime.fromtimestamp(
            self._repos_path.stat().st_mtime, tz=datetime.UTC
        )
        self.repos = Repos.from_scraper(scraper, self._fetcher, updated)
        return True

    def is_stale(self, max_age: datetime.timedelta) -> bool:
        """Check whether the repos should be downloaded again.

        Args:
            max_age (datetime.timedelta): how old the repos can be.

        Returns:
            bool: True if the repos were never downloaded or are too old.
        """
        if self.repos.updated is None:
            return True
        return datetime.datetime.now(tz=datetime.UTC) - self.repos.updated >= max_age

    def refresh(self) -> None:
        """Download the repos and their previews from GitHub.

        It blocks for a while (one request per repository and more), so run it
        in a thread. On failure the current repos are kept.
        """
        logger.info("Refreshing the repos from GitHub")
        scraper = Scraper(self._scraper_settings, self._github)
        scraper.scrape_repos(skip_private=True)
        self._site.cache_path.mkdir(parents=True, exist_ok=True)
        scraper.save_repos(self._repos_path)
        scraper.save_stats(self._site.cache_path / STATS_FILE)
        self._fetcher.fetch(scraper.interactive_repos)

        now = datetime.datetime.now(tz=datetime.UTC)
        self.repos = Repos.from_scraper(scraper, self._fetcher, now)
        logger.info("Refreshed %d repos", self.repos.total)

    def shell_data(self) -> dict[str, Any]:
        """Collect the data the /shell page turns into its fake file system.

        Contacts without an href (the ones revealed by secret.js) are listed
        with their name only, so nothing hidden ends up in the page.

        Returns:
            dict[str, Any]: JSON-serialisable data, embedded in the page.
        """
        repos = self.repos

        def repo(r: Repository, url: str) -> dict[str, str]:
            return {
                "name": r.name.lower(),
                "description": r.description_formatted,
                "date": r.last_push_formatted,
                "url": url,
            }

        built = repos.updated.date() if repos.updated else datetime.date.today()
        return {
            "built": built.isoformat(),
            "repos_total": repos.total,
            "interactive": [repo(r, r.interactive_url) for r in repos.interactive],
            "portfolio": {
                lang.lower().replace(" ", "-"): [repo(r, r.html_url) for r in rs]
                for lang, rs in repos.by_language.items()
            },
            "articles": [
                {
                    "slug": a.slug,
                    "date": a.date_formatted,
                    "url": a.url,
                    "source": self._sources[a.slug],
                }
                for a in self.articles
            ],
            "contacts": [
                {
                    "name": c["name"],
                    "text": c["text"],
                    "label": c["label"],
                    "href": c.get("href"),
                }
                for c in self.contacts
            ],
        }
