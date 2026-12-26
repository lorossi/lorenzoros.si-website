"""Tests for the web application, with the real templates and static files."""

import asyncio
import datetime
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.content import Store, compute_unique_id
from app.github import GitHub
from app.main import CACHE_IMMUTABLE, CACHE_PAGE, create_app, refresh_loop
from app.previews import PreviewFetcher
from app.repository import Repository
from app.settings import ScraperSettings, SiteSettings

ROOT = Path(__file__).resolve().parent.parent

SETTINGS = f"""
[Scraper]
username = "someone"

[Site]
templates_path = "{(ROOT / "app" / "templates").as_posix()}"
static_path = "{(ROOT / "public_html").as_posix()}"
data_path = "{(ROOT / "app" / "data").as_posix()}"
blog_path = "blog"
cache_path = "cache"
refresh_hours = 0
"""

REPOS = [
    Repository(
        name="cool-toy",
        html_url="https://github.com/someone/cool-toy",
        created_at="2024-01-01T00:00:00Z",
        description="a toy.",
        topics=["interactive"],
        homepage="https://someone.github.io/cool-toy",
    ),
    Repository(
        name="serious-lib",
        html_url="https://github.com/someone/serious-lib",
        created_at="2023-01-01T00:00:00Z",
        topics=["released"],
        languages=[{"language": "Python", "size": 10}],
    ),
]


class FakeGitHub(GitHub):
    def __init__(self, repos: list[Repository] | Exception) -> None:
        super().__init__("someone", "")
        self.repos = repos
        self.calls = 0

    def get_repos(self, *, skip_private: bool = True) -> list[Repository]:  # ruff: ignore[unused-method-argument]
        self.calls += 1
        if isinstance(self.repos, Exception):
            raise self.repos
        return self.repos

    def get_last_commit_date(
        self,
        repo: Repository,  # ruff: ignore[unused-method-argument]
        ignored_messages: list[str],  # ruff: ignore[unused-method-argument]
    ) -> str | None:
        return None


def write_article(blog: Path, slug: str, **extra: Any) -> None:
    meta = {"title": f'"{slug}"', "date": "2026-01-02", **extra}
    front = "\n".join(f"{k} = {v}" for k, v in meta.items())
    (blog / f"{slug}.md").write_text(f"+++\n{front}\n+++\nHi $x$\n", encoding="utf-8")


@pytest.fixture
def settings_path(tmp_path: Path) -> Path:
    blog = tmp_path / "blog"
    blog.mkdir()
    write_article(blog, "first", tags='["x", "c++"]')
    write_article(blog, "second", tags='["x"]', date="2025-05-05")
    write_article(blog, "secret", draft="true")
    (blog / "first").mkdir()
    (blog / "first" / "pic.png").write_bytes(b"png")
    (tmp_path / "private.txt").write_text("private")
    path = tmp_path / "settings.toml"
    path.write_text(SETTINGS, encoding="utf-8")
    return path


def make_store(settings_path: Path, github: GitHub) -> Store:
    site = SiteSettings.from_toml(settings_path)
    scraper = ScraperSettings.from_toml(settings_path)
    fetcher = PreviewFetcher(scraper, site.cache_path / "previews", offline=True)
    return Store(site, scraper, github=github, fetcher=fetcher)


@pytest.fixture
def store(settings_path: Path) -> Store:
    store = make_store(settings_path, FakeGitHub(REPOS))
    store.refresh()
    return store


@pytest.fixture
def client(settings_path: Path, store: Store) -> Iterator[TestClient]:
    with TestClient(create_app(settings_path, store)) as client:
        yield client


