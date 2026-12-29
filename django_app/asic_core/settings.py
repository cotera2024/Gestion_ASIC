import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(os.path.join(BASE_DIR, '.env'))
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
MEDIA_ROOT = BASE_DIR / "media"


DEBUG = os.getenv("ASIC_DEBUG") == "1"
ALLOWED_HOSTS = ['127.0.0.1', 'localhost']


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "widget_tweaks",
    "django_extensions",
    'hospital.apps.HospitalConfig',
    'tinymce',
    'django_user_agents',
]


TINYMCE_SPELLCHECKER = False
TINYMCE_COMPRESSOR = False
TINYMCE_FILEBROWSER = False
MIDDLEWARE = [

    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "hospital.middleware.cabeceras_seguridad.CabecerasDeSeguridadMiddleware",
    "django.middleware.gzip.GZipMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_user_agents.middleware.UserAgentMiddleware",
    "hospital.middleware.auditoria.SecurityAuditMiddleware",
    "hospital.middleware.plantillas_moviles.MobileTemplateMiddleware",
    "hospital.middleware.servicios_en_linea.ServiciosEnLineaMiddleware",
    "hospital.middleware.mantenimiento.MantenimientoMiddleware",
    "hospital.middleware.rendimiento.MonitorRendimientoMiddleware",
]


STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [STATIC_DIR]


STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]


WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
WHITENOISE_MAX_AGE = 0 if DEBUG else 7 * 24 * 3600
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "hospital.almacen_estaticos.EstaticosVersionados"},
}


TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [TEMPLATE_DIR],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                'hospital.context_processors.configuracion_global',
                'hospital.context_processors.notificaciones_globales',
                'hospital.context_processors.system_config',
                'hospital.context_processors.apariencia',
            ],
        },
    },
]


import json
import logging
import uuid

