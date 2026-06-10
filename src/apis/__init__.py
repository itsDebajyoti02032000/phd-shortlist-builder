"""
API clients for external data sources
"""

from .semantic_scholar import SemanticScholarAPI
from .openalex import OpenAlexAPI
from .arxiv import ArXivAPI
from .bedrock_client import BedrockClient

__all__ = [
    'SemanticScholarAPI',
    'OpenAlexAPI',
    'ArXivAPI',
    'BedrockClient',
]
