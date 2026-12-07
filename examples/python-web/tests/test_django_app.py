from __future__ import annotations

import asyncio
import importlib
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager

import pytest
from django.conf import settings as django_settings
from django.contrib.auth.models import User
from django.core.checks import run_checks
from django.core.exceptions import FieldFetchBlocked, SynchronousOnlyOperation
from django.db import models, transaction
from django.test import Client
from django.test.utils import override_settings

from django_app import views
from django_app.models import Note

pytestmark = pytest.mark.django_db

CaptureCallbacks = Callable[..., AbstractContextManager[list[Callable[[], object]]]]


def make_user(name: str) -> User:
    user = User.objects.create(username=name)
    user.set_unusable_password()  # no slow password hashing in tests
    user.save()
    return user


@pytest.fixture
def alice() -> User:
    return make_user("alice")


@pytest.fixture
def bob() -> User:
    return make_user("bob")


@pytest.fixture
def as_alice(alice: User) -> Client:
    client = Client(enforce_csrf_checks=True)
    client.force_login(alice)
    return client


@pytest.fixture(autouse=True)
def clear_notifications() -> Iterator[None]:
    views.NOTIFICATIONS.clear()
    yield
    views.NOTIFICATIONS.clear()


def csrf_token(client: Client) -> str:
    response = client.get("/notes/new/")  # the form page sets the CSRF cookie
    assert b"csrfmiddlewaretoken" in response.content
    return str(client.cookies["csrftoken"].value)


# --- Object-level access -------------------------------------------------------------


def test_owner_sees_the_note_and_others_get_404(as_alice: Client, alice: User, bob: User) -> None:
    mine = Note.objects.create(owner=alice, title="Mine", body="x")
    theirs = Note.objects.create(owner=bob, title="Theirs", body="y")
    assert as_alice.get(f"/notes/{mine.pk}/").status_code == 200
    other = as_alice.get(f"/notes/{theirs.pk}/")
    missing = as_alice.get("/notes/999999/")
    assert other.status_code == missing.status_code == 404


def test_anonymous_users_are_redirected_to_log_in(alice: User) -> None:
    note = Note.objects.create(owner=alice, title="Mine", body="x")
    response = Client().get(f"/notes/{note.pk}/")
    assert response.status_code == 302
    assert "/accounts/login/" in response["Location"]


def test_list_shows_only_the_callers_notes(as_alice: Client, alice: User, bob: User) -> None:
    Note.objects.create(owner=alice, title="A1", body="x")
    Note.objects.create(owner=bob, title="B1", body="y")
    assert [n["title"] for n in as_alice.get("/notes/").json()["notes"]] == ["A1"]


# --- CSRF and mass assignment ----------------------------------------------------------


def test_post_without_a_csrf_token_is_rejected(as_alice: Client) -> None:
    response = as_alice.post("/notes/new/", {"title": "T", "body": "B"})
    assert response.status_code == 403
    assert Note.objects.count() == 0


