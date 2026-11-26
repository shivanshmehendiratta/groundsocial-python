"""Groundsocial: public social and web data from 80+ platforms as JSON, for developers and AI agents."""

from ._version import __version__
from .client import AsyncGroundsocial, Endpoint, Groundsocial, Response
from .errors import GroundsocialError

__all__ = ["Groundsocial", "AsyncGroundsocial", "Endpoint", "Response", "GroundsocialError", "__version__"]
