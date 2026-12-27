from alembic import context
from sqlalchemy import create_engine

from invoice_desk.config import get_settings
from invoice_desk.models import Base


def run() -> None:
    # Tests pass their own database here.
    url = context.config.attributes.get("database_url") or get_settings().database_url
    with create_engine(url).connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


run()
