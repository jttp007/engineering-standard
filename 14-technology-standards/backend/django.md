---
id: technology.backend.django
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Django

## Version context

Checked 2026-12-07:

- **Django 6.1.4** is the latest release. Django 6.1 came out on 5 August 2026 and has mainstream support until April 2027 and security fixes until December 2027. Django 6.0 (latest 6.0.11) gets security fixes until April 2027, and **5.2 LTS** (latest 5.2.20) until April 2028. The next LTS, Django 6.2, is due in April 2027.
- **Python:** Django 6.0 supports 3.12 to 3.14; 6.1 supports 3.12 to 3.15 (3.15 from 6.1.3); 5.2 supports 3.10 to 3.14. Only the latest micro release of each Python version is supported.
- **Django 6.0** (3 December 2025) added built-in Content Security Policy support (`ContentSecurityPolicyMiddleware`, `SECURE_CSP`, and nonces through the `csp()` context processor), template partials, a background tasks framework (`django.tasks`, whose workers you run yourself), and a modern e-mail API.
- **Django 6.1** added fetch modes (`QuerySet.fetch_mode(FETCH_PEERS)` to load a missing field for a whole result set, `FETCH_RAISE` to raise `FieldFetchBlocked` on any lazy load), database-level `on_delete` options, named mailers (`MAILERS`), and a move to calendar versioning (the next major after 6.2 is "Django 2028"). Security-relevant changes: signed cookies use a new salt derivation and reject legacy cookies unless `SIGNED_COOKIE_LEGACY_SALT_FALLBACK = True`; PBKDF2 iterations rose to 1,500,000; strict Base64 validation in the multipart parser; new deployment checks `security.W027` (CSP nonce without the context processor) and `mail.E001` (a non-production e-mail backend). Minimum database versions rose to PostgreSQL 15, MySQL 8.4, MariaDB 10.11, and SQLite 3.37.
- The tested example is [`examples/python-web`](../../examples/python-web/README.md) (Django 6.1.4, Python 3.12 and 3.14).

## Recommended architecture and structure

- Use Django apps for cohesive domain capabilities. Keep views thin; put invariants in model methods or service functions that views, admin actions, management commands, and tasks all call.
- Split settings into a base module and environment modules (for example `settings.py` and `settings_production.py`); production settings read secrets from the environment and refuse to load without them.
- Treat the admin site, management commands, and task workers as privileged entry points with their own authorization and audit needs.
- Use `transaction.atomic()` around one business change and `transaction.on_commit()` for side effects (e-mail, events, task enqueueing) that must not happen if the change rolls back.

## Conventions and dependencies

- Use migrations for every schema change, named URL routes, and `ModelForm`s or serializers with explicit `fields` allowlists, never `fields = "__all__"` or `exclude` for user-facing input.
- Avoid database or network work at import time (in settings, `apps.py`, or module level).
- Pin Django and every dependency in a lock file. Stay on a supported series; plan the move to 6.2 LTS before 6.1's security support ends in December 2027.
- For static type checking use django-stubs with its mypy plugin; `ModelForm[Model]` is generic only in the stubs, so import it as a generic under `TYPE_CHECKING` or call `django_stubs_ext.monkeypatch()`.

## Security requirements

- **Deployment checks.** `python manage.py check --deploy --settings=<production settings> --fail-level WARNING` must pass in CI. Silence a check only by ID in `SILENCED_SYSTEM_CHECKS`, with the reason next to it (for example `security.W021` when HSTS preloading has not been decided).
- **Production settings.** `DEBUG = False`; a long random `SECRET_KEY` from the environment; an explicit `ALLOWED_HOSTS`; `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SESSION_COOKIE_SECURE`, and `CSRF_COOKIE_SECURE` on; `SECURE_PROXY_SSL_HEADER` only behind a proxy that always sets the header.
- **CSRF.** Keep `CsrfViewMiddleware` on. Do not use `csrf_exempt` to fix integration errors; for APIs with token authentication, document why CSRF does not apply.
- **Content Security Policy.** Use the built-in middleware with `SECURE_CSP` (`default-src 'self'`, scripts by nonce, `object-src 'none'`, `base-uri 'none'`, `frame-ancestors 'none'`), add the `csp` context processor, and put `nonce="{{ csp_nonce }}"` on inline scripts. Also set `X_FRAME_OPTIONS = "DENY"`, `SECURE_CONTENT_TYPE_NOSNIFF`, and a referrer policy.
- **Object-level access.** Scope every query to the user or tenant (`get_object_or_404(Note, pk=pk, owner=request.user)`, `Note.objects.filter(owner=...)`), so another user's object is a 404. `login_required` and model permissions do not check ownership.
- **Mass assignment.** Set owners, tenants, and privileged flags from the request's identity in the view, never from form data.
- **Templates.** Rely on auto-escaping; never apply `|safe` or `mark_safe` to user content.
- **Request limits.** Set `DATA_UPLOAD_MAX_MEMORY_SIZE` (default 2.5 MB), `DATA_UPLOAD_MAX_NUMBER_FIELDS` (default 1,000), and `DATA_UPLOAD_MAX_NUMBER_FILES` (default 100) to what each deployment needs, and limit bodies at the proxy as well.
- **Raw SQL.** Use the ORM or parameterized `raw()`/`cursor.execute()` with parameters; never format values into SQL. Django 6.1 quotes SQL aliases, so review raw SQL that refers to them during upgrades.
- **Upgrades.** Plan for Django 6.1's signed-cookie change: existing signed cookies are rejected unless the legacy fallback is enabled for a transition period.

## Testing strategy

