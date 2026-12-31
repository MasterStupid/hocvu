"""Explicit backend selection; a cloud outage must never create local-only data."""
import os
from contextlib import nullcontext


def storage_backend():
    value = os.environ.get("HV_STORAGE_BACKEND", "local").strip().lower()
    if value not in {"local", "postgres", "replit"}:
        raise ValueError("HV_STORAGE_BACKEND phải là local, postgres hoặc replit.")
    if value == "local" and os.environ.get("REPLIT_DEPLOYMENT") == "1":
        raise RuntimeError("Bản publish yêu cầu HV_STORAGE_BACKEND=postgres hoặc replit để tránh mất dữ liệu.")
    return value


def is_durable_backend() -> bool:
    return storage_backend() in {"postgres", "replit"}


def blob_storage():
    backend = storage_backend()
    if backend == "postgres":
        from .blob_storage import PostgresBlobStorage
        return PostgresBlobStorage()
    from .blob_storage import BlobStorage
    return BlobStorage()


def document_repository(root):
    if is_durable_backend():
        from .persistent_documents import PersistentDocumentRepository
        return PersistentDocumentRepository(root, blobs=blob_storage())
    from .documents import DocumentRepository
    return DocumentRepository(root)


def session_store(path):
    if is_durable_backend():
        from .postgres_session import PostgresSessionStore
        return PostgresSessionStore()
    from .session import SessionStore
    return SessionStore(path)


def writing(repository):
    return repository.writing() if getattr(repository, "durable", False) else nullcontext()
