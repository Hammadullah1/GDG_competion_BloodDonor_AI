from functools import lru_cache
from google.cloud import firestore
from app.config import get_settings


@lru_cache
def get_db() -> firestore.Client:
    settings = get_settings()
    if settings.gcp_project_id:
        return firestore.Client(project=settings.gcp_project_id)
    return firestore.Client()
