
"""
PhD Shortlist Builder - Main Orchestrator
Ties all pipeline stages together
"""

import os
import sys
import json
import yaml
import logging
import asyncio
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from utils.logger import setup_logger
from utils.embeddings import EmbeddingGenerator
from db.sqlite_db import SQLiteDB
from apis.semantic_scholar import SemanticScholarAPI
from apis.openalex import OpenAlexAPI
from apis.bedrock_client import BedrockClient
from profile_analyzer import ProfileAnalyzer
from candidate_discoverer import CandidateDiscoverer
from evidence_collector import EvidenceCollector
from validator import CandidateValidator
from semantic_matcher import SemanticMatcher
from output_generator import OutputGenerator

# Load environment variables
load_dotenv()


class ShortlistBuilder:
    """Main orchestrator for PhD shortlist generation"""

    def __init__(self, config_path: str = "config.yaml"):
        """Initialize builder with configuration"""
        # Load config
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        # Setup logging
        log_level = os.getenv("LOG_LEVEL", self.config.get("logging", {}).get("level", "INFO"))

        # Configure root logger for all modules
        logging.root.setLevel(getattr(logging, log_level.upper(), logging.INFO))

        self.logger = setup_logger(level=log_level, log_file="logs/shortlist_builder.log")
        self.logger.info("Initializing PhD Shortlist Builder")

        # Initialize database
        db_path = os.getenv("DATABASE_PATH", self.config["database"]["path"])
        self.db = SQLiteDB(db_path)

        # Initialize API clients
        self._init_api_clients()

        # Initialize embedding generator
        embedding_config = self.config["embeddings"]
        self.embedding_gen = EmbeddingGenerator(
            model_name=embedding_config["model"],
            cache_embeddings=True
        )

        # Initialize pipeline stages
        self._init_pipeline_stages()

        self.logger.info("Initialization complete")

    def _init_api_clients(self):
        """Initialize all API clients"""
        # Semantic Scholar
        ss_api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
        ss_config = self.config["apis"]["semantic_scholar"]
        self.ss_api = SemanticScholarAPI(
            api_key=ss_api_key,
            base_url=ss_config["base_url"],
            rate_limit_per_5min=ss_config["rate_limit_per_5min"],
            timeout=ss_config["timeout"]
        )

        # OpenAlex
        oa_email = os.getenv("OPENALEX_EMAIL")
        oa_config = self.config["apis"]["openalex"]
        self.oa_api = OpenAlexAPI(
            email=oa_email,
            base_url=oa_config["base_url"],
            rate_limit_per_second=oa_config["rate_limit_per_second"],
            timeout=oa_config["timeout"]
        )

        # AWS Bedrock
        aws_config = self.config["aws"]
        self.bedrock = BedrockClient(
            region=os.getenv("AWS_REGION", aws_config["region"]),
            model_id=os.getenv("AWS_BEDROCK_MODEL_ID", aws_config["model_id"]),
            max_tokens=aws_config["max_tokens"],
            temperature=aws_config["temperature"]
        )

        self.logger.info("API clients initialized")

    def _init_pipeline_stages(self):
        """Initialize all pipeline stages"""
        # Stage 1: Profile Analyzer
        self.profile_analyzer = ProfileAnalyzer(self.bedrock)

        # Stage 2: Candidate Discoverer
        discovery_config = self.config["discovery"]
        self.discoverer = CandidateDiscoverer(
            self.ss_api,
            self.oa_api,
            self.db,
            max_candidates_per_query=discovery_config["max_candidates_per_query"],
            max_total=discovery_config["max_total_candidates"]
        )

        # Stage 3: Evidence Collector
        self.evidence_collector = EvidenceCollector(
            self.ss_api,
            self.oa_api,
            self.db
        )

        # Stage 4: Validator
        self.validator = CandidateValidator(
            self.bedrock,
            self.db,
            self.config
        )

        # Stage 5: Semantic Matcher
        self.matcher = SemanticMatcher(
            self.embedding_gen,
            self.bedrock,
            self.config
        )

        # Stage 6: Output Generator
        self.output_generator = OutputGenerator(self.db, self.config)

        self.logger.info("Pipeline stages initialized")

    async def build_shortlist(self, student_profile: Dict) -> Dict:
        """
        Build complete shortlist for student

        Args:
            student_profile: Student profile dictionary

        Returns:
            Complete shortlist JSON
        """
        student_id = student_profile.get("student_id", "unknown")
        self.logger.info(f"=" * 60)
        self.logger.info(f"Building shortlist for student: {student_id}")
        self.logger.info(f"=" * 60)

        # Stage 1: Analyze Profile
        self.logger.info("STAGE 1: Analyzing profile...")
        validation = self.profile_analyzer.validate_profile(student_profile)
        if not validation["valid"]:
            raise ValueError(f"Invalid profile: {validation['errors']}")

        analysis = self.profile_analyzer.analyze(student_profile)
        queries = analysis["queries"]
        constraints = analysis["constraints"]

        self.logger.info(f"Extracted {len(queries)} research queries")
        self.logger.info(f"Target countries: {constraints['target_countries']}")

        # Stage 2: Discover Candidates
        self.logger.info("STAGE 2: Discovering candidates...")
        candidates = await self.discoverer.discover(queries, constraints)
        self.logger.info(f"Discovered {len(candidates)} candidates")

        if len(candidates) == 0:
            self.logger.warning("No candidates found!")
            return self._empty_shortlist(student_id)

        # Apply country filter
        candidates = self.discoverer.filter_by_country(
            candidates,
            constraints["target_countries"]
        )
        self.logger.info(f"After country filter: {len(candidates)} candidates")

        # Deduplicate
        candidates = self.discoverer.deduplicate(candidates)
        self.logger.info(f"After deduplication: {len(candidates)} candidates")

        # Stage 3: Collect Evidence
        self.logger.info("STAGE 3: Collecting evidence...")
        evidence = await self.evidence_collector.collect(candidates, paper_limit=10)
        self.logger.info(f"Collected evidence for {len(evidence)} candidates")

        # Stage 4: Validate
        self.logger.info("STAGE 4: Validating candidates...")
        validated = self.validator.validate(candidates, evidence, student_profile)
        self.logger.info(f"Validated: {len(validated)} candidates passed")

        if len(validated) == 0:
            self.logger.warning("No candidates passed validation!")
            return self._empty_shortlist(student_id)

        # Stage 5: Match & Rank
        self.logger.info("STAGE 5: Matching and ranking...")
        matching_config = self.config["matching"]
        matches = self.matcher.match_and_rank(
            student_profile,
            validated,
            evidence,
            top_k=matching_config["top_k_candidates"]
        )

        # Limit to final count
        final_count = matching_config["final_output_count"]
        matches = matches[:final_count]
        self.logger.info(f"Final matches: {len(matches)}")

        # Stage 6: Generate Output
        self.logger.info("STAGE 6: Generating output...")
        shortlist = self.output_generator.generate(
            student_profile,
            matches,
            evidence
        )

        self.logger.info("=" * 60)
        self.logger.info(f"Shortlist complete: {len(matches)} matches")
        self.logger.info("=" * 60)

        return shortlist

    def _empty_shortlist(self, student_id: str) -> Dict:
        """Generate empty shortlist"""
        from datetime import datetime
        return {
            "student_id": student_id,
            "generated_at": datetime.now().isoformat(),
            "total_matches": 0,
            "matches": [],
            "error": "No candidates found or passed validation"
        }

    def run(self, input_file: str, output_file: str = None):
        """
        Run shortlist builder on input file

        Args:
            input_file: Path to student profile JSON
            output_file: Optional output path (auto-generated if not provided)
        """
        # Load student profile
        self.logger.info(f"Loading profile from: {input_file}")
        with open(input_file, 'r', encoding='utf-8') as f:
            student_profile = json.load(f)

        # Build shortlist
        shortlist = asyncio.run(self.build_shortlist(student_profile))

        # Determine output path
        if output_file is None:
            student_id = student_profile.get("student_id", "unknown")
            output_file = f"sample_output/{student_id}.json"

        # Save output
        self.output_generator.save_to_file(shortlist, output_file)

        # Print summary
        print(f"\n{'=' * 60}")
        print(f"Shortlist Generation Complete!")
        print(f"{'=' * 60}")
        print(f"Student ID: {shortlist['student_id']}")
        print(f"Total Matches: {shortlist['total_matches']}")
        print(f"Output: {output_file}")
        print(f"{'=' * 60}\n")

        return shortlist


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="PhD Shortlist Builder")
    parser.add_argument(
        "input",
        help="Path to student profile JSON file"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output file path (default: sample_output/<student_id>.json)",
        default=None
    )
    parser.add_argument(
        "-c", "--config",
        help="Config file path (default: config.yaml)",
        default="config.yaml"
    )

    args = parser.parse_args()

    try:
        # Initialize builder
        builder = ShortlistBuilder(config_path=args.config)

        # Run
        builder.run(args.input, args.output)

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