def test_form_ignores_fields_outside_its_allowlist(
    as_alice: Client, alice: User, bob: User
) -> None:
    token = csrf_token(as_alice)
    response = as_alice.post(
        "/notes/new/",
        {"title": "T", "body": "B", "owner": bob.pk, "featured": "on"},
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 302
    note = Note.objects.get()
    assert (note.owner_id, note.featured) == (alice.pk, False)


def test_invalid_form_reports_field_names(as_alice: Client) -> None:
    token = csrf_token(as_alice)
    response = as_alice.post("/notes/new/", {"title": "x" * 101}, HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 400
    assert response.json() == {"errors": ["title", "body"]}


# --- Transactions and side effects ------------------------------------------------------


def test_side_effect_runs_after_commit(
    as_alice: Client, django_capture_on_commit_callbacks: CaptureCallbacks
) -> None:
    token = csrf_token(as_alice)
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        as_alice.post("/notes/new/", {"title": "T", "body": "B"}, HTTP_X_CSRFTOKEN=token)
    assert len(callbacks) == 1
    assert [f"note {Note.objects.get().pk} created"] == views.NOTIFICATIONS


def test_rolled_back_work_sends_nothing(
    alice: User, django_capture_on_commit_callbacks: CaptureCallbacks
) -> None:
    def create_then_fail() -> None:
        with transaction.atomic():
            Note.objects.create(owner=alice, title="T", body="B")
            transaction.on_commit(lambda: views.NOTIFICATIONS.append("sent"))
            raise RuntimeError("payment failed")

    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(RuntimeError),
    ):
        create_then_fail()
    assert callbacks == []
    assert views.NOTIFICATIONS == []
    assert Note.objects.count() == 0


# --- Query bounds ----------------------------------------------------------------------


@pytest.mark.parametrize("count", [3, 30])
def test_list_query_count_does_not_grow_with_rows(
    as_alice: Client,
    alice: User,
    count: int,
    django_assert_num_queries: Callable[[int], AbstractContextManager[object]],
) -> None:
    Note.objects.bulk_create(Note(owner=alice, title=f"N{i}", body="x") for i in range(count))
    with django_assert_num_queries(3):  # session, user, notes with their owners
        response = as_alice.get("/notes/")
    assert len(response.json()["notes"]) == min(count, views.DEFAULT_PAGE_SIZE)


@pytest.mark.parametrize(("limit", "expected"), [("1", 1), ("50", 50), ("500", 50), ("0", 1)])
def test_page_size_is_bounded(as_alice: Client, alice: User, limit: str, expected: int) -> None:
    Note.objects.bulk_create(Note(owner=alice, title=f"N{i}", body="x") for i in range(60))
    assert len(as_alice.get(f"/notes/?limit={limit}").json()["notes"]) == expected


@pytest.mark.parametrize("limit", ["-1", "abc", "\u0665"])  # Arabic-Indic digit five
def test_page_size_must_be_ascii_digits(as_alice: Client, limit: str) -> None:
    assert as_alice.get(f"/notes/?limit={limit}").status_code == 403


def test_lazy_loading_in_a_loop_is_n_plus_one_and_fetch_raise_stops_it(
    alice: User, django_assert_num_queries: Callable[[int], AbstractContextManager[object]]
) -> None:
    Note.objects.bulk_create(Note(owner=alice, title=f"N{i}", body="x") for i in range(5))
    with django_assert_num_queries(6):  # 1 for the notes + 1 per owner
        owners = [n.owner.username for n in Note.objects.all()]
    assert owners == ["alice"] * 5
    with pytest.raises(FieldFetchBlocked):
        [n.owner.username for n in Note.objects.all().fetch_mode(models.FETCH_RAISE)]


# --- Templates and headers ---------------------------------------------------------------


def test_templates_escape_user_content(as_alice: Client, alice: User) -> None:
    note = Note.objects.create(owner=alice, title="<b>T</b>", body="<script>alert(1)</script>")
    html = as_alice.get(f"/notes/{note.pk}/").content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_security_headers_and_csp_nonce(as_alice: Client, alice: User) -> None:
    note = Note.objects.create(owner=alice, title="T", body="B")
    response = as_alice.get(f"/notes/{note.pk}/")
    csp = response["Content-Security-Policy"]
    nonce = csp.split("'nonce-")[1].split("'")[0]
    assert f'<script nonce="{nonce}">' in response.content.decode()
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["X-Frame-Options"] == "DENY"
    assert response["Referrer-Policy"] == "same-origin"


def test_csp_nonce_changes_per_response(as_alice: Client, alice: User) -> None:
    note = Note.objects.create(owner=alice, title="T", body="B")
    first = as_alice.get(f"/notes/{note.pk}/")["Content-Security-Policy"]
    second = as_alice.get(f"/notes/{note.pk}/")["Content-Security-Policy"]
    assert first != second


# --- Request limits and hosts -------------------------------------------------------------


def test_unknown_host_gets_400(alice: User) -> None:
    assert Client(HTTP_HOST="evil.example").get("/notes/").status_code == 400


def test_oversized_form_body_gets_400(as_alice: Client) -> None:
    token = csrf_token(as_alice)
    # The form ignores the extra field, so only the request size limit can reject this.
    response = as_alice.post(
        "/notes/new/", {"title": "T", "body": "B", "padding": "x" * 70_000}, HTTP_X_CSRFTOKEN=token
    )
    assert response.status_code == 400
    assert Note.objects.count() == 0


def test_too_many_fields_gets_400(as_alice: Client) -> None:
    token = csrf_token(as_alice)
    fields = {f"f{i}": "x" for i in range(150)}
    response = as_alice.post(
        "/notes/new/", {"title": "T", "body": "B", **fields}, HTTP_X_CSRFTOKEN=token
    )
    assert response.status_code == 400


# --- Async ----------------------------------------------------------------------------------


def test_async_view_uses_the_async_orm(as_alice: Client, alice: User) -> None:
    Note.objects.create(owner=alice, title="T", body="B")
    assert as_alice.get("/notes/count/").json() == {"count": 1}
    assert Client().get("/notes/count/").status_code == 401


def test_sync_orm_call_inside_async_code_is_refused() -> None:
    async def wrong() -> int:
        return Note.objects.count()  # blocks the event loop, so Django refuses it

    with pytest.raises(SynchronousOnlyOperation):
        asyncio.run(wrong())


# --- Deployment checks ------------------------------------------------------------------------


def deploy_warnings(**overrides: object) -> set[str]:
    with override_settings(**overrides):
        messages = run_checks(include_deployment_checks=True)
        return {m.id for m in messages if m.id and not m.is_silenced()}  # as `check` reports


def test_test_settings_fail_the_deployment_checks() -> None:
    ids = deploy_warnings()
    assert {"security.W004", "security.W008", "security.W012", "security.W016"} <= ids
    assert "security.W009" in ids  # a short, predictable SECRET_KEY


def test_debug_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    assert "security.W018" in deploy_warnings(DEBUG=True)


def production_settings(monkeypatch: pytest.MonkeyPatch, secret: str) -> dict[str, object]:
    monkeypatch.setenv("DJANGO_SECRET_KEY", secret)
    sys.modules.pop("django_app.settings_production", None)
    module = importlib.import_module("django_app.settings_production")
    return {
        name: getattr(module, name)
        for name in dir(module)
        if name.isupper() and getattr(module, name) != getattr(django_settings, name, None)
    }


def test_production_settings_pass_the_deployment_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "k" * 10 + "Zx9!q@w#E$r%T^y&U*i(O)p_A+s-D=f[G]h{J}l;K:L,z.X/c?V"
    settings = production_settings(monkeypatch, secret)
    assert settings["SILENCED_SYSTEM_CHECKS"] == ["security.W021"]  # silenced by ID, with a reason
    assert deploy_warnings(**settings) == set()
    unsilenced = {**settings, "SILENCED_SYSTEM_CHECKS": []}
    assert deploy_warnings(**unsilenced) == {"security.W021"}


def test_production_settings_refuse_a_missing_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    from django.core.exceptions import ImproperlyConfigured

    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECRET_KEY"):
        production_settings(monkeypatch, "")
