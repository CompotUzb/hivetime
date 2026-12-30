"""Tests for the Profile page: its cookie routes under /dashboard/data/profile (Q191 to Q198)."""

import pytest
from test_auth import MEMBER
from test_dashboard import signed_in

# The fixtures are imported so pytest finds them in this module too.
from test_projects import member, owner  # noqa: F401
from test_time_entries import task, uploaded  # noqa: F401
from test_web_projects import as_member, write

from app.routers import dashboard

PROFILE = "/dashboard/data/profile"


def profile(client, **params):
    response = client.get(PROFILE, params=params, follow_redirects=False)
    assert response.status_code == 200, response.text
    return response.json()


# The page and the name


def test_the_profile_page_serves_the_web_app_on_reload(client, owner, tmp_path, monkeypatch):  # noqa: F811
    (tmp_path / "index.html").write_text("<title>hivetime</title>")
    monkeypatch.setattr(dashboard, "WEB_DIST", tmp_path)
    signed_in(client)

    response = client.get("/dashboard/profile", follow_redirects=False)

    assert (response.status_code, response.text) == (200, "<title>hivetime</title>")


def test_the_profile_needs_a_login(client):
    for response in (client.get(PROFILE, follow_redirects=False), write(client, "PATCH", PROFILE, name="Eve")):
        assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_a_name_replaces_the_email_everywhere(client, owner, member, task):  # noqa: F811
    uploaded(client, member, task)
    as_member(client)
    assert profile(client)["me"]["name"] is None

    response = write(client, "PATCH", PROFILE, name="  Bob Lee ")

    assert response.status_code == 200
    assert profile(client)["me"]["name"] == "Bob Lee"
    assert client.get("/api/auth/me", headers=member).json()["name"] == "Bob Lee"
    signed_in(client)
    [entry] = client.get("/dashboard/data/time", params={"week": "2026-12-08"}).json()["entries"]
    assert entry["person"] == "Bob Lee"
    people = client.get("/dashboard/data/members").json()["members"]
    assert [(p["name"], p["email"]) for p in people] == [(None, "ada@example.com"), ("Bob Lee", MEMBER["email"])]


def test_an_empty_name_brings_the_email_back(client, owner):  # noqa: F811
    signed_in(client)
    write(client, "PATCH", PROFILE, name="Ada")

    assert write(client, "PATCH", PROFILE, name="  ").json()["name"] is None


@pytest.mark.parametrize("name", ["x" * 101, "Ada\nLee"])
def test_a_name_that_does_not_fit_is_refused(client, owner, name):  # noqa: F811
    signed_in(client)

    assert write(client, "PATCH", PROFILE, name=name).status_code == 422
    assert profile(client)["me"]["name"] is None


def test_a_name_from_another_origin_is_refused(client, owner):  # noqa: F811
    signed_in(client)

    assert write(client, "PATCH", PROFILE, origin="http://evil.example", name="Eve").status_code == 403
    assert profile(client)["me"]["name"] is None