- Use `pytest-django` or Django's test runner with a test database; enforce CSRF in tests (`Client(enforce_csrf_checks=True)`) for views that accept forms.
- Test object-level access for every view with another user's object, anonymous access, CSRF rejection, ignored extra form fields, and template escaping.
- Assert query counts for list views with `django_assert_num_queries` (or `assertNumQueries`) at two sizes, so N+1 queries are caught; use `fetch_mode(FETCH_RAISE)` in tests or code paths where any lazy load is a bug.
- Test `on_commit` side effects with `django_capture_on_commit_callbacks` (or `captureOnCommitCallbacks`), including the rollback case.
- Run the deployment checks against production settings in a test or CI step.

## Performance considerations

- Load related rows with `select_related` and `prefetch_related` on list paths, and bound every list with a maximum page size. Django 6.1's `FETCH_PEERS` reduces accidental N+1 queries to two; `FETCH_RAISE` turns them into errors.
- Configure persistent connections (`CONN_MAX_AGE`) or a pooler deliberately, and size it with worker counts.
- Async views do not make synchronous ORM calls non-blocking: use the async ORM methods (`aget`, `acount`, async iteration) and `request.auser()`, or keep the view synchronous. Calling the synchronous ORM inside async code raises `SynchronousOnlyOperation`.

## Deployment standards

- Run under a supported WSGI server (Gunicorn, uWSGI) or ASGI server (Uvicorn, Daphne, Granian) with bounded workers, timeouts, graceful shutdown, and a non-root user.
- Run `collectstatic` at build time and serve static files from a CDN or the proxy.
- Apply migrations as a separate, reviewed step, using expand-and-contract changes that work with both old and new code during a rolling release ([migrations](../../05-databases/migrations-and-schema-evolution.md)).
- Run `check --deploy` in the release pipeline against the production settings module.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use `transaction.atomic()` around one invariant and `on_commit` for its side effects; the built-in `django.tasks` framework defines tasks and enqueueing but needs a separately run worker and a durable backend before it meets the background processing standard.

## Common anti-patterns

- `DEBUG = True`, a committed `SECRET_KEY`, or `ALLOWED_HOSTS = ["*"]` in production.
- `csrf_exempt` to make a form or integration work.
- `Note.objects.get(pk=pk)` without an owner or tenant filter.
- `ModelForm` with `fields = "__all__"`, or setting the owner from posted data.
- `|safe` on user content; inline scripts without a CSP nonce.
- Lazy loading in loops over lists; unbounded lists.
- Synchronous ORM calls inside async views.
- Sending e-mail or enqueueing work inside a transaction without `on_commit`.
- Schema changes that break the running version during a rolling release.

## Production readiness checklist

- [ ] A supported Django series pinned with a supported Python; upgrade plan before security support ends.
- [ ] `check --deploy` passes against production settings; any silenced check is listed by ID with a reason.
- [ ] Secrets from the environment; hosts explicit; HTTPS, HSTS, and secure cookies on.
- [ ] CSRF middleware on; CSP with nonces; framing, `nosniff`, and referrer policy set.
- [ ] Every object query scoped to the user or tenant; forms with explicit field allowlists.
- [ ] Request size and field limits set; lists bounded; query counts tested.
- [ ] Side effects through `on_commit`; async views use only async-safe APIs.
- [ ] Migrations reviewed and compatible with rolling releases; static files collected at build time.

## Implementation examples

The tested [Python web example](../../examples/python-web/README.md) shows each rule. A scoped, bounded list whose related rows are loaded up front, and where any accidental lazy load raises:

```python
notes = (
    Note.objects.filter(owner=user)
    .select_related("owner")
    .fetch_mode(models.FETCH_RAISE)  # any lazy load in the loop below raises
    .order_by("-id")[: _page_size(request.GET.get("limit"))]
)
```

The test asserts three queries (session, user, notes) for both 3 and 30 notes, and shows that the same loop without `select_related` runs one query per note, which `FETCH_RAISE` turns into `FieldFetchBlocked`. Creating a note sets the owner from the session and sends its notification only after commit:

```python
with transaction.atomic():
    note = form.save(commit=False)
    note.owner = user  # from the session, never from the request body
    note.save()
    transaction.on_commit(lambda: NOTIFICATIONS.append(f"note {note.pk} created"))
```

Production settings read the secret from the environment and refuse to load without one; `check --deploy` against them reports "no issues (1 silenced)", the silenced one being `security.W021` (HSTS preloading). The tests also show that the test settings fail the same checks, that a POST without a CSRF token is rejected, that posted `owner` and `featured` fields are ignored, that a synchronous query inside async code raises `SynchronousOnlyOperation`, and that each response carries a CSP with a fresh nonce matching the page's script.

## References

- [Django download and supported versions](https://www.djangoproject.com/download/) (checked 2026-12-07)
- [Django 6.1 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/) and [Django 6.0 release notes](https://docs.djangoproject.com/en/6.1/releases/6.0/) (checked 2026-12-07)
- [Django FAQ: Python versions](https://docs.djangoproject.com/en/dev/faq/install/) (checked 2026-12-07)
- [Django security overview](https://docs.djangoproject.com/en/stable/topics/security/) and [deployment checklist](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/)
- [Django asynchronous support](https://docs.djangoproject.com/en/stable/topics/async/)
- [Python web examples](../../examples/python-web/README.md)

## Last reviewed

2026-12-07. Versions and release notes checked on that date; the example ran on Python 3.14.6 and 3.12.3 with Django 6.1.4. Review again at each Django feature release and before 6.1's security support ends in December 2027.
