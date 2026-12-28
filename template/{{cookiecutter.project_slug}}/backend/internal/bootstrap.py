"""Startup/shutdown hooks passed to lich_core.create_app()."""
from lich_core import Container
{%- if cookiecutter.use_structured_logging == 'yes' %}
from pkg.logger.setup import setup_logging, get_logger
{%- endif %}


async def startup(container: Container) -> None:
    {%- if cookiecutter.use_structured_logging == 'yes' %}
    setup_logging()
    get_logger(__name__).info("Starting {{ cookiecutter.project_name }} API")
    {%- endif %}
    from internal.adapters.db.connection import init_db
    await init_db()
    {%- if cookiecutter.use_redis == 'yes' %}
    from internal.adapters.cache.redis_cache import init_redis
    await init_redis()
    {%- endif %}


async def shutdown(container: Container) -> None:
    {%- if cookiecutter.use_redis == 'yes' %}
    from internal.adapters.cache.redis_cache import close_redis
    await close_redis()
    {%- endif %}
    {%- if cookiecutter.database == 'mongodb' %}
    from internal.adapters.db.connection import close_db
    await close_db()
    {%- endif %}
