"""
Validator
Stage 4: Validates candidates (career stage, domain fit, name disambiguation)
"""

import logging
from typing import Dict, List, Any
from datetime import datetime
from apis.bedrock_client import BedrockClient
from db.sqlite_db import SQLiteDB

logger = logging.getLogger(__name__)


class CandidateValidator:
    """Validates candidates to filter out mismatches"""

    def __init__(self, bedrock: BedrockClient, db: SQLiteDB, config: Dict):
        self.bedrock = bedrock
        self.db = db
        self.config = config

    def validate(self, candidates: List[Dict], evidence: Dict, student_profile: Dict) -> List[Dict]:
        """Run all validation checks"""
        logger.info(f"Validating {len(candidates)} candidates")

        validated = []
        for candidate in candidates:
            candidate_id = candidate.get("id")
            papers = evidence.get(candidate_id, {}).get("papers", [])

            # Run checks
            if not self._check_career_stage(candidate, papers):
                continue

            if not self._check_country(candidate, student_profile):
                continue

            if not self._check_domain_fit(candidate, papers, student_profile):
                continue

            validated.append(candidate)

        logger.info(f"Validation complete: {len(validated)}/{len(candidates)} passed")
        return validated

    def _check_career_stage(self, candidate: Dict, papers: List[Dict]) -> bool:
        """Filter out PhD students"""
        h_index = candidate.get("h_index", 0)
        paper_count = candidate.get("paper_count", 0)
        last_year = candidate.get("last_publication_year")

        min_h = self.config.get("validation", {}).get("min_h_index", 3)
        min_papers = self.config.get("validation", {}).get("min_paper_count", 5)

        # Basic rules
        if h_index and h_index < min_h:
            self.db.log_validation(candidate["id"], "career_stage", False, f"H-index too low: {h_index}")
            return False

        if paper_count < min_papers:
            self.db.log_validation(candidate["id"], "career_stage", False, f"Too few papers: {paper_count}")
            return False

        # Check recent activity
        current_year = datetime.now().year
        max_gap = self.config.get("validation", {}).get("max_years_since_last_paper", 5)

        if last_year and (current_year - last_year) > max_gap:
            self.db.log_validation(candidate["id"], "career_stage", False, f"Inactive: last paper {last_year}")
            return False

        self.db.log_validation(candidate["id"], "career_stage", True, "Passed basic checks")
        return True

    def _check_country(self, candidate: Dict, student_profile: Dict) -> bool:
        """Hard country filter"""
        target_countries = student_profile.get("target_countries", [])
        if not target_countries:
            return True

        candidate_country = candidate.get("country")
        if not candidate_country:
            # No country info - keep for now
            return True

        # Check if matches
        for target in target_countries:
            if target.lower() in candidate_country.lower() or candidate_country.lower() in target.lower():
                return True

        self.db.log_validation(candidate["id"], "country_filter", False, f"Country {candidate_country} not in {target_countries}")
        return False

    def _check_domain_fit(self, candidate: Dict, papers: List[Dict], student_profile: Dict) -> bool:
        """Check if research domain actually matches"""
        if not papers:
            return True  # Benefit of doubt

        # Use LLM for verification (sample check, not all)
        try:
            result = self.bedrock.verify_domain_fit(student_profile, candidate, papers[:5])

            matches = result.get("matches", True)
            reasoning = result.get("reasoning", "")

            self.db.log_validation(candidate["id"], "domain_fit", matches, reasoning)

            return matches

        except Exception as e:
            logger.error(f"Domain fit check failed: {e}")
            return True  # Benefit of doubt on error


if __name__ == "__main__":
    print("Validator module created")
