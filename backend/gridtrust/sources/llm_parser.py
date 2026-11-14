"""Re-export of RomanianDocParser for backwards compatibility."""

from gridtrust.sources.llm.parser import (
    DEFAULT_MODEL,
    SYSTEM_PROMPT_RO,
    ParsedDocResult,
    RomanianDocParser,
    compute_cache_key,
)

__all__ = [
    "DEFAULT_MODEL",
    "SYSTEM_PROMPT_RO",
    "ParsedDocResult",
    "RomanianDocParser",
    "compute_cache_key",
]
