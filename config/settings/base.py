"""Configurações comuns a todos os ambientes do SUAP V2.

Valores sensíveis ou que mudam por máquina vêm de variáveis de ambiente,
lidas do arquivo .env na raiz do projeto (fora do repositório; modelo em
.env.example).
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.contas",
    "apps.academico",
    "apps.importacao",
    "apps.notas",
    "apps.analytics",
    "apps.paineis",
    "apps.relatorios",
    "apps.api",
    "apps.auditoria",
    "apps.ops",
    "axes",
    "django_q",
    "rest_framework",
    "drf_spectacular",
    "drf_spectacular_sidecar",  # arquivos do Swagger UI, sem CDN de terceiros
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.ops.seguranca.CabecalhosDeSeguranca",  # CSP e afins; registra os acessos negados
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Último, como pede o django-axes: transforma o bloqueio por tentativas em resposta 429.
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {"default": env.db("DATABASE_URL")}

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Fortaleza"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Contas e autenticação (E1: IDs 1, 2 e 15) -------------------------------------------------
AUTH_USER_MODEL = "contas.Usuario"

# Domínios de e-mail aceitos no cadastro. Pendente de confirmação institucional (o plano cita
# @ifpb.edu.br e @academico.ifpb.edu.br; o segundo é dos estudantes, que não têm perfil).
# Confirmado pelo usuário em 11/11/2026 (docs/planejamento/14-decisoes-pendencias.md).
CONTAS_DOMINIOS_EMAIL = env.list("CONTAS_DOMINIOS_EMAIL", default=["ifpb.edu.br", "academico.ifpb.edu.br"])

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",  # recusa o login de quem está bloqueado
    "django.contrib.auth.backends.ModelBackend",  # recusa usuários desativados
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "contas:entrar"
LOGIN_REDIRECT_URL = "painel"
LOGOUT_REDIRECT_URL = "contas:entrar"

# Sessão expira após N minutos sem uso (o prazo é renovado a cada requisição) e ao fechar o navegador.
SESSION_COOKIE_AGE = env.int("CONTAS_SESSAO_INATIVIDADE_MINUTOS", default=30) * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

# Convite e redefinição de senha: validade do link enviado por e-mail.
PASSWORD_RESET_TIMEOUT = env.int("CONTAS_LINK_SENHA_VALIDADE_HORAS", default=72) * 3600

# Bloqueio por tentativas (django-axes): N falhas seguidas bloqueiam a CONTA (o e-mail digitado,
# em minúsculas), venha de qualquer IP, até o fim do prazo ou até um administrador desbloquear.
AXES_FAILURE_LIMIT = env.int("CONTAS_LOGIN_FALHAS_PARA_BLOQUEIO", default=5)
AXES_COOLOFF_TIME = timedelta(minutes=env.int("CONTAS_LOGIN_BLOQUEIO_MINUTOS", default=30))
AXES_LOCKOUT_PARAMETERS = ["username"]
AXES_RESET_ON_SUCCESS = True
AXES_LOCKOUT_TEMPLATE = "contas/bloqueado.html"  # resposta 429 com explicação
AXES_USERNAME_FORM_FIELD = "username"  # nome do campo no formulário de login do Django
AXES_USERNAME_CALLABLE = "apps.contas.autenticacao.email_da_tentativa"
AXES_CLIENT_IP_CALLABLE = "apps.contas.rede.ip_do_cliente"
# O axes recomenda bloquear também por IP (W006). Não fazemos isso: na rede de um campus todos saem
# pelo mesmo IP público, e 5 erros de pessoas diferentes trancariam o campus inteiro. O risco de
# testar uma senha comum em várias contas fica com o limite por IP logo abaixo, bem mais alto.
SILENCED_SYSTEM_CHECKS = ["axes.W006"]

# Limites por endereço de rede (E9, apps/contas/limites.py): N falhas de login do mesmo IP, em qualquer
# conta, param o login daquele IP; e pedidos de nova senha por hora, por e-mail e por IP.
CONTAS_LIMITE_IP_FALHAS = env.int("CONTAS_LIMITE_IP_FALHAS", default=60)
CONTAS_LIMITE_IP_MINUTOS = env.int("CONTAS_LIMITE_IP_MINUTOS", default=15)
CONTAS_LIMITE_SENHA_POR_EMAIL = env.int("CONTAS_LIMITE_SENHA_POR_EMAIL", default=3)
CONTAS_LIMITE_SENHA_POR_IP = env.int("CONTAS_LIMITE_SENHA_POR_IP", default=20)
# Cabeçalho (nome no formato do WSGI, ex.: HTTP_CF_CONNECTING_IP) em que o proxy escreve o IP de quem
# acessa. Vazio: sem proxy, vale o endereço da conexão. Só configure se TODA requisição passar pelo proxy.
CABECALHO_DO_IP = env("DJANGO_CABECALHO_DO_IP", default="")

# --- Auditoria e guarda de dados (E9: ID 13 e PRC-14) --------------------------------------------
# Chave que assina os eventos. Trocá-la depois faz a conferência acusar todos os eventos antigos. Sem ela,
# a assinatura usa a SECRET_KEY, e aí é a SECRET_KEY que não pode mudar.
AUDITORIA_CHAVE = env("AUDITORIA_CHAVE", default="") or SECRET_KEY
# Dias de guarda dos eventos. 0: guarda tudo, até a instituição definir um prazo (mínimo aceito: 180).
AUDITORIA_GUARDA_DIAS = env.int("AUDITORIA_GUARDA_DIAS", default=0)
# Dias de guarda dos registros de tentativas do django-axes (e-mail, IP e navegador).
ACESSOS_GUARDA_DIAS = env.int("ACESSOS_GUARDA_DIAS", default=180)

# E-mail (convites e redefinição de senha). Sem configuração, as mensagens saem no terminal.
# Para enviar de verdade, o .env aponta o SMTP; a senha fica num arquivo fora do repositório
# (%USERPROFILE%\.suap_v2\), nunca no .env nem no código.
EMAIL_BACKEND = env("DJANGO_EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DJANGO_DEFAULT_FROM_EMAIL", default="SUAP V2 <nao-responda@localhost>")
EMAIL_HOST = env("DJANGO_EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("DJANGO_EMAIL_PORT", default=25)
EMAIL_USE_TLS = env.bool("DJANGO_EMAIL_USE_TLS", default=False)
EMAIL_HOST_USER = env("DJANGO_EMAIL_HOST_USER", default="")
EMAIL_TIMEOUT = 20  # segundos: um SMTP fora do ar não trava a tela de cadastro


def ler_segredo(variavel: str) -> str:
    """Conteúdo do arquivo cujo caminho está na variável de ambiente (vazio se não houver)."""
    valor = env(variavel, default="")
    caminho = Path(valor).expanduser() if valor else None
    if caminho is None or not caminho.is_file():
        return ""  # sem a senha, o envio falha e a tela de cadastro avisa que o convite não saiu
    # A senha de app do Google aparece em grupos separados por espaço; o SMTP quer sem espaços.
    return "".join(caminho.read_text(encoding="utf-8").split())


EMAIL_HOST_PASSWORD = ler_segredo("DJANGO_EMAIL_SENHA_ARQUIVO")

# Alternativa ao SMTP, para servidores que bloqueiam as portas de e-mail (Render grátis): um Apps Script
# do Google recebe a mensagem por HTTPS (apps/ops/email_apps_script.py). A chave vem do ambiente do
# servidor, nunca do repositório.
EMAIL_APPS_SCRIPT_URL = env("DJANGO_EMAIL_APPS_SCRIPT_URL", default="")
EMAIL_APPS_SCRIPT_CHAVE = env("DJANGO_EMAIL_APPS_SCRIPT_CHAVE", default="")

# Endereço do site usado nos links dos e-mails (ex.: http://192.168.0.10:8000). Vazio: o endereço
# por onde o administrador acessou. Serve para o link abrir em outro computador.
ENDERECO_PUBLICO = env("DJANGO_ENDERECO_PUBLICO", default="").rstrip("/")

# Modelo estatístico opcional da E5 (regressão logística treinada com anos anteriores). Desligado por
# padrão: só faz sentido com histórico real de pelo menos 2 anos (docs/design/formulas-e-indicadores.md).
ANALYTICS_MODELO_ESTATISTICO = env.bool("ANALYTICS_MODELO_ESTATISTICO", default=False)

# Executável do Tesseract OCR (precisa do idioma "por" instalado).
TESSERACT_CMD = env("TESSERACT_CMD", default=r"C:\Program Files\Tesseract-OCR\tesseract.exe")

# --- Cadastros acadêmicos e importação (E2) ----------------------------------------------------
# Formato da matrícula (PRC-09): 12 dígitos no boletim de exemplo; pendente de confirmação.
ACADEMICO_MATRICULA_REGEX = env("ACADEMICO_MATRICULA_REGEX", default=r"^\d{12}$")

# PDFs enviados ficam numa pasta privada (fora de static/, nunca servida diretamente; fora do Git).
MEDIA_ROOT = env("DJANGO_MEDIA_ROOT", default=str(BASE_DIR / "media"))

# --- Importação de boletins (E3) ---------------------------------------------------------------
# Limites do envio (pendentes de confirmação com a TI; ajustáveis no .env).
IMPORTACAO_TAMANHO_MAXIMO_MB = env.int("IMPORTACAO_TAMANHO_MAXIMO_MB", default=10)
IMPORTACAO_MAXIMO_PAGINAS = env.int("IMPORTACAO_MAXIMO_PAGINAS", default=20)
IMPORTACAO_LOTE_MAXIMO_ARQUIVOS = env.int("IMPORTACAO_LOTE_MAXIMO_ARQUIVOS", default=50)
IMPORTACAO_LOTE_MAXIMO_MB = env.int("IMPORTACAO_LOTE_MAXIMO_MB", default=100)
# Resolução do OCR (PDF escaneado). 300 dpi é o recomendado pelo Tesseract.
IMPORTACAO_OCR_DPI = env.int("IMPORTACAO_OCR_DPI", default=300)

# --- Relatórios e exportações (E7) -------------------------------------------------------------
# PDF com mais linhas de notas (estudante × disciplina) que isto é gerado na fila, não na hora.
RELATORIOS_LINHAS_NA_HORA = env.int("RELATORIOS_LINHAS_NA_HORA", default=400)
# O arquivo gerado na fila tem dados de estudantes: é apagado depois deste prazo.
RELATORIOS_VALIDADE_HORAS = env.int("RELATORIOS_VALIDADE_HORAS", default=24)

# --- API REST (E8: IDs 12, 28 e 29) -------------------------------------------------------------
# Requisições por minuto de cada credencial (ou de cada pessoa, pelo navegador). "pesado": envio de
# boletins e geração de relatórios. O contador fica na memória do processo do site.
API_LIMITES = {
    "geral": env.int("API_LIMITE_POR_MINUTO", default=120),
    "pesado": env.int("API_LIMITE_PESADO_POR_MINUTO", default=20),
}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.api.autenticacao.TokenDeCliente",
        "rest_framework.authentication.SessionAuthentication",  # navegador, com CSRF
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
        "apps.api.permissoes.PermissaoDoCliente",
    ],
    "DEFAULT_THROTTLE_CLASSES": ["apps.api.limites.LimiteGeral"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.api.paginacao.Paginacao",
    "DEFAULT_SCHEMA_CLASS": "apps.api.documentacao.EsquemaDaApi",
    "DEFAULT_CONTENT_NEGOTIATION_CLASS": "apps.api.negociacao.SempreJson",
    "EXCEPTION_HANDLER": "apps.api.erros.tratar",
}
SPECTACULAR_SETTINGS = {
    "TITLE": "API do SUAP V2",
    "VERSION": "1.0.0",
    "OAS_VERSION": "3.1.0",
    "SCHEMA_PATH_PREFIX": "/api/v1/",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,  # arquivo no envio e texto na resposta são esquemas diferentes
    "SORT_OPERATIONS": False,
    "PREPROCESSING_HOOKS": ["apps.api.documentacao.so_a_api"],
    "POSTPROCESSING_HOOKS": ["apps.api.documentacao.completar"],
}

# Fila de tarefas (Django-Q2 com o próprio PostgreSQL como fila; sem Redis). Em desenvolvimento, o
# scripts\dev.ps1 sobe o "qcluster" junto com o servidor. Uma leitura com OCR leva cerca de 20 s.
Q_CLUSTER = {
    "name": "suap_v2",
    "orm": "default",
    "workers": env.int("FILA_PROCESSOS", default=2),
    "timeout": 300,  # uma leitura que passe de 5 min é interrompida e marcada como falha
    "retry": 360,  # precisa ser maior que o timeout
    "max_attempts": 1,  # a leitura não é repetida sozinha: o professor reenvia, se quiser
    "catch_up": False,
    "label": "Fila de tarefas",
}

# --- Backup e monitoramento (E10: IDs 14 e 27) ---------------------------------------------------
# Pasta dos backups e arquivo da chave que os criptografa, os dois fora do repositório. Sem a chave
# nenhum backup abre: guarde uma cópia dela em outro lugar.
BACKUP_PASTA = env("BACKUP_PASTA", default=str(Path.home() / "Backups SUAP V2"))
BACKUP_CHAVE_ARQUIVO = env("BACKUP_CHAVE_ARQUIVO", default=str(Path.home() / ".suap_v2" / "backup_chave.txt"))
# Programas do PostgreSQL (pg_dump, pg_restore, initdb), da versão do servidor ou mais nova.
BACKUP_POSTGRES_BIN = env("BACKUP_POSTGRES_BIN", default=r"C:\Program Files\PostgreSQL\16\bin")
# Quantos ficam: o mais novo de cada um dos últimos N dias, semanas e meses com backup.
BACKUP_DIAS = env.int("BACKUP_DIAS", default=7)
BACKUP_SEMANAS = env.int("BACKUP_SEMANAS", default=4)
BACKUP_MESES = env.int("BACKUP_MESES", default=12)
BACKUP_TESTE_A_CADA_DIAS = env.int("BACKUP_TESTE_A_CADA_DIAS", default=7)
# Dias sem backup até o sistema avisar os administradores (0: não vigia, como no desenvolvimento).
BACKUP_ALERTA_DIAS = env.int("BACKUP_ALERTA_DIAS", default=0)
# Tamanho máximo do banco no plano contratado (0: sem limite; vale o espaço livre do disco dos arquivos).
BANCO_LIMITE_MB = env.int("BANCO_LIMITE_MB", default=0)
DISCO_MINIMO_MB = env.int("DISCO_MINIMO_MB", default=1024)

# Log do servidor no terminal (no Render, na aba "Logs"), sem e-mails, matrículas, tokens nem links de
# senha: apps/ops/logs.py troca esses trechos, inclusive nos erros.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "sem_dados_pessoais": {
            "()": "apps.ops.logs.FormatadorSemDadosPessoais",
            "format": "{asctime} {levelname} {name}: {message}",
            "style": "{",
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "sem_dados_pessoais"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
    "loggers": {
        # O Django cria estes dois com saída própria; aqui eles passam a usar a mesma, com as trocas.
        "django": {"handlers": [], "level": "INFO", "propagate": True},
        "django.server": {"handlers": [], "level": "INFO", "propagate": True},
        "axes.apps": {"level": "WARNING"},  # só anuncia a versão a cada comando
    },
}
