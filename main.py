"""Compatibility entrypoint: ``uvicorn main:app`` (implementation lives in ``ias``)."""
from ias.main import app

__all__ = ["app"]
