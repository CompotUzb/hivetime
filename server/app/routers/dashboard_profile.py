"""Profile page data and writes for the web app, behind the login cookie (Q191 to Q198)."""

from datetime import UTC
from typing import Annotated, Any

from fastapi import APIRouter, Cookie, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies import dashboard_user
from app.models import User
from app.services import auth, dashboard

# Under /dashboard/data like the Dashboard's own route (Q147), and out of the contract with the desktop app.
router = APIRouter(prefix="/dashboard/data/profile", include_in_schema=False)


class NameEdit(BaseModel):
    """A person's new name; empty to go back to the email."""

    # No line breaks or other control characters: the name sits in one line everywhere.
    name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[^\x00-\x1f\x7f]*$")]


class PasswordChange(BaseModel):
    """The password a person has and the one they want."""

    current: str = Field(max_length=128)
    new: str = Field(min_length=8, max_length=128)


@router.get("")
def profile_page(
    person: int | None = None,
    token: Annotated[str, Cookie()] = "",
    user: User = Depends(dashboard_user),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    """Give the Profile page a person and their hours, and the viewer's own logins.

    Args:
        person: Id of another person, for the Owner; the viewer without one (Q198).
        token: Login token of this browser.
        user: The logged-in user, from the cookie.
        session: Database session.

    Returns:
        The page's data as JSON; the logins are None on someone else's page.

    Raises:
        HTTPException: 403 if a Member opens someone else, 404 if there is no such person.
    """
    try:
        shown = auth.get_profile(session, user, person)
    except auth.NotYourProfile:
        raise HTTPException(403, "Only the Owner opens other profiles.") from None
    except auth.UserNotFound:
        raise HTTPException(404, "This person is not in your organization.") from None
    return {
        "me": dashboard.viewer(user),
        "person": dashboard.viewer(shown),
        "hours": dashboard.person_hours(session, user, shown),
        "logins": None if shown is not user else [
            # The hash can not log in, so it is safe as an id. created_at is in UTC.
            {"id": x.token_hash, "device": x.device, "current": current,
             "since": x.created_at.replace(tzinfo=UTC).astimezone(dashboard.ENTRY_ZONE).date().isoformat()}
            for x, current in auth.list_logins(session, user, token)
        ],
    }


@router.patch("")
def rename(
    body: NameEdit, user: User = Depends(dashboard_user), session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Change the viewer's own name (Q192).

    Args:
        body: The new name.
        user: The logged-in user, from the cookie.
        session: Database session.

    Returns:
        The viewer with the new name.
    """
    auth.rename(session, user, body.name)
    return dashboard.viewer(user)


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChange,
    token: Annotated[str, Cookie()] = "",
    user: User = Depends(dashboard_user),
    session: Session = Depends(get_session),
) -> None:
    """Change the viewer's own password; their other logins end (Q195).

    Args:
        body: The current and the new password.
        token: Login token of this browser, which stays.
        user: The logged-in user, from the cookie.
        session: Database session.

    Raises:
        HTTPException: 400 if the current password is wrong.
    """
    try:
        auth.change_password(session, user, token, body.current, body.new)
    except auth.InvalidCredentials:
        raise HTTPException(400, "The current password is wrong.") from None


@router.delete("/logins", status_code=204)
def end_other_logins(
    token: Annotated[str, Cookie()] = "",
    user: User = Depends(dashboard_user),
    session: Session = Depends(get_session),
) -> None:
    """Log the viewer out everywhere but in this browser (Q196).

    Args:
        token: Login token of this browser, which stays.
        user: The logged-in user, from the cookie.
        session: Database session.
    """
    auth.end_other_logins(session, user, token)


@router.delete("/logins/{login_id}", status_code=204)
def end_login(login_id: str, user: User = Depends(dashboard_user), session: Session = Depends(get_session)) -> None:
    """Log the viewer out on one device (Q196).

    Args:
        login_id: Id from the list of logins.
        user: The logged-in user, from the cookie.
        session: Database session.

    Raises:
        HTTPException: 404 if the viewer has no such login.
    """
    try:
        auth.end_login(session, user, login_id)
    except auth.LoginNotFound:
        raise HTTPException(404, "This login has already ended.") from None
