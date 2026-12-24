"""Mock-only transport exports for read-only adapter tests."""

from core.read_only_http import HttpResponse, MockReadOnlyTransport

__all__ = ["HttpResponse", "MockReadOnlyTransport"]
