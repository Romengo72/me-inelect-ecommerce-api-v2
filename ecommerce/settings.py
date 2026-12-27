"""
Django settings for ecommerce project.
Version sécurisée — ME INELECT
"""
import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv

# ==========================================
# CHARGEMENT DES VARIABLES D'ENVIRONNEMENT
# ==========================================
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# ==========================================
# SÉCURITÉ FONDAMENTALE
# ==========================================
SECRET_KEY = os.getenv(
    'SECRET_KEY',
    'django-insecure-yg@6)98h2a+ewtef)c$s2u@l$4smbz!0!*$u!tgm1+6%+(+338'
)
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

# ==========================================
# URL DU FRONTEND (utilisée pour les liens de confirmation)
# ==========================================
# En local : http://localhost:5173
# En production : définir la variable d'env FRONTEND_URL=https://www.me-inelect-online.cm
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:5173')

# ==========================================
# APPLICATIONS
# ==========================================
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Vos apps
    'produits',
    'panier',
    'commandes',
    'comptes',
    'paiements',
    'restaurant',   # ⭐ DOIT ÊTRE PRÉSENT
    'genealogy',
    # Packages tiers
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

# ==========================================
# REST FRAMEWORK
# ==========================================
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework.authentication.TokenAuthentication',
    ),
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/hour',
        'user': '1000/hour',
        'dj_rest_auth': '10/minute',  # ⭐ Ajouté
    },
}

# ==========================================
# MIDDLEWARE
# ==========================================
MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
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

# ==========================================
# BASE DE DONNÉES (SQLite en local, Neon en prod)
# ==========================================
DATABASE_URL = os.environ.get('DATABASE_URL')

if DATABASE_URL and DATABASE_URL.startswith('postgres'):
    DATABASES = {
        'default': dj_database_url.config(
            default=DATABASE_URL,
            conn_max_age=0,
            conn_health_checks=True, 
        )
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# ==========================================
# MOTS DE PASSE
# ==========================================
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ==========================================
# INTERNATIONALISATION
# ==========================================
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Europe/Paris'
USE_I18N = True
USE_TZ = True

# ==========================================
# FICHIERS STATIQUES ET MEDIA
# ==========================================
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATIC_URL = 'static/'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

# ==========================================
# AUTHENTIFICATION (Django standard)
# ==========================================
LOGIN_URL = 'comptes:login'
LOGIN_REDIRECT_URL = 'comptes:profil'
LOGOUT_REDIRECT_URL = 'produits:liste'

# ==========================================
# DJANGO-ALLAUTH — VÉRIFICATION EMAIL OBLIGATOIRE
# ==========================================
ACCOUNT_EMAIL_VERIFICATION = 'mandatory'
ACCOUNT_LOGIN_ON_SIGNUP = False
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = False
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_LOGOUT_ON_GET = True
ACCOUNT_PREVENT_ENUMERATION = True
ACCOUNT_EMAIL_CONFIRMATION_EXPIRE_DAYS = 3
ACCOUNT_EMAIL_CONFIRMATION_HMAC = True

# ⭐ Syntaxe allauth ≥ 65.5
ACCOUNT_LOGIN_METHODS = {'username'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'username*', 'password1*', 'password2*']
ACCOUNT_RATE_LIMITS = {
    'confirm_email': '1/3m',
    'login_failed': '5/5m',
}

# ⭐ Adapter personnalisé
ACCOUNT_ADAPTER = 'comptes.adapters.CustomAccountAdapter'

# ==========================================
# DJ-REST-AUTH — Serializer personnalisé
# ==========================================
REST_AUTH_SERIALIZERS = {
    'USER_DETAILS_SERIALIZER': 'comptes.serializers.CustomUserDetailsSerializer',
}

REST_AUTH = {
    'USER_DETAILS_SERIALIZER': 'comptes.serializers.CustomUserDetailsSerializer',
    'USE_JWT': False,
    'TOKEN_MODEL': 'rest_framework.authtoken.models.Token',
}

# ==========================================
# EMAIL — Configuration SMTP Google (Gmail)
# ==========================================
EMAIL_USE_SMTP = os.getenv('EMAIL_USE_SMTP', 'False') == 'True'

if EMAIL_USE_SMTP:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.gmail.com')
    EMAIL_PORT = int(os.getenv('EMAIL_PORT', 587))
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
    EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')
    EMAIL_TIMEOUT = 30
else:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    'ME INELECT <contact@me-inelect-online.cm>'
)
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_SUBJECT_PREFIX = '[ME INELECT] '

# ==========================================
# VÉRIFICATION TÉLÉPHONIQUE (OTP SMS)
# ==========================================
SMS_PROVIDER = os.getenv('SMS_PROVIDER', 'vsms')
SMS_API_KEY = os.getenv('SMS_API_KEY', '')
SMS_API_SECRET = os.getenv('SMS_API_SECRET', '')
SMS_SENDER_ID = os.getenv('SMS_SENDER_ID', 'MEINELECT')

