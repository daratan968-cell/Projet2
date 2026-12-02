from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_db
from app.llm import get_llm_client
from app.schemas.health import HealthRead

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthRead)
def health(db: Session = Depends(get_db)) -> HealthRead:
    """Проверить состояние API, базы данных и локального сервиса LLM."""
    try:
        db.execute(text("SELECT 1"))
        db_status = "up"
    except (SQLAlchemyError, OSError):
        db_status = "down"

    llm_status = get_llm_client().status()

    return HealthRead(
        status="ok",
        environment=settings.environment,
        services={
            "database": db_status,
            "llm": llm_status,
        },
    )
