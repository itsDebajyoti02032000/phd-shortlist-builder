"""
FAISS index utilities for PhD Shortlist Builder
Handles vector similarity search using FAISS
"""

import logging
import numpy as np
import faiss
from typing import List, Tuple, Optional, Dict, Any

logger = logging.getLogger(__name__)


class FAISSIndex:
    """
    FAISS index manager for efficient similarity search
    """

    def __init__(
        self,
        dimension: int = 384,
        index_type: str = "IndexFlatL2",
        metric: str = "l2"
    ):
        """
        Initialize FAISS index

        Args:
            dimension: Embedding dimension
            index_type: FAISS index type ('IndexFlatL2', 'IndexFlatIP')
            metric: Distance metric ('l2' or 'ip' for inner product)
        """
        self.dimension = dimension
        self.index_type = index_type
        self.metric = metric
        self.index = None
        self.id_map = []  # Maps FAISS index to researcher IDs

        self._create_index()

    def _create_index(self):
        """Create FAISS index"""
        try:
            if self.index_type == "IndexFlatL2":
                # L2 (Euclidean) distance
                self.index = faiss.IndexFlatL2(self.dimension)
                logger.info(f"Created FAISS IndexFlatL2 with dimension {self.dimension}")

            elif self.index_type == "IndexFlatIP":
                # Inner product (for normalized vectors, equivalent to cosine similarity)
                self.index = faiss.IndexFlatIP(self.dimension)
                logger.info(f"Created FAISS IndexFlatIP with dimension {self.dimension}")

            else:
                raise ValueError(f"Unknown index type: {self.index_type}")

        except Exception as e:
            logger.error(f"Failed to create FAISS index: {e}")
            raise

    def add(self, embeddings: np.ndarray, ids: List[str]):
        """
        Add embeddings to index

        Args:
            embeddings: Embeddings array (shape: [N, dimension])
            ids: List of IDs corresponding to each embedding
        """
        try:
            # Validate shapes
            if embeddings.shape[0] != len(ids):
                raise ValueError("Number of embeddings must match number of IDs")

            if embeddings.shape[1] != self.dimension:
                raise ValueError(
                    f"Embedding dimension {embeddings.shape[1]} "
                    f"doesn't match index dimension {self.dimension}"
                )

            # Ensure float32 type
            if embeddings.dtype != np.float32:
                embeddings = embeddings.astype(np.float32)

            # Add to index
            self.index.add(embeddings)

            # Store ID mapping
            self.id_map.extend(ids)

            logger.info(f"Added {len(ids)} embeddings to index. Total: {self.index.ntotal}")

        except Exception as e:
            logger.error(f"Failed to add embeddings to index: {e}")
            raise

    def search(
        self,
        query_embedding: np.ndarray,
        k: int = 10,
        return_distances: bool = True
    ) -> Tuple[List[str], Optional[List[float]]]:
        """
        Search for k nearest neighbors

        Args:
            query_embedding: Query embedding (shape: [dimension])
            k: Number of neighbors to return
            return_distances: Whether to return distances

        Returns:
            Tuple of (IDs, distances) or just IDs
        """
        try:
            # Ensure correct shape and type
            if query_embedding.ndim == 1:
                query_embedding = query_embedding.reshape(1, -1)

            if query_embedding.dtype != np.float32:
                query_embedding = query_embedding.astype(np.float32)

            # Limit k to index size
            k = min(k, self.index.ntotal)

            if k == 0:
                return ([], []) if return_distances else []

            # Search
            distances, indices = self.index.search(query_embedding, k)

            # Convert indices to IDs
            result_ids = [self.id_map[idx] for idx in indices[0] if idx < len(self.id_map)]

            if return_distances:
                result_distances = distances[0].tolist()
                return result_ids, result_distances
            else:
                return result_ids

        except Exception as e:
            logger.error(f"Failed to search index: {e}")
            if return_distances:
                return [], []
            else:
                return []

    def batch_search(
        self,
        query_embeddings: np.ndarray,
        k: int = 10
    ) -> List[Tuple[List[str], List[float]]]:
        """
        Search for k nearest neighbors for multiple queries

        Args:
            query_embeddings: Query embeddings (shape: [N, dimension])
            k: Number of neighbors per query

        Returns:
            List of (IDs, distances) tuples
        """
        try:
            # Ensure correct type
            if query_embeddings.dtype != np.float32:
                query_embeddings = query_embeddings.astype(np.float32)

            # Limit k to index size
            k = min(k, self.index.ntotal)

            if k == 0:
                return [([], [])] * query_embeddings.shape[0]

            # Search
            distances, indices = self.index.search(query_embeddings, k)

            # Convert indices to IDs
            results = []
            for i in range(query_embeddings.shape[0]):
                result_ids = [
                    self.id_map[idx] for idx in indices[i]
                    if idx < len(self.id_map)
                ]
                result_distances = distances[i].tolist()
                results.append((result_ids, result_distances))

            return results

        except Exception as e:
            logger.error(f"Failed to batch search index: {e}")
            return [([], [])] * query_embeddings.shape[0]

    def remove(self, ids: List[str]):
        """
        Remove embeddings by IDs (requires rebuilding index)

        Args:
            ids: List of IDs to remove
        """
        logger.warning("Removing from FAISS requires rebuilding the entire index")
        # This is not efficiently supported by FAISS IndexFlat
        # Would need to rebuild index without these IDs
        raise NotImplementedError("Remove operation not supported for IndexFlat")

    def get_size(self) -> int:
        """Get number of vectors in index"""
        return self.index.ntotal

    def reset(self):
        """Reset index (remove all vectors)"""
        self.index.reset()
        self.id_map.clear()
        logger.info("FAISS index reset")

    def save(self, filepath: str):
        """
        Save index to disk

        Args:
            filepath: Path to save index
        """
        try:
            faiss.write_index(self.index, filepath)
            logger.info(f"Saved FAISS index to {filepath}")
        except Exception as e:
            logger.error(f"Failed to save index: {e}")
            raise

    def load(self, filepath: str):
        """
        Load index from disk

        Args:
            filepath: Path to load index from
        """
        try:
            self.index = faiss.read_index(filepath)
            logger.info(f"Loaded FAISS index from {filepath}")
        except Exception as e:
            logger.error(f"Failed to load index: {e}")
            raise

    def get_stats(self) -> Dict[str, Any]:
        """Get index statistics"""
        return {
            'dimension': self.dimension,
            'index_type': self.index_type,
            'metric': self.metric,
            'total_vectors': self.index.ntotal,
            'id_map_size': len(self.id_map)
        }


