"""
Embedding utilities for PhD Shortlist Builder
Handles text embeddings generation using sentence-transformers
"""

import logging
import numpy as np
from typing import List, Union, Optional
from sentence_transformers import SentenceTransformer

from .cache import InMemoryCache

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generates and manages text embeddings using sentence-transformers
    """

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        cache_embeddings: bool = True,
        device: Optional[str] = None
    ):
        """
        Initialize embedding generator

        Args:
            model_name: HuggingFace model name
            cache_embeddings: Whether to cache embeddings in memory
            device: Device to use ('cpu', 'cuda', or None for auto)
        """
        self.model_name = model_name
        self.model = None
        self.dimension = None
        self.cache_embeddings = cache_embeddings
        self.device = device

        # In-memory cache for embeddings
        if cache_embeddings:
            self.cache = InMemoryCache(max_size=10000)
        else:
            self.cache = None

        # Load model
        self._load_model()

    def _load_model(self):
        """Load the sentence transformer model"""
        try:
            logger.info(f"Loading embedding model: {self.model_name}")
            self.model = SentenceTransformer(self.model_name, device=self.device)
            self.dimension = self.model.get_sentence_embedding_dimension()
            logger.info(f"Model loaded successfully. Embedding dimension: {self.dimension}")

        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise

    def encode(
        self,
        texts: Union[str, List[str]],
        batch_size: int = 32,
        normalize: bool = True,
        show_progress: bool = False
    ) -> np.ndarray:
        """
        Generate embeddings for text(s)

        Args:
            texts: Single text string or list of texts
            batch_size: Batch size for encoding
            normalize: Whether to normalize embeddings to unit length
            show_progress: Show progress bar for large batches

        Returns:
            numpy array of embeddings (shape: [N, dimension])
        """
        # Handle single text
        is_single = isinstance(texts, str)
        if is_single:
            texts = [texts]

        # Check cache
        if self.cache_embeddings and self.cache:
            cached_embeddings = []
            uncached_texts = []
            uncached_indices = []

            for i, text in enumerate(texts):
                cached = self.cache.get(text)
                if cached is not None:
                    cached_embeddings.append((i, cached))
                else:
                    uncached_texts.append(text)
                    uncached_indices.append(i)

            # If all cached, return immediately
            if not uncached_texts:
                embeddings = np.array([emb for _, emb in sorted(cached_embeddings)])
                return embeddings[0] if is_single else embeddings

        else:
            uncached_texts = texts
            uncached_indices = list(range(len(texts)))
            cached_embeddings = []

        # Generate embeddings for uncached texts
        if uncached_texts:
            try:
                new_embeddings = self.model.encode(
                    uncached_texts,
                    batch_size=batch_size,
                    normalize_embeddings=normalize,
                    show_progress_bar=show_progress
                )

                # Cache new embeddings
                if self.cache_embeddings and self.cache:
                    for text, embedding in zip(uncached_texts, new_embeddings):
                        self.cache.set(text, embedding)

            except Exception as e:
                logger.error(f"Failed to generate embeddings: {e}")
                raise

        # Combine cached and new embeddings in correct order
        all_embeddings = [(i, emb) for i, emb in cached_embeddings]
        all_embeddings.extend([(i, emb) for i, emb in zip(uncached_indices, new_embeddings)])
        all_embeddings.sort(key=lambda x: x[0])

        embeddings = np.array([emb for _, emb in all_embeddings])

        return embeddings[0] if is_single else embeddings

    def encode_researcher_profile(self, researcher: dict) -> np.ndarray:
        """
        Generate embedding for a researcher profile

        Args:
            researcher: Researcher dictionary with name, research_areas, papers, etc.

        Returns:
            Embedding vector
        """
        # Construct text representation
        text_parts = []

        # Name
        if researcher.get('name'):
            text_parts.append(researcher['name'])

        # Research areas
        if researcher.get('research_areas'):
            areas = researcher['research_areas']
            if isinstance(areas, list):
                text_parts.append(' '.join(areas))
            else:
                text_parts.append(str(areas))

        # Institution
        if researcher.get('institution'):
            text_parts.append(researcher['institution'])

        # Paper titles (if available)
        if researcher.get('papers'):
            papers = researcher['papers']
            if isinstance(papers, list):
                for paper in papers[:5]:  # Top 5 papers
                    if isinstance(paper, dict) and paper.get('title'):
                        text_parts.append(paper['title'])

        # Combine all parts
        text = '. '.join(text_parts)

        return self.encode(text, normalize=True)

    def encode_student_profile(self, profile: dict) -> np.ndarray:
        """
        Generate embedding for a student profile

        Args:
            profile: Student profile dictionary

        Returns:
            Embedding vector
        """
        text_parts = []

        # Research interests
        if profile.get('research_interests'):
            interests = profile['research_interests']
            if isinstance(interests, list):
                text_parts.extend(interests)
            else:
                text_parts.append(str(interests))

        # Education background
        if profile.get('education'):
            education = profile['education']
            if isinstance(education, list):
                for edu in education:
                    if isinstance(edu, dict):
                        if edu.get('thesis_title'):
                            text_parts.append(edu['thesis_title'])
                        if edu.get('major'):
                            text_parts.append(edu['major'])

        # Skills
        if profile.get('skills'):
            skills = profile['skills']
            if isinstance(skills, list):
                text_parts.extend(skills)

        # Projects
        if profile.get('projects'):
            projects = profile['projects']
            if isinstance(projects, list):
                for proj in projects:
                    if isinstance(proj, dict) and proj.get('description'):
                        text_parts.append(proj['description'])
                    elif isinstance(proj, str):
                        text_parts.append(proj)

        # Publications
        if profile.get('publications'):
            pubs = profile['publications']
            if isinstance(pubs, list):
                for pub in pubs:
                    if isinstance(pub, dict) and pub.get('title'):
                        text_parts.append(pub['title'])

        # Intro call summary
        if profile.get('intro_call_summary'):
            text_parts.append(profile['intro_call_summary'])

        # Combine all parts
        text = '. '.join(text_parts)

        return self.encode(text, normalize=True)

    def compute_similarity(
        self,
        embedding1: np.ndarray,
        embedding2: np.ndarray,
        metric: str = "cosine"
    ) -> float:
        """
        Compute similarity between two embeddings

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector
            metric: Similarity metric ('cosine' or 'euclidean')

        Returns:
            Similarity score (higher = more similar for cosine)
        """
        if metric == "cosine":
            # Cosine similarity
            similarity = np.dot(embedding1, embedding2) / (
                np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
            )
            return float(similarity)

        elif metric == "euclidean":
            # Euclidean distance (lower = more similar)
            distance = np.linalg.norm(embedding1 - embedding2)
            return float(distance)

        else:
            raise ValueError(f"Unknown metric: {metric}")

    def batch_similarity(
        self,
        query_embedding: np.ndarray,
        candidate_embeddings: np.ndarray,
        metric: str = "cosine"
    ) -> np.ndarray:
        """
        Compute similarity between query and multiple candidates

        Args:
            query_embedding: Query embedding (1D array)
            candidate_embeddings: Candidate embeddings (2D array: [N, dimension])
            metric: Similarity metric

        Returns:
            Similarity scores (1D array of length N)
        """
        if metric == "cosine":
            # Batch cosine similarity
            similarities = np.dot(candidate_embeddings, query_embedding)
            return similarities

        elif metric == "euclidean":
            # Batch euclidean distance
            distances = np.linalg.norm(candidate_embeddings - query_embedding, axis=1)
            return distances

        else:
            raise ValueError(f"Unknown metric: {metric}")

    def get_cache_stats(self) -> Optional[dict]:
        """Get cache statistics"""
        if self.cache:
            return {
                'size': self.cache.size(),
                'max_size': self.cache.max_size
            }
        return None

    def clear_cache(self):
        """Clear embedding cache"""
        if self.cache:
            self.cache.clear()
            logger.info("Embedding cache cleared")


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Compute cosine similarity between two vectors

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity score
    """
    return float(np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2)))


