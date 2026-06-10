"""
Utility modules for PhD Shortlist Builder
"""

from .logger import setup_logger, get_logger, LoggerMixin
from .cache import CacheHelper, InMemoryCache, CacheStats, cached_api_call
from .embeddings import EmbeddingGenerator, cosine_similarity, normalize_embedding
from .faiss_index import FAISSIndex, SimilarityMatcher

__all__ = [
    # Logger
    'setup_logger',
    'get_logger',
    'LoggerMixin',
    # Cache
    'CacheHelper',
    'InMemoryCache',
    'CacheStats',
    'cached_api_call',
    # Embeddings
    'EmbeddingGenerator',
    'cosine_similarity',
    'normalize_embedding',
    # FAISS
    'FAISSIndex',
    'SimilarityMatcher',
]
