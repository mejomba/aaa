"""aaa – a pluggable Django REST Framework authentication system.

This package provides a complete, batteries-included authentication backend for
Django projects:

* A custom :class:`~aaa.models.User` model keyed on **email or phone number**
  (instead of the default ``username``) together with a custom
  :class:`~aaa.managers.UserManager`.
* JWT based registration / login / logout / refresh flows built on
  ``djangorestframework-simplejwt``.
* One-Time-Password (OTP) verification for phone numbers and emails.
* Pluggable social authentication (Google, GitHub and an extensible base class
  for adding more providers).

The public entry point you normally need is :mod:`aaa.urls`, which you include
in your project's URL configuration. See the project ``README.md`` for a full
walk-through.
"""

# The default app config so ``INSTALLED_APPS = ["aaa"]`` just works without the
# consumer having to point at ``aaa.apps.AaaConfig`` explicitly.
default_app_config = "aaa.apps.AaaConfig"

# Single source of truth for the package version. Kept in sync with the version
# declared in ``pyproject.toml``.
__version__ = "0.1.0"
