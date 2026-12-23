# Imagem do SUAP V2 para o Render (plano grátis). Detalhes em docs/implantacao/render.md.
# Mesma versão de Python do ambiente local e da CI.
FROM python:3.12.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings.render \
    TESSERACT_CMD=/usr/bin/tesseract

# Tesseract com o idioma português, para os boletins escaneados (OCR).
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Só as dependências de execução (as de desenvolvimento, como o Playwright, ficam de fora).
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Arquivos estáticos (CSS, JS, ícones) servidos pelo próprio Django com o WhiteNoise. As variáveis
# abaixo existem só para o collectstatic carregar as configurações; não são usadas pelo serviço.
RUN DJANGO_SECRET_KEY=somente-para-o-collectstatic \
    DATABASE_URL=postgres://ninguem@localhost/nenhum \
    python manage.py collectstatic --noinput

# O serviço não roda como root.
RUN useradd --create-home --uid 10001 suap && chmod +x deploy/iniciar.sh
USER suap

EXPOSE 10000
CMD ["deploy/iniciar.sh"]
