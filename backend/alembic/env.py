import asyncio
import os
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

import app.models  # noqa: F401  (side-effect: registers models with Base.metadata)
from alembic import context  # type: ignore[attr-defined, unused-ignore]

# Import the app's Base and models so autogenerate sees all tables.
# Importing `app.models` triggers the package __init__ which imports every model.
from app.config import settings
from app.database import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Override sqlalchemy.url from app settings so we don't duplicate the URL in alembic.ini.
# Use async_database_url so deprecated postgres:// is normalised to
# postgresql+asyncpg:// (SQLAlchemy 2.0 drops the bare postgres dialect, and
# Fly Postgres' DATABASE_URL secret is set with the legacy scheme).
# ALEMBIC_DATABASE_URL wins when set: it lets the drift-check test (and any
# operator running alembic against a proxied database) target a specific URL
# without monkeypatching the already-imported settings singleton.
# set_main_option reads %(name)s as interpolation, so each % in the URL (as in
# a percent-encoded password) goes in doubled and comes back out single.
_url_override = os.environ.get("ALEMBIC_DATABASE_URL")
if _url_override:
    config.set_main_option("sqlalchemy.url", _url_override.replace("%", "%%"))
elif settings.async_database_url:
    config.set_main_option("sqlalchemy.url", settings.async_database_url.replace("%", "%%"))

# Configure logging from the ini file. disable_existing_loggers=False keeps
# the loggers created before this file runs enabled: scripts/migrate.py's
# own logger and the app's module loggers, which the release command
# imports before it calls alembic.
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Target metadata for autogenerate support
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        # A failed migration's traceback leaves no bound values in the deploy log.
        hide_parameters=True,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
