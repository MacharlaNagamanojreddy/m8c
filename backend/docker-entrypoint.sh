#!/bin/sh
# Apply database migrations, then hand over to the server command.
set -e
alembic upgrade head
exec "$@"
