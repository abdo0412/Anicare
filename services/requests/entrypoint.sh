#!/bin/sh
set -e
python manage.py migrate --noinput
python manage.py seed_demo
python register.py
exec gunicorn config.wsgi:application --bind 0.0.0.0:${SERVICE_PORT:-8000} --workers 2
