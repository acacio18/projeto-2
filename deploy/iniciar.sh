#!/bin/sh
# Início do serviço no Render (ver docs/implantacao/render.md).
# 1. aplica as migrações; 2. prepara o primeiro administrador (só enquanto não houver um com senha);
# 3. sobe a fila de leitura dos boletins em segundo plano (reinicia se cair);
# 4. sobe o site na porta que o Render indica ($PORT).
set -e

python manage.py migrate --noinput
python manage.py preparar_admin || true

(
  while true; do
    python manage.py qcluster || true
    echo "A fila parou; reiniciando em 5 s."
    sleep 5
  done
) &

# O Render recebe o HTTPS e repassa ao contêiner; só o proxy dele alcança esta porta, por isso o
# endereço do cliente e o esquema (https) vêm dos cabeçalhos X-Forwarded-* desse proxy.
# Maior envio aceito: o lote de boletins (100 MB) com folga; o padrão do Waitress é 1 GB.
exec waitress-serve \
  --listen="0.0.0.0:${PORT:-10000}" \
  --threads="${SERVIDOR_THREADS:-4}" \
  --trusted-proxy='*' \
  --trusted-proxy-count=1 \
  --trusted-proxy-headers='x-forwarded-for x-forwarded-proto' \
  --clear-untrusted-proxy-headers \
  --max-request-body-size="${SERVIDOR_ENVIO_MAXIMO_BYTES:-115343360}" \
  config.wsgi:application
