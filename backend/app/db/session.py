from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings


# 创建数据库连接 URL
database_url = URL.create(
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


# 创建数据库引擎
engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_recycle=3600
)


# 创建 Session 工厂
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False
)


# 数据库依赖注入
def get_db():

    db: Session = SessionLocal()

    try:
        yield db

    finally:
        db.close()