"""trpii — Turkish PII detection and pseudonymization for LLM pipelines."""

from trpii.detect.rules.tckn import is_valid_tckn
from trpii.types import Span

__all__ = ["Span", "is_valid_tckn"]
__version__ = "0.0.1"
