"""Tests for the Profile page: its cookie routes under /dashboard/data/profile (Q191 to Q198)."""

from datetime import date

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session
from test_auth import MEMBER, OWNER, bearer, login, token_for
from test_dashboard import signed_in

# The fixtures are imported so pytest finds them in this module too.
from test_projects import member, owner  # noqa: F401
from test_time_entries import task, uploaded  # noqa: F401
from test_web_projects import as_member, write

from app.models import Token
from app.routers import dashboard
from app.services import auth, dashboard as dashboard_service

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


# The password (Q195)

NEW_PASSWORD = "purple monkey"


def change_password(client, current=OWNER["password"], new=NEW_PASSWORD, **more):
    return write(client, "POST", f"{PROFILE}/password", current=current, new=new, **more)


def test_a_new_password_ends_every_other_login(client, owner, member):  # noqa: F811
    other = bearer(token_for(client))
    signed_in(client)

    assert change_password(client).status_code == 204

    assert login(client).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200
    assert client.get("/api/auth/me", headers=other).status_code == 401
    # This browser and other people stay logged in.
    assert profile(client)["me"]["email"] == OWNER["email"]
    assert client.get("/api/auth/me", headers=member).status_code == 200


def test_a_wrong_current_password_changes_nothing(client, owner):  # noqa: F811
    signed_in(client)

    response = change_password(client, current="wrong horse")

    assert (response.status_code, response.json()["detail"]) == (400, "The current password is wrong.")
    assert login(client).status_code == 200
    assert client.get("/api/auth/me", headers=owner).status_code == 200


def test_a_short_new_password_is_refused_without_repeating_it(client, owner):  # noqa: F811
    signed_in(client)

    response = change_password(client, new="pigeon")

    assert response.status_code == 422
    assert "pigeon" not in response.text and OWNER["password"] not in response.text
    assert login(client).status_code == 200


def test_the_password_needs_a_login_and_this_origin(client, owner):  # noqa: F811
    assert change_password(client).status_code == 303
    signed_in(client)
    assert change_password(client, origin="http://evil.example").status_code == 403
    assert login(client).status_code == 200


# Logins (Q196)

CHROME = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"


@pytest.mark.parametrize(("agent", "device"), [
    (CHROME, "Chrome on Linux"),
    (f"{CHROME} Edg/143.0.0.0", "Edge on Linux"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:145.0) Gecko/20100101 Firefox/145.0", "Firefox on Windows"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/19.0 Safari/605.1.15",
     "Safari on Mac"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X) AppleWebKit/605.1.15 Version/19.0 Mobile/15E148 Safari/604.1",
     "Safari on iPhone"),
    ("Mozilla/5.0 (Linux; Android 16; SM-S918B) AppleWebKit/537.36 Chrome/143.0.0.0 Mobile Safari/537.36",
     "Chrome on Android"),
    ("hivetime/0.1.0 (Linux)", "Desktop app on Linux"),
    ("ureq/3.1.4", "Desktop app"),
    ("curl/8.0", None),
    (None, None),
])
def test_the_device_comes_from_the_user_agent(agent, device):
    assert auth.device_name(agent) == device


def test_the_profile_lists_only_my_logins_newest_first(client, owner, member):  # noqa: F811
    client.post("/api/auth/login", json=OWNER | {"organization_name": None}, headers={"User-Agent": "hivetime/0.1.0 (Linux)"})
    client.headers["User-Agent"] = CHROME
    signed_in(client)

    logins = profile(client)["logins"]

    assert len(logins) == 3
    assert (logins[0]["device"], logins[0]["current"]) == ("Chrome on Linux", True)
    assert [x["current"] for x in logins[1:]] == [False, False]
    assert "Desktop app on Linux" in [x["device"] for x in logins]
    assert len(logins[0]["since"]) == 10


def test_a_login_from_before_devices_has_none(client, owner, engine):  # noqa: F811
    signed_in(client)
    with Session(engine) as session:
        session.execute(update(Token).values(device=None))
        session.commit()

    assert {x["device"] for x in profile(client)["logins"]} == {None}


def test_ending_one_login_logs_out_that_device_only(client, owner):  # noqa: F811
    second = bearer(token_for(client))
    signed_in(client)
    [oldest] = [x for x in profile(client)["logins"] if x["id"] == auth._hash_token(owner["Authorization"][7:])]

    assert write(client, "DELETE", f"{PROFILE}/logins/{oldest['id']}").status_code == 204

    assert client.get("/api/auth/me", headers=owner).status_code == 401
    assert client.get("/api/auth/me", headers=second).status_code == 200
    assert len(profile(client)["logins"]) == 2


def test_another_persons_login_can_not_be_ended(client, owner, member):  # noqa: F811
    signed_in(client)
    theirs = auth._hash_token(member["Authorization"][7:])

    assert write(client, "DELETE", f"{PROFILE}/logins/{theirs}").status_code == 404
    assert client.get("/api/auth/me", headers=member).status_code == 200