def test_homepage(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["cache-control"] == CACHE_PAGE
    assert "cool toy" in response.text  # interactive
    assert "serious lib" in response.text  # portfolio
    assert "/blog/first/" in response.text  # latest articles


def test_head_requests(client: TestClient) -> None:
    assert client.head("/").status_code == 200
    assert client.head("/blog/first/").status_code == 200


def test_blog_index_hides_drafts(client: TestClient) -> None:
    response = client.get("/blog/")
    assert response.status_code == 200
    assert "/blog/first/" in response.text
    assert "/blog/second/" in response.text
    assert "/blog/secret/" not in response.text
    assert client.get("/blog/secret/").status_code == 404


def test_tag_pages(client: TestClient) -> None:
    response = client.get("/blog/tag/c%2B%2B/")
    assert response.status_code == 200
    assert "/blog/first/" in response.text
    assert "/blog/second/" not in response.text
    assert client.get("/blog/tag/nope/").status_code == 404


def test_article(client: TestClient) -> None:
    response = client.get("/blog/first/")
    assert response.status_code == 200
    assert "<math" in response.text


@pytest.mark.parametrize(
    ("url", "location"),
    [
        ("/blog", "/blog/"),
        ("/shell", "/shell/"),
        ("/blog/first", "/blog/first/"),
        ("/blog/tag/x", "/blog/tag/x/"),
    ],
)
def test_trailing_slash_redirects(client: TestClient, url: str, location: str) -> None:
    response = client.get(url, follow_redirects=False)
    assert response.status_code in {307, 308}
    assert response.headers["location"].endswith(location)


def test_blog_files(client: TestClient) -> None:
    assert client.get("/blog/first/pic.png").content == b"png"
    assert client.get("/blog/first.md").status_code == 404  # sources are private
    assert client.get("/blog/secret.md").status_code == 404
    assert client.get("/blog/%2E%2E/private.txt").status_code == 404
    assert client.get("/blog/..%2Fprivate.txt").status_code == 404


def test_404_page(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert "404: page not found" in response.text
    assert client.get("/css/nope.css").status_code == 404


def test_static_files(client: TestClient) -> None:
    unique_id = compute_unique_id(ROOT / "public_html")
    page = client.get("/").text
    assert f"/css/style.css?{unique_id}" in page

    response = client.get(f"/css/style.css?{unique_id}")
    assert response.status_code == 200
    assert response.headers["cache-control"] == CACHE_IMMUTABLE
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/assets/img/photo.png").status_code == 200


def test_shell(client: TestClient) -> None:
    response = client.get("/shell/")
    assert response.status_code == 200
    raw = re.search(r'id="shell-data"[^>]*>(.*?)</script>', response.text, re.DOTALL)
    assert raw is not None
    data = json.loads(raw.group(1))
    assert [a["slug"] for a in data["articles"]] == ["first", "second"]
    assert data["repos_total"] == 2
    assert all("secret" not in c or c["href"] is None for c in data["contacts"])


def test_healthz(client: TestClient) -> None:
    data = client.get("/healthz").json()
    assert data["articles"] == 2
    assert data["repos"] == 2
    assert data["repos_updated"] is not None
    assert data["last_refresh_error"] is None


def test_repos_are_cached_between_restarts(settings_path: Path, store: Store) -> None:
    github = FakeGitHub(RuntimeError("GitHub is down"))
    restarted = make_store(settings_path, github)
    assert restarted.repos.total == store.repos.total
    assert not restarted.is_stale(datetime.timedelta(hours=1))
    assert github.calls == 0


def test_failed_refresh_keeps_the_site_up(settings_path: Path) -> None:
    store = make_store(settings_path, FakeGitHub(RuntimeError("GitHub is down")))
    app = create_app(settings_path, store)

    async def run_briefly(app: FastAPI) -> None:
        # after a failure the loop waits to retry: stop it there
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(refresh_loop(app, None), timeout=0.5)

    asyncio.run(run_briefly(app))
    assert "GitHub is down" in app.state.last_refresh_error
    with TestClient(app) as client:
        assert client.get("/").status_code == 200


def test_article_named_tag_is_rejected(settings_path: Path) -> None:
    write_article(settings_path.parent / "blog", "tag")
    with pytest.raises(ValueError, match="reserved"):
        make_store(settings_path, FakeGitHub(REPOS))


def test_real_blog_posts_render(tmp_path: Path) -> None:
    """The articles in the repository must parse and render."""
    path = tmp_path / "settings.toml"
    blog = (ROOT / "blog").as_posix()
    path.write_text(
        SETTINGS.replace('blog_path = "blog"', f'blog_path = "{blog}"')
        + "drafts = true\n",
        encoding="utf-8",
    )
    store = make_store(path, FakeGitHub([]))
    with TestClient(create_app(path, store)) as client:
        for article in store.articles:
            assert client.get(article.url).status_code == 200
        assert client.get("/blog/doctor-llm/1.png").status_code == 200
