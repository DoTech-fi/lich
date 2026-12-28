"""lich-core — Lich runtime library.

Public API is re-exported here; anything not exported from this module
is private and may change without a deprecation period (see VERSIONING.md).
"""

__version__ = "0.1.0"

from lich_core.errors import AppException, AuthenticationError, AuthorizationError, ConflictError, ExternalServiceError, LichConfigError, NotFoundError, RateLimitError, ValidationError

from lich_core.entities import BaseEntity

from lich_core.ports import CacheRepository, Repository

from lich_core.config import LichSettings

from lich_core.container import Container

from lich_core.app import MiddlewareConfig, create_app

__all__ = ['__version__', 'AppException', 'AuthenticationError', 'AuthorizationError', 'ConflictError', 'ExternalServiceError', 'LichConfigError', 'NotFoundError', 'RateLimitError', 'ValidationError', 'BaseEntity', 'CacheRepository', 'Repository', 'LichSettings', 'Container', 'MiddlewareConfig', 'create_app']