def normalize_embedding(embedding: np.ndarray) -> np.ndarray:
    """
    Normalize embedding to unit length

    Args:
        embedding: Embedding vector

    Returns:
        Normalized embedding
    """
    norm = np.linalg.norm(embedding)
    if norm == 0:
        return embedding
    return embedding / norm


if __name__ == "__main__":
    # Test embedding generator
    print("Testing EmbeddingGenerator...")

    generator = EmbeddingGenerator()

    # Test single text
    text = "Machine learning for medical image analysis"
    embedding = generator.encode(text)
    print(f"Single text embedding shape: {embedding.shape}")
    print(f"Embedding dimension: {generator.dimension}")

    # Test batch encoding
    texts = [
        "Deep learning for computer vision",
        "Natural language processing with transformers",
        "Reinforcement learning for robotics"
    ]
    embeddings = generator.encode(texts)
    print(f"Batch embeddings shape: {embeddings.shape}")

    # Test similarity
    similarity = generator.compute_similarity(embeddings[0], embeddings[1])
    print(f"Similarity between first two: {similarity:.4f}")

    # Test researcher profile encoding
    researcher = {
        'name': 'Dr. Jane Smith',
        'research_areas': ['Machine Learning', 'Computer Vision'],
        'institution': 'MIT'
    }
    researcher_emb = generator.encode_researcher_profile(researcher)
    print(f"Researcher embedding shape: {researcher_emb.shape}")

    # Test cache stats
    cache_stats = generator.get_cache_stats()
    print(f"Cache stats: {cache_stats}")

    print("\nEmbedding utilities test complete!")
