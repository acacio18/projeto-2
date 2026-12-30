"""Configurações do servidor de testes no Render (plano grátis). Guia em docs/implantacao/render.md.

Herda as de produção e acrescenta o que o Render exige:
- o endereço público vem de RENDER_EXTERNAL_HOSTNAME e RENDER_EXTERNAL_URL, que o Render define;
- o HTTPS termina no proxy do Render, que avisa pelo cabeçalho X-Forwarded-Proto;
- os arquivos estáticos saem pelo WhiteNoise (não há outro servidor web na frente);
- o disco é apagado a cada reinício, então PDFs e fotos ficam no banco (apps/ops/armazenamento.py);
- as portas de SMTP são bloqueadas, então o e-mail sai por um Apps Script (apps/ops/email_apps_script.py);
- há só 512 MB de memória: a fila usa um processo.
"""

from .base import Q_CLUSTER, env
from .prod import *  # noqa: F403
from .prod import ALLOWED_HOSTS, MIDDLEWARE

HOST_DO_RENDER = env("RENDER_EXTERNAL_HOSTNAME", default="")
if HOST_DO_RENDER:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, HOST_DO_RENDER]
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# No Render o site só existe em HTTPS (o domínio onrender.com já está na lista de pré-carga do HSTS): 1 ano.
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=31536000)

ENDERECO_PUBLICO = env("DJANGO_ENDERECO_PUBLICO", default=env("RENDER_EXTERNAL_URL", default="")).rstrip("/")

# Toda requisição ao Render passa pela Cloudflare, que escreve neste cabeçalho o IP de quem acessa (e
# apaga o que vier de fora). O endereço da conexão é o de uma máquina interna do Render.
CABECALHO_DO_IP = "HTTP_CF_CONNECTING_IP"

MIDDLEWARE = [
    *MIDDLEWARE[:2],  # SecurityMiddleware e CabecalhosDeSeguranca: valem também para os arquivos estáticos
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[2:],
]
WHITENOISE_ALLOW_ALL_ORIGINS = False  # nenhum outro site precisa ler o CSS, o JS ou as fontes daqui

STORAGES = {
    "default": {"BACKEND": "apps.ops.armazenamento.ArmazenamentoNoBanco"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

EMAIL_BACKEND = env("DJANGO_EMAIL_BACKEND", default="apps.ops.email_apps_script.EmailPeloAppsScript")

TESSERACT_CMD = env("TESSERACT_CMD", default="/usr/bin/tesseract")

# O banco gratuito (Neon) desliga sozinho quando fica sem uso; conexões reaproveitadas por pouco tempo,
# conferidas antes do uso.
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DJANGO_CONN_MAX_AGE", default=60)  # noqa: F405
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True  # noqa: F405

Q_CLUSTER = {**Q_CLUSTER, "workers": env.int("FILA_PROCESSOS", default=1)}

# Limite do plano grátis do Neon e vigia do backup, que roda fora do servidor (docs/implantacao/operacao.md).
BANCO_LIMITE_MB = env.int("BANCO_LIMITE_MB", default=512)
BACKUP_ALERTA_DIAS = env.int("BACKUP_ALERTA_DIAS", default=3)
