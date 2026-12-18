from logging.config import fileConfig
from app.models.chunk import Chunk
from alembic import context
from app.models.user import User
from app.models.api_key import APIKey
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from app.models.conversation import Conversation
from app.models.message import Message
from app.core.config import settings

from app.db.base import Base

from app.models.user import User

from app.models.knowledge_base import KnowledgeBase

from app.models.document import Document


config = context.config

if config.config_file_name is not None:

    fileConfig(config.config_file_name)


target_metadata = Base.metadata


def get_database_url():

    from sqlalchemy.engine import URL

    return URL.create(
        drivername="mysql+pymysql",
        username=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        database=settings.MYSQL_DATABASE,
        query={
            "charset": "utf8mb4"
        }
    )


def run_migrations_offline():

    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={
            "paramstyle": "named"
        },
        compare_type=True
    )

    with context.begin_transaction():

        context.run_migrations()


def run_migrations_online():

    connectable = create_engine(
        get_database_url(),
        poolclass=NullPool
    )

    with connectable.connect() as connection:

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True
        )

        with context.begin_transaction():

            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():

    run_migrations_offline()

else:

    run_migrations_online()