def test_ending_all_others_keeps_this_browser(client, owner, member):  # noqa: F811
    signed_in(client)

    assert write(client, "DELETE", f"{PROFILE}/logins").status_code == 204

    [only] = profile(client)["logins"]
    assert only["current"] is True
    assert client.get("/api/auth/me", headers=owner).status_code == 401
    assert client.get("/api/auth/me", headers=member).status_code == 200


# Hours (Q197). Tashkent is UTC+5, so 19:00 UTC is local midnight.


def hours_on(client, monkeypatch, today):
    monkeypatch.setattr(dashboard_service, "local_today", lambda: today)
    return profile(client)["hours"]


def test_hours_of_the_week_the_month_and_all_time(client, owner, member, task, monkeypatch):  # noqa: F811
    # Monday Nov 30: one hour of it before local midnight, on Sunday Nov 29.
    uploaded(client, member, task, started_at="2026-11-29T18:00:00Z", stopped_at="2026-11-29T21:00:00Z")
    # Monday Nov 30, 23:00 to 01:00 local, over the end of the month.
    uploaded(client, member, task, client_id="7c2d1e4f-5a6b-4c7d-8e9f-0a1b2c3d4e50",
             started_at="2026-11-30T18:00:00Z", stopped_at="2026-11-30T20:00:00Z")
    uploaded(client, owner, task, client_id="7c2d1e4f-5a6b-4c7d-8e9f-0a1b2c3d4e51",
             started_at="2026-12-01T06:00:00Z", stopped_at="2026-12-01T07:00:00Z")
    as_member(client)

    assert hours_on(client, monkeypatch, date(2026, 12, 2)) == {
        "week": 4 * 3600, "month": 3600, "total": 5 * 3600, "activity": None,
    }
    assert hours_on(client, monkeypatch, date(2027, 1, 20)) == {
        "week": 0, "month": 0, "total": 5 * 3600, "activity": None,
    }


def test_the_owners_hours_are_their_own(client, owner, member, task, monkeypatch):  # noqa: F811
    uploaded(client, member, task)
    signed_in(client)

    assert hours_on(client, monkeypatch, date(2026, 12, 8))["total"] == 0


def test_activity_counts_only_measured_time(client, owner, member, task, monkeypatch):  # noqa: F811
    body = {"client_id": "7c2d1e4f-5a6b-4c7d-8e9f-0a1b2c3d4e51", "task_id": task,
            "started_at": "2026-12-08T09:00:00Z", "stopped_at": "2026-12-08T09:20:00Z",
            "activity": [{"block_start": "2026-12-08T09:00:00Z", "active_seconds": 300}]}
    assert client.post("/api/time-entries", json=body, headers=member).status_code == 201
    uploaded(client, member, task, client_id="7c2d1e4f-5a6b-4c7d-8e9f-0a1b2c3d4e50",
             started_at="2026-12-08T10:00:00Z", stopped_at="2026-12-08T11:00:00Z")
    as_member(client)

    assert hours_on(client, monkeypatch, date(2026, 12, 8))["activity"] == 25


# Someone else's profile (Q198)


def person_id(client, headers):
    return client.get("/api/auth/me", headers=headers).json()["id"]


def test_the_owner_sees_a_members_hours_but_not_their_logins(client, owner, member, task):  # noqa: F811
    uploaded(client, member, task, started_at="2026-12-08T09:00:00Z", stopped_at="2026-12-08T10:00:00Z")
    signed_in(client)

    page = profile(client, person=person_id(client, member))

    assert page["me"]["email"] == OWNER["email"]
    assert (page["person"]["email"], page["person"]["role"]) == (MEMBER["email"], "member")
    assert page["hours"]["total"] == 3600
    assert page["logins"] is None


def test_my_own_profile_names_me_as_the_person(client, owner):  # noqa: F811
    signed_in(client)

    page = profile(client, person=person_id(client, owner))

    assert page["person"] == page["me"]
    assert len(page["logins"]) == 2


def test_a_member_opens_only_their_own_profile(client, owner, member):  # noqa: F811
    as_member(client)

    assert client.get(PROFILE, params={"person": person_id(client, owner)}).status_code == 403
    assert client.get(PROFILE, params={"person": 999}).status_code == 403
    assert profile(client, person=person_id(client, member))["person"]["email"] == MEMBER["email"]


def test_the_owner_opens_nobody_outside_the_organization(client, owner, member, engine):  # noqa: F811
    with Session(engine) as session:
        outsider = auth.register(session, "eve@example.com", "correct horse", "Other").id
    signed_in(client)
    removed = person_id(client, member)
    client.delete(f"/api/members/{removed}", headers=owner)

    for person in (outsider, removed, 999):
        assert client.get(PROFILE, params={"person": person}).status_code == 404