logging.basicConfig(level=logging.INFO if DEBUG else logging.WARNING, format='[%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

PROJECT_ROOT = BASE_DIR.parent
DATA_BASE_DIR = PROJECT_ROOT / "DataBase"

print("\n" + "="*50)
print("       SISTEMA ASIC - CARGA DE CONFIGURACIÓN")
print("="*50)
print(f" > PROJECT_ROOT: {PROJECT_ROOT}")
print(f" > DATA_BASE_DIR: {DATA_BASE_DIR}")

CONFIG_FILE = BASE_DIR / "core_config" / "data" / "system_config.json"
sys_config = {}

if CONFIG_FILE.exists():
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            sys_config = json.load(f)
        logger.info(f"Configuración cargada desde {CONFIG_FILE}")
    except Exception as e:
        logger.error(f"Error leyendo JSON: {e}. Usando valores por defecto.")
else:
    logger.warning(f"Archivo {CONFIG_FILE} no encontrado. Usando defaults.")

def get_config(key, default=None):
    value = os.environ.get(key)
    if value is not None:
        return value
    return sys_config.get(key, default)

def is_enabled(key, default='enabled'):
    val = str(get_config(key, default)).lower()
    return val in ['enabled', 'true', '1', 'yes']

def get_int(key, default):
    try:
        return int(get_config(key, default))
    except (ValueError, TypeError):
        return int(default)

def generar_user_agent_por_pc():
    if os.name == 'nt':
        base_dir = Path(os.environ['APPDATA'])
    else:
        base_dir = Path.home() / '.config'
    app_dir = base_dir / 'mi_app_portatil_osm'
    app_dir.mkdir(parents=True, exist_ok=True)
    id_file = app_dir / 'pc_id.txt'
    if id_file.exists():
        pc_id = id_file.read_text().strip()
    else:
        pc_id = f"pc_{uuid.uuid4().hex[:8]}"
        id_file.write_text(pc_id)
    return f"MiAppPortatil/1.0 (ID:{pc_id})"

ASIC_ONLINE       = is_enabled('online', 'enabled')
ASIC_MULTIUSER    = is_enabled('multiusuarios', 'enabled')
ASIC_OPTIMIZED    = is_enabled('optimizacion', 'disabled')
ASIC_GPU_SUPPORT  = is_enabled('graficos', 'enabled') and is_enabled('GPU_ENABLED', 'true') and not ASIC_OPTIMIZED
ASIC_OS_DETECTED  = get_config('sistema_operativo', get_config('OS_NAME', 'Unknown Linux'))

# si caddy ya comprime con zstd/gzip quitamos gzip de django pa no hacer doble trabajo y ahorrar cpu
if not ASIC_MULTIUSER or os.environ.get("ASIC_CENTRALIZADO") == "1":
    MIDDLEWARE.remove("django.middleware.gzip.GZipMiddleware")

print(f" > Modo Online:      {'ACTIVO' if ASIC_ONLINE else 'DESACTIVADO'}")
print(f" > Multi-Usuario:    {'HABILITADO (Red Local)' if ASIC_MULTIUSER else 'SOLO LOCALHOST'}")
print(f" > Optimización:     {'MÁXIMA (Low-End PC)' if ASIC_OPTIMIZED else 'NORMAL'}")
print(f" > Soporte Gráfico:  {'GPU ACELERADA' if ASIC_GPU_SUPPORT else 'SOFTWARE'}")
print(f" > S.O. Host:        {ASIC_OS_DETECTED}")

NOMINATIM_USER_AGENT = generar_user_agent_por_pc()
DEFAULT_COUNTRY = "Venezuela"
print(f" > Nominatim User-Agent: {NOMINATIM_USER_AGENT}")

env_allowed = os.getenv("ALLOWED_HOSTS")
hosts_adicionales = [h.strip() for h in (env_allowed or "").split(",") if h.strip()]
if ASIC_MULTIUSER:
    from .red_local import HostsDelEquipo
    ALLOWED_HOSTS = HostsDelEquipo(hosts_adicionales)
elif hosts_adicionales:
    ALLOWED_HOSTS = hosts_adicionales
else:
    ALLOWED_HOSTS = ['127.0.0.1', 'localhost']

LANGUAGE_CODE = "es-ve"
TIME_ZONE = "America/Caracas"
USE_I18N = True
USE_TZ = True

SECRET_KEY = get_config('SECRET_KEY')
if SECRET_KEY is None:
    raise ValueError("La variable SECRET_KEY no está definida en el entorno ni en system_config.json. Ejecute setup_first_run.py para generarla.")
CRYPTO_KEY = get_config('CRYPTO_KEY')
if CRYPTO_KEY is None:
    raise ValueError("La variable CRYPTO_KEY no está definida en el entorno ni en system_config.json. Ejecute setup_first_run.py para generarla.")

# sqlite wal pa pc bajas o un solo usuario asi ahorra ram y aguanta si se va la luz
# mariadb solo entra cuando hay varios usuarios en red local por la concurrencia
ASIC_MODO_DB = get_config('modo_db')
if ASIC_MODO_DB == 'sqlite' or (ASIC_OPTIMIZED and not ASIC_MULTIUSER):
    SQLITE_DB_PATH = DATA_BASE_DIR / 'db_optimized.sqlite3'
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': str(SQLITE_DB_PATH),
            'CONN_MAX_AGE': 0,
            'OPTIONS': {
                'timeout': int(os.getenv('SQLITE_BUSY_TIMEOUT', 20000)) // 1000,
            }
        }
    }
    print(f" > Motor de BD: SQLite -> {SQLITE_DB_PATH}")
else:
    import pymysql
    pymysql.install_as_MySQLdb()

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': 'hospital_db',
            'USER': os.getenv('DB_USER'),
            'PASSWORD': os.getenv('DB_USER_PASSWORD'),
            'HOST': '127.0.0.1',
            'PORT': '3307',
            'CONN_MAX_AGE': 60 if ASIC_OPTIMIZED else 600,
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
                'charset': 'utf8mb4',
                'connect_timeout': 15,
            },
        }
    }
    print(" > Motor de BD: MariaDB (modo completo/multiusuario)")

CACHE_DIR = DATA_BASE_DIR / 'persistent_disk_cache.db' / 'cache_storage_sqlite3'
CACHE_DIR.mkdir(parents=True, exist_ok=True)
print(f" > Caché ubicada en: {CACHE_DIR}")

# usa diskcache es mas lento en disco pero en ram no sirve pq este sistema lo apagan y prenden varias veces y es mejor q la cache este alli
# min_compress_len en 10mb pq cifrada.py ya comprime con zlib antes del aes-gcm
CACHES = {
    'default': {
        'BACKEND': 'hospital.cache.persistente.CacheDeConexionAbierta',
        'LOCATION': str(CACHE_DIR),
        'TIMEOUT': None,
        'SHARDS': get_int('CACHE_SHARDS', 8),
        'DATABASE_TIMEOUT': 30,
        'OPTIONS': {
            'size_limit': get_int('CACHE_SIZE_LIMIT_MB', 1024) * 1024 * 1024,
            'pickle_protocol': 5,
            'min_compress_len': 10 * 1024 * 1024,
            'eviction_policy': 'least-recently-used',
            'sqlite_journal_mode': 'WAL',
            'sqlite_synchronous': 'NORMAL',
            'sqlite_mmap_size': get_int('CACHE_MMAP_SIZE_BYTES', 268435456),
            'sqlite_cache_size': get_int('CACHE_SQLITE_CACHE_PAGES', 16000),
        },
    }
}