OTP_CODE_LENGTH = 6
OTP_EXPIRATION_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60

REQUIRE_PHONE_VERIFICATION_FOR_WITHDRAWAL = True
REQUIRE_PHONE_VERIFICATION_FOR_DEPOSIT = True

# ==========================================
# INTÉGRITÉ DES COTES SPORTIVES
# ==========================================
ODDS_API_KEY = os.getenv('ODDS_API_KEY', '')
ODDS_API_PROVIDER = os.getenv('ODDS_API_PROVIDER', 'the_odds_api')
SPORTRADAR_API_KEY = os.getenv('SPORTRADAR_API_KEY', '')
SPORTRADAR_BASE_URL = os.getenv('SPORTRADAR_BASE_URL', 'https://api.sportradar.com/')

ODDS_VALIDATION = {
    'REQUIRE_SERVER_REVALIDATION': True,
    'MAX_ODDS_DEVIATION_PERCENT': 5,
    'MIN_ODDS_VALUE': 1.01,
    'MAX_ODDS_VALUE': 100.0,
    'LOG_ALL_ACCEPTED_ODDS': True,
}

BET_FRAUD_DETECTION = {
    'HIGH_ODDS_THRESHOLD': 10.0,
    'RAPID_BET_WINDOW_MINUTES': 1,
    'RAPID_BET_COUNT_THRESHOLD': 3,
    'SUSPICIOUS_AMOUNT_THRESHOLD': 1000000,
}

# ==========================================
# CORS ET CSRF
# ==========================================
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://me-inelect-ecommerce-v2.onrender.com",
    "https://shop.me-inelect-online.cm",
    "https://www.me-inelect-online.cm",
    "https://me-inelect-online.cm",
    "https://api-shop.me-inelect-online.cm",
]

CSRF_TRUSTED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://me-inelect-ecommerce-v2.onrender.com",
    "https://shop.me-inelect-online.cm",
    "https://www.me-inelect-online.cm",
    "https://me-inelect-online.cm",
    "https://api-shop.me-inelect-online.cm",
]

CORS_ALLOW_CREDENTIALS = True

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    CSRF_COOKIE_HTTPONLY = False
    SESSION_COOKIE_SAMESITE = 'Lax'
    CSRF_COOKIE_SAMESITE = 'Lax'
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# ==========================================
# CINETPAY CONFIGURATION
# ==========================================
CINETPAY_API_KEY = os.getenv('CINETPAY_API_KEY', '')
CINETPAY_SITE_ID = os.getenv('CINETPAY_SITE_ID', '')
CINETPAY_SECRET_KEY = os.getenv('CINETPAY_SECRET_KEY', '')
CINETPAY_API_URL = os.getenv(
    'CINETPAY_API_URL',
    'https://api-checkout.cinetpay.com/v2/payment'
)
CINETPAY_NOTIFY_URL = os.getenv(
    'CINETPAY_NOTIFY_URL',
    'https://api-shop.me-inelect-online.cm/api/payments/notify/'
)
CINETPAY_RETURN_URL = os.getenv(
    'CINETPAY_RETURN_URL',
    'https://www.me-inelect-online.cm/genealogie'
)

MIN_DEPOSIT_AMOUNT = 100
MAX_DEPOSIT_AMOUNT = 5000000
MIN_WITHDRAWAL_AMOUNT = 2000
MANUAL_REVIEW_THRESHOLD = 25000000

# ==========================================
# LOGGING — Journalisation des événements de sécurité
# ==========================================
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name} : {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'security_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.path.join(BASE_DIR, 'logs', 'security.log'),
            'maxBytes': 1024 * 1024 * 5,
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django.security': {
            'handlers': ['console', 'security_file'],
            'level': 'INFO',
            'propagate': False,
        },
        'me_inelect.security': {
            'handlers': ['console', 'security_file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

LOG_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)

# ==========================================
# DIVERS
# ==========================================
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

SILENCED_SYSTEM_CHECKS = ['urls.W005']

# ══════════════════════════════════════════════════════════════
# BIOMÉTRIE — Clé de chiffrement Fernet (Me_Généalogie)
# ══════════════════════════════════════════════════════════════
# Générer avec :
#   python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"
# En production : définir BIOMETRIC_ENCRYPTION_KEY dans Render.
BIOMETRIC_ENCRYPTION_KEY = os.getenv('BIOMETRIC_ENCRYPTION_KEY', '')

# ══════════════════════════════════════════════════════════════
# CLOUDINARY — Persistance photos généalogie
# ══════════════════════════════════════════════════════════════
import cloudinary

cloudinary.config(
    cloud_name=os.getenv('CLOUDINARY_CLOUD_NAME', ''),
    api_key=os.getenv('CLOUDINARY_API_KEY', ''),
    api_secret=os.getenv('CLOUDINARY_API_SECRET', ''),
    secure=True,
)