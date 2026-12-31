"""Tests for running time entries: the app reports them once a minute and the ordinary upload finishes them (Q185, Q186)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session
from test_auth import MEMBER
from test_dashboard import signed_in

# The fixtures are imported so pytest finds them in this module too.
from test_projects import member, owner  # noqa: F401
from test_screenshots import delete_shot, list_shots, screenshot_dir, uploaded_shot  # noqa: F401
from test_time_entries import CLIENT_ID, OTHER_CLIENT_ID, REASON, START, list_entries, task, upload  # noqa: F401

from app.models import TimeEntry
from app.services import dashboard

BLOCK = "2026-12-08T09:00:00Z"


def report(client, headers, task, stopped_at, client_id=CLIENT_ID, started_at=START, active=None):  # noqa: F811
    activity = None if active is None else [{"block_start": BLOCK, "active_seconds": active}]
    body = {
        "client_id": client_id, "task_id": task, "started_at": started_at, "stopped_at": stopped_at, "activity": activity,
    }
    return client.put("/api/time-entries/running", json=body, headers=headers)


def reported(client, headers, task, stopped_at, **fields):  # noqa: F811
    response = report(client, headers, task, stopped_at, **fields)
    assert response.status_code == 200, response.text
    return response.json()


def go_quiet(engine):
    """Make every report look 6 minutes old, as when the laptop went offline.

    Args:
        engine: The test database.
    """
    with Session(engine) as session:
        session.execute(update(TimeEntry).values(running_at=datetime.now(UTC) - timedelta(minutes=6)))
        session.commit()


def test_a_report_shows_the_entry_up_to_that_moment(client, member, task):  # noqa: F811
    entry = reported(client, member, task, "2026-12-08T09:00:01Z")

    assert entry["running"] is True
    assert list_entries(client, member) == [entry]


def test_the_next_report_moves_the_stop_and_the_activity(client, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:01:00Z", active=30)

    reported(client, member, task, "2026-12-08T09:02:00Z", active=90)

    [entry] = list_entries(client, member)
    assert entry["stopped_at"] == "2026-12-08T09:02:00Z"
    assert entry["activity_percent"] == 75


def test_the_upload_after_stop_finishes_the_entry(client, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:05:00Z")

    # Earlier than the last report: the idle question dropped the last minutes.
    response = upload(client, member, task, stopped_at="2026-12-08T09:03:00Z")

    assert response.status_code == 200
    [entry] = list_entries(client, member)
    assert entry["stopped_at"] == "2026-12-08T09:03:00Z"
    assert entry["running"] is False


def test_a_finished_entry_no_longer_moves(client, member, task):  # noqa: F811
    upload(client, member, task, stopped_at="2026-12-08T09:03:00Z")

    entry = reported(client, member, task, "2026-12-08T09:30:00Z")

    assert entry["running"] is False
    assert entry["stopped_at"] == "2026-12-08T09:03:00Z"


def test_a_later_start_ends_the_earlier_entry_where_it_begins(client, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T10:00:10Z")

    second = reported(
        client, member, task, "2026-12-08T10:00:20Z", client_id=OTHER_CLIENT_ID, started_at="2026-12-08T10:00:00Z"
    )

    assert second["running"] is True
    first = reported(client, member, task, "2026-12-08T10:01:00Z")
    assert first["running"] is False
    assert first["stopped_at"] == "2026-12-08T10:00:00Z"


def test_an_earlier_start_reported_late_does_not_end_the_later_one(client, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T10:05:00Z", started_at="2026-12-08T10:00:00Z")

    first = reported(client, member, task, "2026-12-08T10:06:00Z", client_id=OTHER_CLIENT_ID)

    assert first["running"] is False
    assert first["stopped_at"] == "2026-12-08T10:00:00Z"
    assert reported(client, member, task, "2026-12-08T10:07:00Z", started_at="2026-12-08T10:00:00Z")["running"] is True


def test_another_persons_timer_goes_on(client, owner, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:01:00Z")
    reported(client, owner, task, "2026-12-08T09:01:00Z", started_at="2026-12-08T09:00:30Z")

    assert reported(client, member, task, "2026-12-08T09:02:00Z")["running"] is True


@pytest.mark.parametrize("path", ["/api/time-entries", "/dashboard/data/time"])
def test_a_running_entry_can_not_be_changed(client, owner, task, path):  # noqa: F811
    entry = reported(client, owner, task, "2026-12-08T09:30:00Z")
    signed_in(client)
    if path.startswith("/api"):
        edit = client.patch(f"{path}/{entry['id']}", json={"stopped_at": BLOCK, "reason": REASON}, headers=owner)
        removal = client.delete(f"{path}/{entry['id']}", params={"reason": REASON}, headers=owner)
    else:
        edit = client.patch(f"{path}/{entry['id']}", json={"stop": "2026-12-08T14:10", "reason": REASON})
        removal = client.request("DELETE", f"{path}/{entry['id']}", json={"reason": REASON})

    assert (edit.status_code, removal.status_code) == (409, 409)
    assert "still running" in edit.json()["detail"]
    assert list_entries(client, owner) == [entry]


def test_an_edit_after_the_app_went_quiet_is_kept(client, owner, task, engine):  # noqa: F811
    entry = reported(client, owner, task, "2026-12-08T09:30:00Z")
    go_quiet(engine)

    edit = {"stopped_at": "2026-12-08T09:20:00Z", "reason": REASON}
    assert client.patch(f"/api/time-entries/{entry['id']}", json=edit, headers=owner).status_code == 200

    assert reported(client, owner, task, "2026-12-08T09:40:00Z")["running"] is False
    upload(client, owner, task, stopped_at="2026-12-08T09:50:00Z")
    assert list_entries(client, owner)[0]["stopped_at"] == "2026-12-08T09:20:00Z"


def test_a_deleted_entry_does_not_come_back(client, owner, task, engine):  # noqa: F811
    entry = reported(client, owner, task, "2026-12-08T09:30:00Z")
    go_quiet(engine)
    assert client.delete(f"/api/time-entries/{entry['id']}", params={"reason": REASON}, headers=owner).status_code == 204

    assert reported(client, owner, task, "2026-12-08T09:40:00Z")["running"] is False
    assert list_entries(client, owner) == []


def test_a_quiet_app_goes_on_where_it_left(client, member, task, engine):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:30:00Z")
    go_quiet(engine)

    entry = reported(client, member, task, "2026-12-08T11:00:00Z")

    assert entry["running"] is True
    assert entry["stopped_at"] == "2026-12-08T11:00:00Z"


def test_a_report_follows_the_rules_of_an_upload(client, member, task):  # noqa: F811
    assert report(client, member, task + 99, "2026-12-08T09:01:00Z").status_code == 404
    assert report(client, member, task, START).status_code == 422
    assert report(client, {}, task, "2026-12-08T09:01:00Z").status_code == 401
    reported(client, member, task, "2026-12-08T09:01:00Z")
    assert report(client, member, task, START).status_code == 422


# Screenshots


def test_a_running_entry_takes_screenshots(client, member, task):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:45:00Z")

    shot = uploaded_shot(client, member)

    reported(client, member, task, "2026-12-08T09:46:00Z")
    assert list_shots(client, member) == [shot]


def test_dropped_minutes_take_their_screenshots_along(client, member, task, screenshot_dir):  # noqa: F811
    reported(client, member, task, "2026-12-08T09:50:00Z")
    kept = uploaded_shot(client, member, client_id=OTHER_CLIENT_ID, taken_at="2026-12-08T09:20:00Z")
    uploaded_shot(client, member)

    # The idle question dropped everything after 09:30.
    upload(client, member, task, stopped_at="2026-12-08T09:30:00Z")

    assert list_shots(client, member) == [kept]
    assert len(list(screenshot_dir.iterdir())) == 1


def test_a_screenshot_of_a_running_entry_can_not_be_deleted_yet(client, owner, task):  # noqa: F811
    entry = reported(client, owner, task, "2026-12-08T09:50:00Z")
    shot = uploaded_shot(client, owner)

    assert delete_shot(client, owner, shot).status_code == 409
    assert list_shots(client, owner) == [shot]
    assert list_entries(client, owner) == [entry]


# The web pages


def now_reporting(client, headers, task):  # noqa: F811
    """Report an entry that started two minutes ago.

    Args:
        client: The test client.
        headers: Who tracks.
        task: Id of the task.

    Returns:
        The local start, as the Dashboard writes it.
    """
    now = datetime.now(UTC).replace(microsecond=0)
    start = now - timedelta(minutes=2)
    reported(client, headers, task, now.isoformat(), started_at=start.isoformat())
    return start.astimezone(dashboard.ENTRY_ZONE).strftime("%H:%M")


def test_team_now_shows_who_is_tracking(client, owner, member, task):  # noqa: F811
    since = now_reporting(client, member, task)
    signed_in(client)

    [row] = client.get("/dashboard/data").json()["team"]

    assert (row["person"], row["since"], row["seconds"]) == (MEMBER["email"], since, 120)
    assert row["task"] and row["project"]


def test_team_now_leaves_out_an_app_that_went_quiet(client, owner, member, task, engine):  # noqa: F811
    now_reporting(client, member, task)
    go_quiet(engine)
    signed_in(client)

    assert client.get("/dashboard/data").json()["team"] == []


def test_team_now_of_a_member_never_shows_others(client, owner, member, task):  # noqa: F811
    now_reporting(client, owner, task)
    signed_in(client, MEMBER["email"], MEMBER["password"])

    assert client.get("/dashboard/data").json()["team"] == []


def test_the_timesheet_and_the_time_page_mark_a_running_entry(client, owner, task):  # noqa: F811
    reported(client, owner, task, "2026-12-08T09:30:00Z")
    signed_in(client)

    [row] = client.get("/dashboard/data", params={"today": "2026-12-08"}).json()["timesheet"]
    [entry] = client.get("/dashboard/data/time", params={"week": "2026-12-08"}).json()["entries"]
    assert (row["running"], entry["running"]) == (True, True)

    upload(client, owner, task)
    [row] = client.get("/dashboard/data", params={"today": "2026-12-08"}).json()["timesheet"]
    [entry] = client.get("/dashboard/data/time", params={"week": "2026-12-08"}).json()["entries"]
    assert (row["running"], entry["running"]) == (False, False)
