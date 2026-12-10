"""
Django settings for ecommerce project.
"""
import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv

# Chargement des variables d'environnement
load_dotenv()

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'django-insecure-yg@6)98h2a+ewtef)c$s2u@l$4smbz!0!*$u!tgm1+6%+(+338')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = [
    "www.me-inelect-online.cm",
    "me-inelect-online.cm",
    "shop.me-inelect-online.cm",
    "api-shop.me-inelect-online.cm",
    "paris.me-inelect-online.cm",
    "me-inelect-ecommerce-api-v2.onrender.com",
    ".onrender.com",
    "localhost",
    "127.0.0.1",
]

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'produits',
    'panier',
    'commandes',
    'comptes',
    'paiements',
    'rest_framework',
    'rest_framework.authtoken',
    'dj_rest_auth',
    'dj_rest_auth.registration',
    'django.contrib.sites',
    'allauth',
    'allauth.account',
    'allauth.socialaccount',
    'corsheaders',
]

SITE_ID = 1

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework.authentication.TokenAuthentication',
    ),
}

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware', # Doit rester en premier
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'allauth.account.middleware.AccountMiddleware',
]

ROOT_URLCONF = 'ecommerce.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'ecommerce.wsgi.application'

# Connexion à PostgreSQL via Render
DATABASES = {
    'default': dj_database_url.config(
        default=os.environ.get('DATABASE_URL', f'sqlite:///{BASE_DIR / "db.sqlite3"}'),
        conn_max_age=600,
        ssl_require=True
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Europe/Paris'
USE_I18N = True
USE_TZ = True

# Static files
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATIC_URL = 'static/'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

LOGIN_URL = 'comptes:login'
LOGIN_REDIRECT_URL = 'comptes:profil'
LOGOUT_REDIRECT_URL = 'produits:liste'

# Jenga API
JENGA_CLIENT_ID = os.getenv('JENGA_CLIENT_ID')
JENGA_CLIENT_SECRET = os.getenv('JENGA_CLIENT_SECRET')
JENGA_API_BASE_URL = os.getenv('JENGA_API_BASE_URL', 'https://api.jengahq.io/v1/')

SESSION_SAVE_EVERY_REQUEST = True

# ==========================================
# CONFIGURATION CORS ET CSRF (CRUCIAL)
# ==========================================
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://me-inelect-ecommerce-v2.onrender.com",
    # ⭐ NOUVEAUX DOMAINES AJOUTÉS :
    "https://shop.me-inelect-online.cm",
    "https://www.me-inelect-online.cm",
    "https://me-inelect-online.cm",
    "https://api-shop.me-inelect-online.cm",
]

CSRF_TRUSTED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://me-inelect-ecommerce-v2.onrender.com",
    # ⭐ NOUVEAUX DOMAINES AJOUTÉS :
    "https://shop.me-inelect-online.cm",
    "https://www.me-inelect-online.cm",
    "https://me-inelect-online.cm",
    "https://api-shop.me-inelect-online.cm",
]

CORS_ALLOW_CREDENTIALS = True