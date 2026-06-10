"""
Profile Analyzer
Stage 1: Extracts research queries and constraints from student profile
"""

import logging
from typing import Dict, List, Any
from apis.bedrock_client import BedrockClient

logger = logging.getLogger(__name__)


class ProfileAnalyzer:
    """
    Analyzes student profile to extract:
    - Research area queries for searching
    - Hard constraints (country, intake)
    - Key skills and background
    """

    def __init__(self, bedrock_client: BedrockClient):
        """
        Initialize profile analyzer

        Args:
            bedrock_client: Bedrock client for LLM analysis
        """
        self.bedrock = bedrock_client

    def analyze(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze student profile and extract structured information

        Args:
            profile: Student profile dictionary

        Returns:
            Dictionary with queries, constraints, and analysis
        """
        logger.info(f"Analyzing profile for student: {profile.get('student_id', 'unknown')}")

        # Extract queries using LLM
        queries = self._extract_queries(profile)

        # Extract hard constraints
        constraints = self._extract_constraints(profile)

        # Extract key background info
        background = self._extract_background(profile)

        analysis = {
            "student_id": profile.get("student_id"),
            "queries": queries,
            "constraints": constraints,
            "background": background
        }

        logger.info(f"Extracted {len(queries)} research queries")
        logger.info(f"Target countries: {constraints.get('target_countries')}")

        return analysis

    def _extract_queries(self, profile: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Extract search queries from profile using LLM

        Args:
            profile: Student profile

        Returns:
            List of query dictionaries
        """
        try:
            queries = self.bedrock.extract_research_queries(profile)

            # If LLM fails, use fallback
            if not queries:
                logger.warning("LLM query extraction failed, using fallback")
                queries = self._fallback_queries(profile)

            return queries

        except Exception as e:
            logger.error(f"Query extraction failed: {e}")
            return self._fallback_queries(profile)

    def _fallback_queries(self, profile: Dict[str, Any]) -> List[Dict[str, str]]:
        """
        Fallback query extraction without LLM

        Args:
            profile: Student profile

        Returns:
            List of basic queries
        """
        queries = []

        # Use research interests directly
        research_interests = profile.get("research_interests", [])

        for interest in research_interests[:5]:  # Top 5
            queries.append({
                "research_area": interest,
                "keywords": [interest],
                "semantic_query": interest
            })

        # If no research interests, use education background
        if not queries and profile.get("education"):
            for edu in profile["education"][:2]:
                if edu.get("major"):
                    major = edu["major"]
                    queries.append({
                        "research_area": major,
                        "keywords": [major],
                        "semantic_query": major
                    })

        # Default fallback
        if not queries:
            queries.append({
                "research_area": "General Research",
                "keywords": ["research"],
                "semantic_query": "research"
            })

        return queries

    def _extract_constraints(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract hard constraints from profile

        Args:
            profile: Student profile

        Returns:
            Constraints dictionary
        """
        constraints = {}

        # Target countries (HARD CONSTRAINT)
        target_countries = profile.get("target_countries", [])
        if isinstance(target_countries, str):
            target_countries = [target_countries]
        constraints["target_countries"] = target_countries

        # Target intake
        target_intake = profile.get("target_intake", {})
        if isinstance(target_intake, str):
            # Parse string like "Fall 2027"
            parts = target_intake.split()
            target_intake = {
                "semester": parts[0] if len(parts) > 0 else None,
                "year": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
            }
        constraints["target_intake"] = target_intake

        # Funding requirement
        constraints["needs_funding"] = profile.get("needs_funding", True)

        # Visa sponsorship
        constraints["needs_sponsorship"] = profile.get("needs_sponsorship", True)

        return constraints

    def _extract_background(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract key background information

        Args:
            profile: Student profile

        Returns:
            Background summary
        """
        background = {}

        # Education
        education = profile.get("education", [])
        if education:
            latest_edu = education[0] if isinstance(education, list) else education
            background["highest_degree"] = latest_edu.get("degree")
            background["institution"] = latest_edu.get("institution")
            background["major"] = latest_edu.get("major")
            background["gpa"] = latest_edu.get("gpa")

        # Skills
        background["skills"] = profile.get("skills", [])

        # Publications
        publications = profile.get("publications", [])
        background["publication_count"] = len(publications) if isinstance(publications, list) else 0

        # Research experience
        background["has_research_experience"] = (
            background["publication_count"] > 0 or
            len(profile.get("projects", [])) > 0
        )

        # Key interests
        background["research_interests"] = profile.get("research_interests", [])

        return background

    def validate_profile(self, profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate that profile has required fields

        Args:
            profile: Student profile

        Returns:
            Validation result with 'valid' (bool) and 'errors' (list)
        """
        errors = []

        # Required fields
        required = ["student_id", "research_interests", "target_countries"]

        for field in required:
            if field not in profile or not profile[field]:
                errors.append(f"Missing required field: {field}")

        # Validate research interests
        research_interests = profile.get("research_interests", [])
        if isinstance(research_interests, list) and len(research_interests) == 0:
            errors.append("No research interests provided")

        # Validate target countries
        target_countries = profile.get("target_countries", [])
        if isinstance(target_countries, str):
            target_countries = [target_countries]
        if not target_countries:
            errors.append("No target countries specified")

        result = {
            "valid": len(errors) == 0,
            "errors": errors
        }

        if not result["valid"]:
            logger.warning(f"Profile validation failed: {errors}")

        return result


if __name__ == "__main__":
    # Test profile analyzer
    print("Testing ProfileAnalyzer...")

    # Mock Bedrock client
    class MockBedrock:
        def extract_research_queries(self, profile):
            return [
                {
                    "research_area": "Machine Learning",
                    "keywords": ["deep learning", "neural networks"],
                    "semantic_query": "machine learning deep learning"
                }
            ]

    analyzer = ProfileAnalyzer(MockBedrock())

    # Test profile
    profile = {
        "student_id": "test_001",
        "research_interests": ["Machine Learning", "Computer Vision"],
        "target_countries": ["USA", "UK"],
        "target_intake": "Fall 2027",
        "education": [
            {
                "degree": "Masters",
                "institution": "Test University",
                "major": "Computer Science",
                "gpa": 3.8
            }
        ],
        "skills": ["Python", "PyTorch", "TensorFlow"],
        "publications": [{"title": "Test Paper"}],
        "projects": []
    }

    # Validate
    validation = analyzer.validate_profile(profile)
    print(f"Profile valid: {validation['valid']}")

    # Analyze
    analysis = analyzer.analyze(profile)
    print(f"Queries: {len(analysis['queries'])}")
    print(f"Constraints: {analysis['constraints']}")
    print(f"Background: {analysis['background']}")

    print("\nProfileAnalyzer test complete!")
