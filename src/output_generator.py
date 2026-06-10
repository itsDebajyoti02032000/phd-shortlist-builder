"""
Output Generator
Stage 6: Formats final JSON output with schema
"""

import logging
import json
from datetime import datetime
from typing import Dict, List, Any, Tuple

logger = logging.getLogger(__name__)


class OutputGenerator:
    """Generates final shortlist JSON output"""

    def __init__(self, db, config: Dict):
        self.db = db
        self.config = config

    def generate(
        self,
        student_profile: Dict,
        matches: List[Tuple[Dict, float, str]],
        evidence: Dict
    ) -> Dict[str, Any]:
        """Generate final shortlist JSON"""
        student_id = student_profile.get("student_id", "unknown")
        logger.info(f"Generating output for student: {student_id}")

        shortlist = {
            "student_id": student_id,
            "generated_at": datetime.now().isoformat(),
            "total_matches": len(matches),
            "matches": []
        }

        for rank, (candidate, score, why_match) in enumerate(matches, 1):
            candidate_id = candidate.get("id")
            papers = evidence.get(candidate_id, {}).get("papers", [])[:3]  # Top 3

            match_entry = {
                "rank": rank,
                "supervisor": {
                    "name": candidate.get("name"),
                    "institution": candidate.get("institution"),
                    "country": candidate.get("country"),
                    "email": candidate.get("email"),
                    "research_focus": candidate.get("research_areas", []),
                    "profile_url": self._generate_profile_url(candidate),
                    "h_index": candidate.get("h_index"),
                    "citation_count": candidate.get("citation_count")
                },
                "evidence": {
                    "papers": [
                        {
                            "title": p.get("title"),
                            "year": p.get("year"),
                            "citations": p.get("citations"),
                            "url": p.get("url")
                        }
                        for p in papers
                    ],
                    "grants": []
                },
                "match": {
                    "why_match": why_match,
                    "score": round(score, 3),
                    "tier": self._assign_tier(rank, score)
                }
            }

            shortlist["matches"].append(match_entry)

            # Store in database
            self.db.insert_match({
                "student_id": student_id,
                "researcher_id": candidate_id,
                "match_score": score,
                "why_match": why_match,
                "tier": match_entry["match"]["tier"],
                "rank": rank,
                "evidence_paper_ids": [p.get("id") for p in papers],
                "evidence_grant_ids": []
            })

        logger.info(f"Generated shortlist with {len(matches)} matches")
        return shortlist

    def _generate_profile_url(self, candidate: Dict) -> str:
        """Generate profile URL based on source"""
        source = candidate.get("source")
        candidate_id = candidate.get("id")

        if source == "semantic_scholar":
            return f"https://www.semanticscholar.org/author/{candidate_id}"
        elif source == "openalex":
            return f"https://openalex.org/{candidate_id}"
        else:
            return ""

    def _assign_tier(self, rank: int, score: float) -> str:
        """Assign reach/target/safety tier"""
        if rank <= 10 or score >= 0.8:
            return "reach"
        elif rank <= 30 or score >= 0.6:
            return "target"
        else:
            return "safety"

    def save_to_file(self, shortlist: Dict, output_path: str):
        """Save shortlist to JSON file"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(shortlist, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved shortlist to {output_path}")


if __name__ == "__main__":
    print("OutputGenerator module created")
