"""Minimal Django settings used to run the ``aaa`` test suite.

This module also doubles as a copy-pasteable reference for the settings a real
project needs in order to use the package (see the project README for the full
explanation of each entry).
"""

# A throwaway secret key; never reuse this in a real project.
SECRET_KEY = "test-secret-key-not-for-production"

DEBUG = True

# In-memory SQLite keeps the test suite fast and side-effect free.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party.
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",  # Enables logout/blacklisting.
    # This package.
    "aaa",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "tests.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

# -- The two settings that activate the package --------------------------------
# Point Django at our custom user model.
AUTH_USER_MODEL = "aaa.User"

# Register the email-or-phone authentication backend (keep the default one too
# so the admin's username/password still works for superusers if desired).
AUTHENTICATION_BACKENDS = [
    "aaa.backends.EmailOrPhoneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# DRF defaults to JWT authentication for the API.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
}

# Use a local-memory cache so the OTP service has somewhere to store codes.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# Package-specific configuration.
AAA = {
    "OTP_LENGTH": 6,
    "OTP_TTL_SECONDS": 300,
}

USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
