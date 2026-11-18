import pytest

from app.documentation import render_document
from app.main import create_app
from tests.test_access import Browser


def test_documentation_renders_without_enabling_untrusted_html():
    result = str(render_document(
        '# Heading\n\n**Strong** and `code` [safe](validation.md)\n\n'
        '<script>alert(1)</script> [bad](javascript:alert)\n\n'
        '| A | B |\n| --- | --- |\n| 1 | 2 |\n\n```\n<img src=x>\n```',
        {"validation.md": "/documentation/validation"},
    ))
    assert "<h1>Heading</h1>" in result
    assert '<a href="/documentation/validation">' in result
    assert "<table>" in result and "<strong>Strong</strong>" in result
    assert "<script>" not in result and "<img" not in result
    assert 'href="javascript:' not in result
    assert "&lt;img src=x&gt;" in result


@pytest.mark.parametrize("slug", ["validation", "api", "auditing", "case-study",
                                 "demo-script", "portfolio-materials"])
def test_public_documentation_pages_render_registered_content(engine, slug):
    response = Browser(create_app(engine)).get(f"/documentation/{slug}")
    assert response.status_code == 200
    assert '<article class="panel document">' in response.text


def test_only_allowlisted_synthetic_evidence_is_public(engine):
    browser = Browser(create_app(engine))
    response = browser.get("/evidence/ownership-fixed.txt")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "[REDACTED]" in response.text
    assert browser.get("/evidence/unknown.txt").status_code == 404
    assert browser.get("/evidence/.env").status_code == 404
