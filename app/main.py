"""The website, as a FastAPI application.

Run it with `uvicorn --factory app.main:create_app`.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime
import logging
import os
from collections.abc import AsyncGenerator, Awaitable, Callable
from pathlib import Path
from typing import Any

import jinja2
from fastapi import APIRouter, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.article import group_by_year, tag_url
from app.content import PREVIEWS_URL, Store, compute_unique_id
from app.settings import ScraperSettings, SiteSettings

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
LATEST_ARTICLES = 3  # how many articles the homepage shows
RETRY_DELAY = 15 * 60  # seconds to wait after a failed refresh

# Cache-Control values; CSS and JS urls end with ?<hash of the static files>,
# and previews with ?v=<mtime>, so a versioned url never changes content
CACHE_IMMUTABLE = "public, max-age=31536000, immutable"
CACHE_STATIC = "public, max-age=3600"
CACHE_PAGE = "no-cache"

PAGE_METHODS = ["GET", "HEAD"]

router = APIRouter()


def default_settings_path() -> Path:
    """Find the settings file.

    Returns:
        Path: $SETTINGS_FILE if set, else settings.toml in the repository root
            if it exists, else settings.example.toml (whose values can be
            overridden by environment variables).
    """
    if env := os.environ.get("SETTINGS_FILE"):
        return Path(env)
    local = ROOT / "settings.toml"
    return local if local.is_file() else ROOT / "settings.example.toml"


def _store(request: Request) -> Store:
    return request.app.state.store


def _render(
    request: Request,
    template: str,
    context: dict[str, Any] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    templates: Jinja2Templates = request.app.state.templates
    return templates.TemplateResponse(
        request, template, context or {}, status_code=status_code
    )


@router.api_route("/", methods=PAGE_METHODS, response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    """Render the homepage.

    Args:
        request (Request): the request.

    Returns:
        HTMLResponse: the page.
    """
    store = _store(request)
    return _render(
        request,
        "index.html",
        {
            "interactive_repos": store.repos.interactive,
            "previews": store.repos.previews,
            "repos_list": store.repos.by_language,
            "contacts": store.contacts,
            "latest_articles": store.articles[:LATEST_ARTICLES],
        },
    )


@router.api_route("/shell/", methods=PAGE_METHODS, response_class=HTMLResponse)
def shell(request: Request) -> HTMLResponse:
    """Render the website as a fake terminal.

    Args:
        request (Request): the request.

    Returns:
        HTMLResponse: the page.
    """
    return _render(request, "shell.html", {"shell": _store(request).shell_data()})


def _blog_index(request: Request, active_tag: str | None) -> HTMLResponse:
    store = _store(request)
    shown = store.tags[active_tag] if active_tag else store.articles
    return _render(
        request,
        "blog.html",
        {
            "total": len(store.articles),
            "tags": {tag: len(tagged) for tag, tagged in store.tags.items()},
            "active_tag": active_tag,
            "shown": len(shown),
            "years": group_by_year(shown),
        },
    )


@router.api_route("/blog/", methods=PAGE_METHODS, response_class=HTMLResponse)
def blog(request: Request) -> HTMLResponse:
    """Render the list of the articles.

    Args:
        request (Request): the request.

    Returns:
        HTMLResponse: the page.
    """
    return _blog_index(request, None)


@router.api_route("/blog/tag/{tag}/", methods=PAGE_METHODS, response_class=HTMLResponse)
def blog_tag(request: Request, tag: str) -> HTMLResponse:
    """Render the list of the articles with a tag.

    Args:
        request (Request): the request.
        tag (str): the tag.

    Returns:
        HTMLResponse: the page.

    Raises:
        HTTPException: 404 if no article has the tag.
    """
    if tag not in _store(request).tags:
        raise HTTPException(status_code=404)
    return _blog_index(request, tag)


@router.api_route("/blog/{slug}/", methods=PAGE_METHODS, response_class=HTMLResponse)
def article(request: Request, slug: str) -> HTMLResponse:
    """Render an article.

    Args:
        request (Request): the request.
        slug (str): the article name.

    Returns:
        HTMLResponse: the page.

    Raises:
        HTTPException: 404 if there is no such article.
    """
    found = _store(request).articles_by_slug.get(slug)
    if found is None:
        raise HTTPException(status_code=404)
    return _render(request, "article.html", {"article": found})


@router.api_route("/blog/{path:path}", methods=PAGE_METHODS)
def blog_file(request: Request, path: str) -> Response:
    """Serve a file of the blog folder (e.g. an image of an article).

    The Markdown sources are not served: drafts must stay private. A page url
    without the final slash is redirected to the url with it.

    Args:
        request (Request): the request.
        path (str): the path inside the blog folder.

    Returns:
        Response: the file, or a redirect.

    Raises:
        HTTPException: 404 if there is no such file.
    """
    store = _store(request)
    tag = path.removeprefix("tag/") if path.startswith("tag/") else None
    if path in store.articles_by_slug or (tag is not None and tag in store.tags):
        return RedirectResponse(f"{request.url.path}/", status_code=308)

    root: Path = request.app.state.settings.blog_path.resolve()
    file = (root / path).resolve()
    if not file.is_relative_to(root) or file.suffix == ".md" or not file.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(file)


@router.get("/healthz")
def healthz(request: Request) -> dict[str, Any]:
    """Report the state of the content, for monitoring.

    Args:
        request (Request): the request.

    Returns:
        dict[str, Any]: the counts, and when and how the last refresh went.
    """
    store = _store(request)
    updated = store.repos.updated
    return {
        "status": "ok",
        "articles": len(store.articles),
        "repos": store.repos.total,
        "repos_updated": updated.isoformat() if updated else None,
        "last_refresh_error": request.app.state.last_refresh_error,
    }


def not_found(request: Request, exc: StarletteHTTPException) -> Response:
    """Render the 404 page; other HTTP errors keep the default response.

    Args:
        request (Request): the request.
        exc (Exception): the HTTP exception.

    Returns:
        Response: the error page.
    """
    if exc.status_code != 404:  # ruff: ignore[magic-value-comparison]
        return Response(status_code=exc.status_code, headers=exc.headers)
    return _render(request, "404.html", status_code=404)


async def cache_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Set Cache-Control on the responses that do not have one.

    Args:
        request (Request): the request.
        call_next (Callable[[Request], Awaitable[Response]]): the app.

    Returns:
        Response: the response, with Cache-Control.
    """
    response = await call_next(request)
    if "cache-control" in response.headers:
        return response
    content_type = response.headers.get("content-type", "")
    if response.status_code >= 300 or content_type.startswith(  # ruff: ignore[magic-value-comparison]
        ("text/html", "application/json")
    ):
        response.headers["cache-control"] = CACHE_PAGE
    elif request.url.query:
        response.headers["cache-control"] = CACHE_IMMUTABLE
    else:
        response.headers["cache-control"] = CACHE_STATIC
    return response


