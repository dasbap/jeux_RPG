"""Journal artwork is served as binary data without needing a game database."""

from pathlib import Path

import pytest
from test_serverless import request

from jeuxRPG.multiplayer.client_assets import JOURNAL_ASSETS
from jeuxRPG.multiplayer.serverless import Application


@pytest.mark.parametrize("name", JOURNAL_ASSETS)
def test_public_journal_artwork_is_served_without_opening_player_storage(name):
    def no_database():
        raise AssertionError("Static artwork must not open player storage")

    app = Application(no_database, {})
    result = request(app, "/" + name)
    expected = Path("jeuxRPG/multiplayer/web", name).read_bytes()
    assert result["status"] == 200
    assert result["body"] == expected
    assert result["headers"]["Content-Type"] == (
        "image/png" if name.endswith(".png") else "image/svg+xml"
    )


def test_public_client_loads_the_journal_with_external_csp_compatible_resources():
    app = Application(lambda: None, {})
    index = request(app, "/")["body"]
    assert b'src="/journal_ui.js"' in index
    assert b'href="/journal.css"' in index
    assert request(app, "/journal.css")["status"] == 200
    assert request(app, "/journal_ui.js")["status"] == 200
