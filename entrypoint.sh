#!/bin/sh

# Exit immediately if a command exits with a non-zero status
set -e

echo "Waiting for database..."
# PostgreSQL should be healthy before starting since we have container health checks,
# but running migrations immediately is safe.

echo "Running migrations..."
python manage.py makemigrations --noinput
python manage.py migrate --noinput

echo "Seeding initial data..."
python manage.py seed_data

echo "Starting Daphne ASGI server..."
exec daphne -b 0.0.0.0 -p 8000 taskboard.asgi:application