async def refresh_loop(app: FastAPI, every: datetime.timedelta | None) -> None:
    """Keep the GitHub data up to date.

    The data is refreshed at once if it is missing or older than `every`,
    then every `every`. A failed refresh keeps the current data and is
    retried sooner.

    Args:
        app (FastAPI): the application.
        every (datetime.timedelta | None): time between two refreshes. If None,
            the data is downloaded only if there is none.
    """
    store: Store = app.state.store
    stale_after = every or datetime.timedelta.max
    while True:
        delay = every.total_seconds() if every else None
        if store.is_stale(stale_after):
            try:
                await asyncio.to_thread(store.refresh)
            except Exception as e:  # the site must stay up
                logger.exception("Refreshing the repos failed")
                app.state.last_refresh_error = f"{type(e).__name__}: {e}"
                delay = RETRY_DELAY
            else:
                app.state.last_refresh_error = None
        if delay is None:
            return
        await asyncio.sleep(delay)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Run the GitHub refresh in the background while the app is up.

    Args:
        app (FastAPI): the application.

    Yields:
        None: while the app is running.
    """
    hours = app.state.settings.refresh_hours
    every = datetime.timedelta(hours=hours) if hours > 0 else None
    task = asyncio.create_task(refresh_loop(app, every))
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def _static_routes(app: FastAPI, static_path: Path, previews_path: Path) -> None:
    """Serve the static files: each folder is mounted, each file routed.

    The folders are mounted one by one instead of mounting the whole static
    folder at /, which would answer every url and hide the pages' 404s and
    trailing-slash redirects.

    Args:
        app (FastAPI): the application.
        static_path (Path): the static folder.
        previews_path (Path): the folder with the downloaded previews.
    """
    # before /assets, which would otherwise answer for it
    app.mount(PREVIEWS_URL.rstrip("/"), StaticFiles(directory=previews_path))
    for entry in sorted(static_path.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            app.mount(f"/{entry.name}", StaticFiles(directory=entry))
        elif entry.is_file():

            def serve(file: Path = entry) -> FileResponse:
                return FileResponse(file)

            app.add_api_route(
                f"/{entry.name}", serve, methods=PAGE_METHODS, include_in_schema=False
            )


def create_app(
    settings_path: Path | None = None, store: Store | None = None
) -> FastAPI:
    """Create the application.

    Args:
        settings_path (Path | None, optional): settings file. If None,
            `default_settings_path()` is used. Defaults to None.
        store (Store | None, optional): content of the website. If None, it is
            loaded as the settings say. Defaults to None.

    Returns:
        FastAPI: the application.
    """
    # uvicorn only configures its own loggers: show the app's too
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )
    settings_path = settings_path or default_settings_path()
    logger.info("Loading settings from %s", settings_path)
    settings = SiteSettings.from_toml(settings_path)
    store = store or Store(settings, ScraperSettings.from_toml(settings_path))

    environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(settings.templates_path),
        autoescape=jinja2.select_autoescape(),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template_globals: dict[str, Any] = {
        "unique_id": compute_unique_id(settings.static_path),
        "tag_url": tag_url,
    }
    environment.globals.update(template_globals)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.store = store
    app.state.templates = Jinja2Templates(env=environment)
    app.state.last_refresh_error = None

    app.include_router(router)
    _static_routes(app, settings.static_path, store.previews_path)
    app.exception_handler(StarletteHTTPException)(not_found)
    app.middleware("http")(cache_headers)
    return app