class SimilarityMatcher:
    """
    High-level similarity matcher combining embeddings and FAISS
    """

    def __init__(
        self,
        embedding_generator,
        dimension: int = 384,
        index_type: str = "IndexFlatL2"
    ):
        """
        Initialize similarity matcher

        Args:
            embedding_generator: EmbeddingGenerator instance
            dimension: Embedding dimension
            index_type: FAISS index type
        """
        self.embedding_generator = embedding_generator
        self.faiss_index = FAISSIndex(dimension, index_type)
        self.researchers = {}  # researcher_id -> researcher_data

    def add_researchers(self, researchers: List[Dict[str, Any]]):
        """
        Add researchers to index

        Args:
            researchers: List of researcher dictionaries
        """
        if not researchers:
            logger.warning("No researchers to add")
            return

        logger.info(f"Adding {len(researchers)} researchers to index...")

        # Generate embeddings
        embeddings = []
        ids = []

        for researcher in researchers:
            researcher_id = researcher.get('id')
            if not researcher_id:
                logger.warning(f"Researcher missing ID: {researcher.get('name')}")
                continue

            # Generate embedding
            try:
                embedding = self.embedding_generator.encode_researcher_profile(researcher)
                embeddings.append(embedding)
                ids.append(researcher_id)

                # Store researcher data
                self.researchers[researcher_id] = researcher

            except Exception as e:
                logger.error(f"Failed to generate embedding for {researcher_id}: {e}")
                continue

        if not embeddings:
            logger.warning("No embeddings generated")
            return

        # Add to FAISS index
        embeddings_array = np.array(embeddings, dtype=np.float32)
        self.faiss_index.add(embeddings_array, ids)

        logger.info(f"Successfully added {len(ids)} researchers to index")

    def find_matches(
        self,
        student_profile: Dict[str, Any],
        top_k: int = 100
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Find top matching researchers for student profile

        Args:
            student_profile: Student profile dictionary
            top_k: Number of top matches to return

        Returns:
            List of (researcher_id, similarity_score, researcher_data) tuples
        """
        try:
            # Generate student embedding
            student_embedding = self.embedding_generator.encode_student_profile(student_profile)

            # Search FAISS index
            result_ids, distances = self.faiss_index.search(
                student_embedding,
                k=top_k,
                return_distances=True
            )

            # Convert distances to similarity scores
            # For L2: lower is better, convert to similarity
            # For IP: higher is better, already similarity
            if self.faiss_index.metric == "l2":
                # Convert L2 distance to similarity (higher is better)
                # Using exponential decay: similarity = exp(-distance)
                similarities = [np.exp(-d) for d in distances]
            else:
                # Inner product is already similarity
                similarities = distances

            # Combine results
            matches = []
            for researcher_id, similarity in zip(result_ids, similarities):
                researcher_data = self.researchers.get(researcher_id)
                if researcher_data:
                    matches.append((researcher_id, similarity, researcher_data))

            return matches

        except Exception as e:
            logger.error(f"Failed to find matches: {e}")
            return []

    def get_stats(self) -> Dict[str, Any]:
        """Get matcher statistics"""
        return {
            'total_researchers': len(self.researchers),
            'faiss_stats': self.faiss_index.get_stats(),
            'embedding_cache_stats': self.embedding_generator.get_cache_stats()
        }


if __name__ == "__main__":
    # Test FAISS index
    print("Testing FAISSIndex...")

    dimension = 384
    index = FAISSIndex(dimension=dimension)

    # Create sample embeddings
    n_vectors = 100
    embeddings = np.random.randn(n_vectors, dimension).astype(np.float32)
    ids = [f"researcher_{i}" for i in range(n_vectors)]

    # Add to index
    index.add(embeddings, ids)
    print(f"Index size: {index.get_size()}")

    # Search
    query = np.random.randn(dimension).astype(np.float32)
    result_ids, distances = index.search(query, k=5)

    print(f"Top 5 matches:")
    for rid, dist in zip(result_ids, distances):
        print(f"  {rid}: distance={dist:.4f}")

    # Get stats
    stats = index.get_stats()
    print(f"\nIndex stats: {stats}")

    print("\nFAISS utilities test complete!")
