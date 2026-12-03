import os
import sys
from xml.etree import ElementTree as etree

import pytest
import sphinx
from git import Repo

NAMESPACES = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
}


def remove_stale_sitemap(app):
    """The outdir is shared between tests using the same root."""
    sitemap = app.outdir / "sitemap.xml"
    if os.path.exists(sitemap):
        os.remove(sitemap)


# On Sphinx < 7.3, conf.py values aren't visible during extension setup(),
# so sphinx_last_updated_by_git must be listed in extensions explicitly.
LAZY_CONFIG = sphinx.version_info[:2] >= (7, 3)


def get_urls(app):
    doc = etree.parse(app.outdir / "sitemap.xml")
    return {e.text for e in doc.findall(".//sm:loc", NAMESPACES)}


@pytest.mark.sphinx(
    "html",
    freshenv=True,
    confoverrides={
        "html_baseurl": "https://example.org/docs/",
        "language": "en",
        "sitemap_locales": ["es", "pt_BR"],
    },
)
def test_explicit_locales(app, status, warning):
    """Tests alternate links for explicit locales, with hreflang underscores → dashes."""
    app.warningiserror = True
    app.build()
    doc = etree.parse(app.outdir / "sitemap.xml")
    url = next(
        u
        for u in doc.findall("sm:url", NAMESPACES)
        if u.find("sm:loc", NAMESPACES).text == "https://example.org/docs/en/index.html"
    )
    links = {
        (link.get("hreflang"), link.get("href"))
        for link in url.findall("xhtml:link", NAMESPACES)
    }
    assert links == {
        ("es", "https://example.org/docs/es/index.html"),
        ("pt-BR", "https://example.org/docs/pt_BR/index.html"),
    }


@pytest.mark.sphinx(
    "html",
    testroot="locales",
    freshenv=True,
    confoverrides={
        "html_baseurl": "https://example.org/docs/",
        "language": "en",
        "sitemap_locales": [None],
    },
)
def test_locales_none(app, status, warning):
    """Tests that [None] disables alternate links even when locale dirs exist."""
    app.warningiserror = True
    app.build()
    doc = etree.parse(app.outdir / "sitemap.xml")
    assert doc.findall(".//xhtml:link", NAMESPACES) == []


@pytest.mark.sphinx(
    "html",
    testroot="locales",
    freshenv=True,
    confoverrides={"html_baseurl": "https://example.org/docs/", "language": "en"},
)
def test_locales_autodetect(app, status, warning):
    """Tests that locales are detected from locale_dirs subdirectories."""
    app.warningiserror = True
    app.build()
    doc = etree.parse(app.outdir / "sitemap.xml")
    hreflangs = {
        link.get("hreflang") for link in doc.findall(".//xhtml:link", NAMESPACES)
    }
    assert hreflangs == {"es", "pt-BR"}


@pytest.mark.sphinx("html", freshenv=True, confoverrides={"language": "en"})
def test_no_baseurl(app, status, warning):
    """Tests that a missing html_baseurl warns and skips the sitemap."""
    remove_stale_sitemap(app)
    app.build()
    assert "sitemap.xml" not in os.listdir(app.outdir)
    assert "html_baseurl is required" in warning.getvalue()


@pytest.mark.sphinx(
    "html",
    freshenv=True,
    confoverrides={
        "html_baseurl": "https://example.org/docs/",
        "language": "en",
        "version": "1.0",
    },
)
def test_version(app, status, warning):
    """Tests that version is included in URLs."""
    app.warningiserror = True
    app.build()
    assert "https://example.org/docs/en/1.0/index.html" in get_urls(app)


@pytest.mark.sphinx(
    "html",
    freshenv=True,
    confoverrides={
        "html_baseurl": "https://example.org/docs/",
        "language": "en",
        "sitemap_excludes": ["*"],
    },
)
def test_all_excluded(app, status, warning):
    """Tests that no sitemap is written when every page is excluded."""
    app.warningiserror = True
    remove_stale_sitemap(app)
    app.build()
    assert "sitemap.xml" not in os.listdir(app.outdir)
    assert "No pages generated" in status.getvalue()


@pytest.mark.sphinx(
    "dirhtml",
    testroot="nested",
    freshenv=True,
    confoverrides={"html_baseurl": "https://example.org/docs/", "language": "en"},
)
def test_dirhtml_nested_index(app, status, warning):
    """Tests that nested index pages map to their directory in dirhtml."""
    app.warningiserror = True
    app.build()
    assert get_urls(app) == {
        f"https://example.org/docs/en/{d}"
        for d in ["", "sub/", "sub/page/", "genindex/", "search/"]
    }


@pytest.fixture
def git_repo(app):
    repo = Repo.init(app.srcdir)
    repo.index.add([f for f in os.listdir(app.srcdir) if f != ".git"])
    repo.index.commit("test: creating git record for files")


def get_lastmods(app):
    doc = etree.parse(app.outdir / "sitemap.xml")
    return {
        u.find("sm:loc", NAMESPACES).text: u.find("sm:lastmod", NAMESPACES)
        for u in doc.findall("sm:url", NAMESPACES)
    }


@pytest.mark.sphinx(
    "html",
    testroot="lastmod-explicit",
    freshenv=True,
    confoverrides={"html_baseurl": "https://example.org/docs/", "language": "en"},
)
def test_lastmod_explicit_extension(app, git_repo, status, warning):
    """Tests lastmod when sphinx_last_updated_by_git is listed in extensions."""
    app.warningiserror = True
    app.build()
    index_lastmod = get_lastmods(app)["https://example.org/docs/en/index.html"]
    assert index_lastmod is not None
    assert index_lastmod.text.endswith("Z")


@pytest.mark.sphinx(
    "html",
    testroot="lastmod",
    freshenv=True,
    confoverrides={"html_baseurl": "https://example.org/docs/", "language": "en"},
)
def test_lastmod(app, git_repo, status, warning):
    """Tests lastmod when only sitemap_show_lastmod is set.

    Sphinx >= 7.3 loads the git extension automatically; older versions warn and
    disable lastmod instead of failing the build.
    """
    app.build()
    index_lastmod = get_lastmods(app)["https://example.org/docs/en/index.html"]
    if LAZY_CONFIG:
        assert index_lastmod is not None
        assert index_lastmod.text.endswith("Z")
    else:
        assert index_lastmod is None
        assert "Add it to extensions in conf.py" in warning.getvalue()


@pytest.fixture
def hide_lastmod_extension(monkeypatch):
    monkeypatch.setitem(sys.modules, "sphinx_last_updated_by_git", None)


@pytest.mark.sphinx(
    "html",
    testroot="lastmod",
    freshenv=True,
    confoverrides={"html_baseurl": "https://example.org/docs/", "language": "en"},
)
def test_lastmod_extension_missing(hide_lastmod_extension, app, status, warning):
    """Tests that lastmod is disabled with a warning if the git extension is missing."""
    app.build()
    assert "sphinx_last_updated_by_git" in warning.getvalue()
    assert app.config.sitemap_show_lastmod is False
    doc = etree.parse(app.outdir / "sitemap.xml")
    assert doc.findall(".//sm:lastmod", NAMESPACES) == []
