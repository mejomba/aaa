# aaa — Django REST Framework Authentication System

`aaa` is a drop-in, reusable Django app that gives any project a complete,
production-shaped authentication API built on **Django REST Framework** and
**JWT**. It ships with:

- 🔑 A **custom `User` model** keyed on **email _or_ phone number** (no
  `username`), plus a custom manager.
- 🧾 **Register / Login / Logout** endpoints returning JWT access & refresh
  tokens.
- 📱 **Passwordless OTP** login & verification for email and phone.
- 🔁 **Password change** (authenticated) and **password reset** (via OTP).
- 🌐 **Social login** for **Google** and **GitHub**, with an extensible base
  class for adding more providers.
- ⚙️ Fully configurable through a single `AAA` settings dict.
- 📚 Docstrings and comments on everything.

---

## Table of contents

1. [Installation](#installation)
2. [Quick start](#quick-start)
3. [Configuration reference](#configuration-reference)
4. [API endpoints](#api-endpoints)
5. [The User model](#the-user-model)
6. [OTP delivery (SMS / email)](#otp-delivery-sms--email)
7. [Social login (Google & GitHub)](#social-login-google--github)
8. [Adding a custom OAuth provider](#adding-a-custom-oauth-provider)
9. [Development & tests](#development--tests)

---

## Installation

```bash
pip install aaa
```

> Dependencies (`Django`, `djangorestframework`,
> `djangorestframework-simplejwt`, `requests`, `PyJWT`) are installed
> automatically.

---

## Quick start

### 1. Add the apps to `INSTALLED_APPS`

```python
# settings.py
INSTALLED_APPS = [
    # ...
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",  # needed for logout/blacklist
    "aaa",
]
```

### 2. Point Django at the custom user model

> ⚠️ This **must** be set **before your first migration**. Swapping the user
> model on an existing project requires extra work — do it at project start.

```python
# settings.py
AUTH_USER_MODEL = "aaa.User"
```

### 3. Enable the email-or-phone authentication backend

```python
# settings.py
AUTHENTICATION_BACKENDS = [
    "aaa.backends.EmailOrPhoneBackend",          # login by email OR phone
    "django.contrib.auth.backends.ModelBackend", # keep for the admin
]
```

### 4. Configure DRF to authenticate with JWT

```python
# settings.py
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
}
```

### 5. Make sure a cache is configured (used for OTP codes)

```python
# settings.py — LocMem is fine for dev; use Redis/Memcached in production.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}
```

### 6. Include the URLs

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    path("api/auth/", include("aaa.urls")),
]
```

### 7. Migrate

```bash
python manage.py migrate
python manage.py createsuperuser   # prompts for email/phone + password
```

That's it — the full auth API is now live under `/api/auth/`.

---

## Configuration reference

All options live under a single `AAA` dict in your settings. Every key is
optional; defaults are shown below.

```python
# settings.py
AAA = {
    # --- One-Time-Password behaviour ---
    "OTP_LENGTH": 6,                 # digits per code
    "OTP_TTL_SECONDS": 300,          # code lifetime (5 min)
    "OTP_MAX_ATTEMPTS": 5,           # wrong guesses before a code is burned
    "OTP_CACHE_ALIAS": "default",    # which CACHES alias to store codes in
    "OTP_SENDER": "aaa.otp.default_otp_sender",  # dotted path; see below

    # --- Registration / login policy ---
    "REQUIRE_VERIFICATION": False,   # require OTP before an account is active
    "REQUIRE_PASSWORD": True,        # require a password at registration

    # --- Google ---
    "GOOGLE_CLIENT_ID": "",
    "GOOGLE_CLIENT_SECRET": "",
    "GOOGLE_REDIRECT_URI": "",

    # --- GitHub ---
    "GITHUB_CLIENT_ID": "",
    "GITHUB_CLIENT_SECRET": "",
    "GITHUB_REDIRECT_URI": "",

    # --- Provider registry (slug -> dotted path) ---
    "OAUTH_PROVIDERS": {
        "google": "aaa.oauth.google.GoogleOAuthProvider",
        "github": "aaa.oauth.github.GitHubOAuthProvider",
    },
}
```

JWT lifetimes, signing keys, etc. are controlled by
[`djangorestframework-simplejwt`](https://django-rest-framework-simplejwt.readthedocs.io/)
via its own `SIMPLE_JWT` setting.

---

## API endpoints

All paths are relative to where you mounted `aaa.urls` (e.g. `/api/auth/`).

| Method | Path                        | Auth | Description                                          |
| ------ | --------------------------- | ---- | ---------------------------------------------------- |
| POST   | `register/`                 | —    | Create an account (email **or** phone + password).   |
| POST   | `login/`                    | —    | Log in with `identifier` (email/phone) + `password`. |
| POST   | `logout/`                   | ✅   | Blacklist a `refresh` token.                          |
| POST   | `token/refresh/`            | —    | Exchange a refresh token for a new access token.      |
| POST   | `token/verify/`             | —    | Validate a token.                                     |
| POST   | `otp/request/`              | —    | Send an OTP (`destination`, `purpose`).               |
| POST   | `otp/verify/`               | —    | Verify an OTP; passwordless login returns tokens.     |
| POST   | `password/change/`          | ✅   | Change password (`old_password`, `new_password`).     |
| POST   | `password/reset/`           | —    | Request a reset OTP for an email/phone.               |
| POST   | `password/reset/confirm/`   | —    | Set a new password using the reset OTP.               |
| GET/PATCH | `me/`                    | ✅   | Read / update the current user's profile.             |
| GET    | `social/<provider>/url/`    | —    | Get a provider authorization URL + `state`.           |
| POST   | `social/<provider>/`        | —    | Complete social login with `code`; returns tokens.    |

### Example requests

**Register (email):**

```bash
curl -X POST http://localhost:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"email": "jane@example.com", "password": "StrongPass123"}'
```

```jsonc
// 201 Created
{
  "user": { "uid": "…", "email": "jane@example.com", "is_verified": false, … },
  "tokens": { "access": "eyJ…", "refresh": "eyJ…" }
}
```

**Login (phone or email via the same field):**

```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"identifier": "+14155552671", "password": "StrongPass123"}'
```

**Authenticated request:**

```bash
curl http://localhost:8000/api/auth/me/ \
  -H "Authorization: Bearer <access-token>"
```

**Passwordless OTP login:**

```bash
# 1) request a code
curl -X POST .../otp/request/ -d '{"destination": "jane@example.com", "purpose": "login"}'
# 2) verify it -> get tokens (creates the account on first login)
curl -X POST .../otp/verify/  -d '{"destination": "jane@example.com", "code": "123456", "purpose": "login"}'
```

---

## The User model

```python
from django.contrib.auth import get_user_model
User = get_user_model()

# At least one of email / phone_number is required.
User.objects.create_user(email="a@b.com", password="…")
User.objects.create_user(phone_number="+14155552671", password="…")
User.objects.create_superuser(email="admin@b.com", password="…")
```

Key fields: `uid` (public UUID), `email`, `phone_number`, `first_name`,
`last_name`, `is_email_verified`, `is_phone_verified`, `is_verified`,
`is_active`, `is_staff`. See [`aaa/models.py`](aaa/models.py) for the full,
documented definition.

To reference the user in your own models, always use the swappable setting:

```python
from django.conf import settings
from django.db import models

class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
```

---

## OTP delivery (SMS / email)

By default OTP codes are **logged**, not sent — convenient for development but
useless in production. Provide your own sender:

```python
# myproject/notifications.py
def send_otp(destination, code, channel):
    """channel is "email" or "sms"."""
    if channel == "sms":
        my_sms_gateway.send(to=destination, body=f"Your code is {code}")
    else:
        send_mail("Your code", f"Your code is {code}", None, [destination])
```

```python
# settings.py
AAA = {"OTP_SENDER": "myproject.notifications.send_otp"}
```

---

## Social login (Google & GitHub)

The flow is SPA-friendly (no server-side session needed):

1. Front-end calls `GET /api/auth/social/google/url/` → receives an
   `authorization_url` and a `state` string.
2. Front-end stores `state`, then redirects the browser to `authorization_url`.
3. Provider redirects back to your `redirect_uri` with `?code=…&state=…`.
   Verify `state` matches, then…
4. Front-end POSTs the `code` to `POST /api/auth/social/google/` → receives your
   app's JWT `tokens` and the `user`.

Configure credentials:

```python
# settings.py
AAA = {
    "GOOGLE_CLIENT_ID": "…apps.googleusercontent.com",
    "GOOGLE_CLIENT_SECRET": "…",
    "GOOGLE_REDIRECT_URI": "https://yourapp.com/oauth/google/callback",

    "GITHUB_CLIENT_ID": "…",
    "GITHUB_CLIENT_SECRET": "…",
    "GITHUB_REDIRECT_URI": "https://yourapp.com/oauth/github/callback",
}
```

Accounts are linked by verified email when possible, otherwise a new user is
created. Each external identity is recorded in the `SocialAccount` model.

---

## Adding a custom OAuth provider

Subclass `OAuthProvider`, implement `get_user_info`, and register it:

```python
# myproject/oauth_gitlab.py
from aaa.oauth.base import OAuthProvider, OAuthUserInfo

class GitLabOAuthProvider(OAuthProvider):
    name = "gitlab"
    authorize_url = "https://gitlab.com/oauth/authorize"
    access_token_url = "https://gitlab.com/oauth/token"
    default_scopes = "read_user"

    def get_user_info(self, token_response):
        import requests
        r = requests.get(
            "https://gitlab.com/api/v4/user",
            headers={"Authorization": f"Bearer {token_response['access_token']}"},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        return OAuthUserInfo(
            provider=self.name,
            provider_user_id=str(data["id"]),
            email=data.get("email"),
            first_name=data.get("name", ""),
            raw=data,
        )
```

```python
# settings.py
AAA = {
    "OAUTH_PROVIDERS": {
        "google": "aaa.oauth.google.GoogleOAuthProvider",
        "github": "aaa.oauth.github.GitHubOAuthProvider",
        "gitlab": "myproject.oauth_gitlab.GitLabOAuthProvider",
    },
    "GITLAB_CLIENT_ID": "…",
    "GITLAB_CLIENT_SECRET": "…",
    "GITLAB_REDIRECT_URI": "…",
}
```

It is now available at `/api/auth/social/gitlab/`.

---

## Development & tests

```bash
git clone https://github.com/mejomba/aaa
cd aaa
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest           # runs the suite against in-memory SQLite
python -m build  # build the sdist + wheel
```

---

## License

MIT — see [LICENSE](LICENSE).
