import re

import pytest

from app.main import create_app
from tests.test_access import Browser


def test_courseguard_has_previewable_web_registration():
    import tomllib
    from app.database import ROOT

    path = ROOT / "artifacts/courseguard-web/.replit-artifact/artifact.toml"
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    assert config["kind"] == "web"
    assert config["previewPath"] == "/"
    service = next(row for row in config["services"] if "/" in row.get("paths", []))
    assert "scripts/run_service.py" in service["development"]["run"]


@pytest.mark.parametrize("path", ["/", "/login", "/documentation/case-study"])
def test_preview_links_remain_same_origin_behind_proxy(engine, path):
    browser = Browser(create_app(engine), origin="http://localhost")
    response = browser.get(path)
    assert response.status_code == 200
    links = re.findall(r'(?:href|src)="([^"]+)"', response.text)
    assert "/static/style.css" in links
    assert "/static/forms.css" in links
    assert all(link.startswith(("/", "#")) for link in links)
    for asset in ("/static/style.css", "/static/forms.css"):
        assert browser.get(asset).status_code == 200
