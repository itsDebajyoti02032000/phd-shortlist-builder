"""
Semantic Matcher
Stage 5: FAISS-based matching and ranking + LLM why_match generation
"""

import logging
from typing import Dict, List, Any, Tuple
from utils.embeddings import EmbeddingGenerator
from utils.faiss_index import FAISSIndex
from apis.bedrock_client import BedrockClient

logger = logging.getLogger(__name__)


class SemanticMatcher:
    """Matches and ranks candidates using embeddings + FAISS"""

    def __init__(self, embedding_gen: EmbeddingGenerator, bedrock: BedrockClient, config: Dict):
        self.embedder = embedding_gen
        self.bedrock = bedrock
        self.config = config
        self.faiss_index = None

    def match_and_rank(
        self,
        student_profile: Dict,
        candidates: List[Dict],
        evidence: Dict,
        top_k: int = 100
    ) -> List[Tuple[Dict, float, str]]:
        """Match, rank, and generate explanations"""
        logger.info(f"Matching {len(candidates)} candidates")

        # Build FAISS index
        self._build_index(candidates)

        # Generate student embedding
        student_emb = self.embedder.encode_student_profile(student_profile)

        # Search FAISS
        result_ids, distances = self.faiss_index.search(student_emb, k=min(top_k, len(candidates)))

        # Convert to candidates with scores
        matches = []
        for candidate_id, distance in zip(result_ids, distances):
            candidate = self._find_candidate_by_id(candidates, candidate_id)
            if candidate:
                # Convert distance to similarity score
                similarity = self._distance_to_similarity(distance)
                matches.append((candidate, similarity))

        # Generate why_match (batch)
        logger.info(f"Generating why_match for top {len(matches[:50])} matches")
        why_matches = self._generate_why_matches(student_profile, matches[:50], evidence)

        # Combine
        final_matches = []
        for i, (candidate, similarity) in enumerate(matches[:50]):
            why_match = why_matches[i] if i < len(why_matches) else "Research interests align."
            final_matches.append((candidate, similarity, why_match))

        logger.info(f"Matched and ranked {len(final_matches)} candidates")
        return final_matches

    def _build_index(self, candidates: List[Dict]):
        """Build FAISS index from candidates"""
        embeddings = []
        ids = []

        for candidate in candidates:
            try:
                emb = self.embedder.encode_researcher_profile(candidate)
                embeddings.append(emb)
                ids.append(candidate["id"])
            except Exception as e:
                logger.error(f"Embedding failed for {candidate.get('name')}: {e}")

        if embeddings:
            import numpy as np
            embeddings_array = np.array(embeddings, dtype=np.float32)

            self.faiss_index = FAISSIndex(dimension=self.embedder.dimension)
            self.faiss_index.add(embeddings_array, ids)

            logger.info(f"Built FAISS index with {len(ids)} candidates")

    def _find_candidate_by_id(self, candidates: List[Dict], candidate_id: str) -> Dict:
        """Find candidate by ID"""
        for c in candidates:
            if c.get("id") == candidate_id:
                return c
        return None

    def _distance_to_similarity(self, distance: float) -> float:
        """Convert L2 distance to similarity score (0-1)"""
        import numpy as np
        return float(np.exp(-distance / 100))  # Normalize

    def _generate_why_matches(self, student_profile: Dict, matches: List[Tuple], evidence: Dict) -> List[str]:
        """Generate why_match explanations using LLM"""
        try:
            # Prepare data for batch generation
            batch_data = []
            for candidate, _ in matches[:10]:  # Batch of 10
                papers = evidence.get(candidate["id"], {}).get("papers", [])
                batch_data.append((candidate, papers))

            explanations = self.bedrock.batch_generate_why_match(student_profile, batch_data)

            # Generate remaining individually
            for candidate, _ in matches[10:]:
                papers = evidence.get(candidate["id"], {}).get("papers", [])
                why_match = self.bedrock.generate_why_match(student_profile, candidate, papers)
                explanations.append(why_match)

            return explanations

        except Exception as e:
            logger.error(f"Why_match generation failed: {e}")
            return ["Research interests align." for _ in matches]


if __name__ == "__main__":
    print("SemanticMatcher module created")
