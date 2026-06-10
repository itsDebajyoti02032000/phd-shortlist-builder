"""
Evidence Collector
Stage 3: Fetches papers and grants for each candidate
"""

import logging
import asyncio
from typing import Dict, List, Any
from apis.semantic_scholar import SemanticScholarAPI
from apis.openalex import OpenAlexAPI
from db.sqlite_db import SQLiteDB

logger = logging.getLogger(__name__)


class EvidenceCollector:
    """Collects papers and grants as evidence"""

    def __init__(self, semantic_scholar: SemanticScholarAPI, openalex: OpenAlexAPI, db: SQLiteDB):
        self.ss = semantic_scholar
        self.openalex = openalex
        self.db = db

    async def collect(self, candidates: List[Dict[str, Any]], paper_limit: int = 10) -> Dict[str, Dict]:
        """Collect evidence for all candidates"""
        logger.info(f"Collecting evidence for {len(candidates)} candidates")

        tasks = []
        for candidate in candidates:
            tasks.append(self._collect_for_candidate(candidate, paper_limit))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        evidence = {}
        for i, result in enumerate(results):
            if isinstance(result, dict):
                candidate_id = candidates[i].get("id")
                evidence[candidate_id] = result

        logger.info(f"Collected evidence for {len(evidence)} candidates")
        return evidence

    async def _collect_for_candidate(self, candidate: Dict, limit: int) -> Dict:
        """Collect papers for one candidate"""
        candidate_id = candidate.get("id")
        source = candidate.get("source")

        papers = []

        try:
            if source == "semantic_scholar":
                papers = await asyncio.to_thread(
                    self.ss.get_author_papers, candidate_id, limit=limit
                )
            elif source == "openalex":
                papers = await asyncio.to_thread(
                    self.openalex.get_author_works, candidate_id, per_page=limit
                )

            # Parse and store
            parsed_papers = []
            for paper in papers:
                if source == "semantic_scholar":
                    parsed = self.ss.parse_paper(paper, candidate_id)
                else:
                    parsed = self.openalex.parse_work_to_paper(paper, candidate_id)

                self.db.insert_paper(parsed)
                parsed_papers.append(parsed)

            return {"papers": parsed_papers, "grants": []}

        except Exception as e:
            logger.error(f"Evidence collection failed for {candidate_id}: {e}")
            return {"papers": [], "grants": []}


def run_async_collection(collector, candidates, limit=10):
    """Helper to run async collection"""
    return asyncio.run(collector.collect(candidates, limit))
