FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BMS_DATA=/tmp/bms
WORKDIR /srv/_bms
COPY _bms/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 bms
COPY _bms/portal ./portal
COPY _bms/config.py _bms/manage.py _bms/workspace_settings.py _bms/wsgi.py ./
COPY index.html community.css community.js logo.png symbol.png baseco-*.jpg baseco-singing.gif hyeyoung-lee.jpg /srv/
RUN python -c "import config; config.STATIC_ROOT=config.BASE/'staticfiles'; import manage" collectstatic --noinput
ENV DJANGO_SETTINGS_MODULE=workspace_settings
USER bms
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 2 --threads 2 --timeout 60 wsgi:application"]
