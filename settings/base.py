import os
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'verysecretkey')


ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost').split(',')
CSRF_TRUSTED_ORIGINS = os.getenv('CSRF_TRUSTED_ORIGINS', 'https://localhost').split(',')


# Application definition

INSTALLED_APPS = [
	'django.contrib.admin',
	'django.contrib.auth',
	'django.contrib.contenttypes',
	'django.contrib.sessions',
	'django.contrib.messages',
	'whitenoise.runserver_nostatic',
	'django.contrib.staticfiles',
	'django_htmx',
	'django_tables2',
	'taggit',
	'django_tasks_db',
	'core',
	'apps.website',
	'apps.jobs',
]

MIDDLEWARE = [
	'django.middleware.security.SecurityMiddleware',
	'whitenoise.middleware.WhiteNoiseMiddleware',
	'django.contrib.sessions.middleware.SessionMiddleware',
	'django.middleware.common.CommonMiddleware',
	'django.middleware.csrf.CsrfViewMiddleware',
	'django.contrib.auth.middleware.AuthenticationMiddleware',
	'django.contrib.messages.middleware.MessageMiddleware',
	'django.middleware.clickjacking.XFrameOptionsMiddleware',
	'django_htmx.middleware.HtmxMiddleware',
]

ROOT_URLCONF = 'apps.website.urls'

TEMPLATES = [
	{
		'BACKEND': 'django.template.backends.django.DjangoTemplates',
		'DIRS': [
			BASE_DIR / 'apps/website/templates',
			BASE_DIR / 'apps/website/pages',
			BASE_DIR / 'apps/website/components',
		],
		'APP_DIRS': True,
		'OPTIONS': {
			'context_processors': [
				'django.template.context_processors.debug',
				'django.template.context_processors.request',
				'django.contrib.auth.context_processors.auth',
				'django.contrib.messages.context_processors.messages',
			],
			'libraries': {
				'pair_transactions': 'apps.website.pages.pair_transactions.pair_transactions',
			},
		},
	}
]

WSGI_APPLICATION = 'apps.website.wsgi.application'


# Database
# https://docs.djangoproject.com/en/6.0/ref/settings/#databases

DATABASES = {
	'default': {
		'ENGINE': 'django.db.backends.sqlite3',
		'NAME': os.getenv('DATABASE_PATH', BASE_DIR / 'db.sqlite3'),
	}
}


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
	{'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
	{'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
	{'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
	{'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# Internationalization
# https://docs.djangoproject.com/en/6.0/topics/i18n/

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'apps/website/static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Storage configuration (Django 5.2+)
STORAGES = {
	'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
	'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
}


# Default primary key field type
# https://docs.djangoproject.com/en/6.0/ref/settings/#default-auto-field
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'auth.User'

TEST_RUNNER = 'settings.test_runner.ColocatedTestRunner'


TASKS = {'default': {'BACKEND': 'django_tasks_db.DatabaseBackend'}}

LOGGING = {
	'version': 1,
	'disable_existing_loggers': False,
	'handlers': {
		'job_execution_log': {'class': 'core.utils.job_execution_log_handler.JobExecutionLogHandler'},
	},
	'loggers': {
		'core.jobs': {'handlers': ['job_execution_log'], 'level': 'INFO'},
	},
}


# YNAB
YNAB_API_TOKEN = os.getenv('YNAB_API_TOKEN')
YNAB_PERSONAL_BUDGET_ID = os.getenv('YNAB_PERSONAL_BUDGET_ID')
YNAB_SHARED_BUDGET_ID = os.getenv('YNAB_SHARED_BUDGET_ID')

# Environment, used to tell if we are in production or development and by doing so prevent some mutation on external integrations
ENVIRONMENT = os.getenv('ENVIRONMENT', 'development')

# Add "highlightable" css class to django-tables tables so that we can add the special hover effect
DJANGO_TABLES2_TABLE_ATTRS = {'class': 'highlightable'}

# Allow embedding content from same origin (needed for PDF preview in document detail page)
X_FRAME_OPTIONS = 'SAMEORIGIN'