# en tests usamos locmem (la cache en la ram) pa no ensuciar ni depender del diskcache de verdad osea para los tests y ya
import sys
if 'test' in sys.argv:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'asic-test-cache',
        }
    }

# wal y synchronous normal es rapido pero se deja q compruebe los datos no uses la opcion de no comprobar pq si se va la luz se corrompen los datos
if DATABASES['default']['ENGINE'].endswith('sqlite3'):
    from django.db.backends.signals import connection_created

    _MODOS_JOURNAL_SQLITE = {'WAL', 'DELETE', 'TRUNCATE', 'PERSIST', 'MEMORY', 'OFF'}
    _MODOS_SYNC_SQLITE = {'OFF', 'NORMAL', 'FULL', 'EXTRA'}
    _MODOS_TEMP_SQLITE = {'0', '1', '2', 'DEFAULT', 'FILE', 'MEMORY'}

    def _leer_opcion_sqlite(nombre_env, defecto, permitidos):
        valor = str(os.getenv(nombre_env, defecto)).strip().upper()
        return valor if valor in permitidos else defecto

    def _leer_entero_sqlite(nombre_env, defecto):
        try:
            return int(os.getenv(nombre_env, str(defecto)))
        except (ValueError, TypeError):
            return defecto

    def aplicar_pragmas_sqlite(sender, connection, **kwargs):
        if connection.vendor == 'sqlite':
            journal_mode = _leer_opcion_sqlite('SQLITE_JOURNAL_MODE', 'WAL', _MODOS_JOURNAL_SQLITE)
            cache_size = _leer_entero_sqlite('SQLITE_CACHE_SIZE_KB', -20000)
            mmap_size = max(0, _leer_entero_sqlite('SQLITE_MMAP_SIZE_BYTES', 268435456))
            temp_store = _leer_opcion_sqlite('SQLITE_TEMP_STORE', '2', _MODOS_TEMP_SQLITE)
            synchronous = _leer_opcion_sqlite('SQLITE_SYNCHRONOUS', 'NORMAL', _MODOS_SYNC_SQLITE)
            with connection.cursor() as cursor:
                cursor.execute(f"PRAGMA journal_mode={journal_mode}")
                cursor.execute(f"PRAGMA cache_size={cache_size}")
                cursor.execute(f"PRAGMA mmap_size={mmap_size}")
                cursor.execute(f"PRAGMA temp_store={temp_store}")
                cursor.execute(f"PRAGMA synchronous={synchronous}")

    connection_created.connect(aplicar_pragmas_sqlite)
    print(" > SQLite: Pragmas de optimización aplicadas en cada conexión.")


ROOT_URLCONF = "asic_core.urls"
WSGI_APPLICATION = "asic_core.wsgi.application"
MEDIA_URL = "/media/"
LOGIN_REDIRECT_URL = "/afterlogin"
LOGIN_URL = 'adminlogin'


EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = "smtp.gmail.com"
EMAIL_USE_TLS = True
EMAIL_PORT = 587


DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
_csrf_env = os.getenv("CSRF_TRUSTED_ORIGINS", "")
CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf_env.split(",") if o.strip()]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 9}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

PASSWORD_HASHERS = [
    "hospital.nucleo.hashers.Argon2ModeradoPasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]


SECURE_CROSS_ORIGIN_OPENER_POLICY = None

print("STATIC_ROOT:", STATIC_ROOT)

import mimetypes
mimetypes.add_type("text/css", ".css", True)
mimetypes.add_type("text/javascript", ".js", True)

ASIC_USAR_HTTPS = os.environ.get("ASIC_CENTRALIZADO") == "1"

X_FRAME_OPTIONS = 'SAMEORIGIN'
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = ASIC_USAR_HTTPS
CSRF_COOKIE_SECURE = ASIC_USAR_HTTPS
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_BROWSER_XSS_FILTER = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

# cached_db pa no consultar django_session en cada click pero manteniendo respaldo en bd
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_AGE = 28800

PASSWORD_RESET_TIMEOUT = 1800

DATA_UPLOAD_MAX_MEMORY_SIZE = 30 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 30 * 1024 * 1024
