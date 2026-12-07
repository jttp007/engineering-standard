"""Views that apply the Django guide's rules.

Every query is scoped to the signed-in user, lists are bounded and load
related rows up front, forms take an explicit field allowlist, side effects
run only after the transaction commits, and the async view uses only the
ORM's async API.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AbstractBaseUser, AnonymousUser, User
from django.core.exceptions import PermissionDenied
from django.db import models, transaction
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from django_app.forms import NoteForm
from django_app.models import Note

DEFAULT_PAGE_SIZE = 20
NOTIFICATIONS: list[str] = []  # stands in for an outbox or task queue


def _signed_in(user: AbstractBaseUser | AnonymousUser) -> User:
    if not isinstance(user, User) or not user.is_authenticated:
        raise PermissionDenied
    return user


def _page_size(raw: str | None) -> int:
    if raw is None:
        return DEFAULT_PAGE_SIZE
    if not raw.isascii() or not raw.isdigit():
        raise PermissionDenied  # answered as 403; a stricter API would return 400
    return max(1, min(int(raw), settings.NOTES_PAGE_SIZE_MAX))


@login_required
@require_GET
def note_list(request: HttpRequest) -> JsonResponse:
    user = _signed_in(request.user)
    notes = (
        Note.objects.filter(owner=user)
        .select_related("owner")
        .fetch_mode(models.FETCH_RAISE)  # any lazy load in the loop below raises
        .order_by("-id")[: _page_size(request.GET.get("limit"))]
    )
    data = [{"id": n.pk, "title": n.title, "owner": n.owner.get_username()} for n in notes]
    return JsonResponse({"notes": data})


@login_required
@require_GET
def note_detail(request: HttpRequest, pk: int) -> HttpResponse:
    # Scoped lookup: another user's note is a 404, the same as a missing one.
    note = get_object_or_404(Note, pk=pk, owner=_signed_in(request.user))
    return render(request, "notes/detail.html", {"note": note})


@login_required
@require_http_methods(["GET", "POST"])
def note_create(request: HttpRequest) -> HttpResponse:
    user = _signed_in(request.user)
    if request.method == "GET":
        return render(request, "notes/new.html", {"form": NoteForm()})
    form = NoteForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors": list(form.errors)}, status=400)
    with transaction.atomic():
        note = form.save(commit=False)
        note.owner = user  # from the session, never from the request body
        note.save()
        # Runs only if the transaction commits; a rollback sends nothing.
        transaction.on_commit(lambda: NOTIFICATIONS.append(f"note {note.pk} created"))
    return HttpResponseRedirect(reverse("note-detail", args=[note.pk]))


async def note_count(request: HttpRequest) -> JsonResponse:
    user = await request.auser()
    if not user.is_authenticated:
        return JsonResponse({"detail": "Authentication is required."}, status=401)
    # The async ORM API; a synchronous query here raises SynchronousOnlyOperation.
    count = await Note.objects.filter(owner_id=user.pk).acount()
    return JsonResponse({"count": count})
