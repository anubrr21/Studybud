from pathlib import Path
import os
import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.getenv('DEBUG', 'False') == 'True'
SECRET_KEY = os.environ.get('SECRET_KEY') or ('local-development-only' if DEBUG else None)
ALLOWED_HOSTS = ['*']

ON_VERCEL = bool(os.environ.get('VERCEL'))
SITE_URL = os.environ.get('SITE_URL') or (
    f"https://{os.environ['VERCEL_PROJECT_PRODUCTION_URL']}" if os.environ.get('VERCEL_PROJECT_PRODUCTION_URL')
    else 'https://studybud-kxsv.onrender.com')
REDIS_URL = os.environ.get('REDIS_URL') or os.environ.get('KV_URL')

BREVO_API_KEY = os.environ.get('BREVO_SMTP_KEY')
DEFAULT_FROM_EMAIL = 'StudyBud <no-reply@studybud.com>'
LOGIN_URL = '/login/'
LOGGING = {
    'version': 1, 'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'loggers': {'base': {'handlers': ['console'], 'level': 'INFO', 'propagate': False}},
}
SESSION_COOKIE_AGE = 60 * 24 * 3600
PASSWORD_RESET_TIMEOUT = 24 * 3600
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

INSTALLED_APPS = [
    'daphne',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'base',
    'rest_framework',
    'corsheaders',
    'channels',
]
if ON_VERCEL:
    INSTALLED_APPS.remove('daphne')
AUTH_USER_MODEL = 'base.User'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'studybud.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'base.context_processors.notification_count',
            ],
        },
    },
]

WSGI_APPLICATION = 'studybud.wsgi.application'

if os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(
            default=os.environ.get("DATABASE_URL"),
            conn_max_age=0 if ON_VERCEL else 600,
            disable_server_side_cursors=ON_VERCEL,
            ssl_require=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / 'staticfiles'

import mimetypes
mimetypes.add_type("application/javascript", ".js", True)
mimetypes.add_type("text/javascript", ".js", True)

if REDIS_URL:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels_redis.pubsub.RedisPubSubChannelLayer",
            "CONFIG": {"hosts": [REDIS_URL]},
        },
    }
else:
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
STORAGES = {
    'default': {'BACKEND': 'base.storage.BlobStorage' if os.environ.get('BLOB_STORE_ID') or os.environ.get('BLOB_READ_WRITE_TOKEN')
                else 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
}
MAX_UPLOAD = 100 * 1024 * 1024

ASGI_APPLICATION = 'studybud.asgi.application'

CSRF_TRUSTED_ORIGINS = [
    "https://studybud-kxsv.onrender.com",
    SITE_URL,
]

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

ONESIGNAL_APP_ID = "9a9d316f-aaeb-4eca-95ee-c70a32e1b3d1"
ONESIGNAL_REST_API_KEY = os.environ.get('ONESIGNAL_REST_API_KEY')

HELPER_KEY = os.environ.get('HELPER_KEY', '')
HELPER_URL = os.environ.get('HELPER_URL', '')
HELPER_MODEL = os.environ.get('HELPER_MODEL', '')
HELPER_BACKUP_KEY = os.environ.get('HELPER_BACKUP_KEY', '')
HELPER_BACKUP_URL = os.environ.get('HELPER_BACKUP_URL', '')
HELPER_BACKUP_MODEL = os.environ.get('HELPER_BACKUP_MODEL', '')
HELPER_EACH = 40
HELPER_ALL = 600

if not DEBUG:
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_BROWSER_XSS_FILTER = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    X_FRAME_OPTIONS = 'DENY'

SECURE_CONTENT_TYPE_NOSNIFF = False
