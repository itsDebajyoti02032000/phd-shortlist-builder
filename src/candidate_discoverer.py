"""
Candidate Discoverer
Stage 2: Finds potential PhD supervisors via APIs
"""

import logging
import asyncio
from typing import Dict, List, Any, Set
from apis.semantic_scholar import SemanticScholarAPI
from apis.openalex import OpenAlexAPI
from db.sqlite_db import SQLiteDB

logger = logging.getLogger(__name__)


class CandidateDiscoverer:
    """
    Discovers candidate researchers from multiple sources
    Uses async calls for parallel fetching
    """

    def __init__(
        self,
        semantic_scholar: SemanticScholarAPI,
        openalex: OpenAlexAPI,
        db: SQLiteDB,
        max_candidates_per_query: int = 50,
        max_total: int = 500
    ):
        """
        Initialize candidate discoverer

        Args:
            semantic_scholar: Semantic Scholar API client
            openalex: OpenAlex API client
            db: Database for caching
            max_candidates_per_query: Max results per query
            max_total: Max total candidates
        """
        self.ss = semantic_scholar
        self.openalex = openalex
        self.db = db
        self.max_per_query = max_candidates_per_query
        self.max_total = max_total

    async def discover(
        self,
        queries: List[Dict[str, str]],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Discover candidates from all sources

        Args:
            queries: Research area queries
            constraints: Hard constraints (countries, etc.)

        Returns:
            List of candidate researchers
        """
        logger.info(f"Discovering candidates for {len(queries)} queries")
        print(f"\n[DEBUG] Queries received:")
        for i, q in enumerate(queries, 1):
            print(f"  {i}. {q}")
        print()

        # Collect candidates from all sources
        all_candidates = []

        # Process queries in parallel
        tasks = []
        for query in queries:
            tasks.append(self._search_query(query, constraints))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Combine results
        seen_ids = set()
        for result in results:
            if isinstance(result, list):
                for candidate in result:
                    candidate_id = candidate.get("id")
                    if candidate_id and candidate_id not in seen_ids:
                        seen_ids.add(candidate_id)
                        all_candidates.append(candidate)

                        # Stop if we hit max
                        if len(all_candidates) >= self.max_total:
                            break

            if len(all_candidates) >= self.max_total:
                break

        logger.info(f"Discovered {len(all_candidates)} unique candidates")

        # Store in database
        for candidate in all_candidates:
            self.db.insert_researcher(candidate)

        return all_candidates

    async def _search_query(
        self,
        query: Dict[str, str],
        constraints: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Search for candidates for a single query

        Args:
            query: Query dictionary
            constraints: Constraints

        Returns:
            List of candidates
        """
        research_area = query.get("research_area", "")
        # Use research_area (shorter) instead of semantic_query (too long/specific)
        # Semantic Scholar author search works better with concise keywords
        search_query = research_area

        logger.info(f"Searching: {research_area} with query: '{search_query}'")
        print(f"\n[DEBUG] Searching Semantic Scholar for: '{search_query}'")

        candidates = []

        # Search Semantic Scholar - NEW APPROACH: Search papers by topic, extract authors
        try:
            logger.info(f"Calling Semantic Scholar API (papers) with query: '{search_query}'")

            # Search for papers on this topic
            papers = await asyncio.to_thread(
                self.ss.search_papers,
                search_query,
                year="2020-2024",  # Recent papers
                limit=min(self.max_per_query, 30)
            )

            logger.info(f"Semantic Scholar returned {len(papers)} papers")
            print(f"[DEBUG] Semantic Scholar returned {len(papers)} papers for '{search_query}'")

            # Extract unique authors from papers
            seen_author_ids = set()
            for paper in papers:
                if not paper.get('authors'):
                    continue

                # Get top authors (first 3 from each paper)
                for author in paper['authors'][:3]:
                    author_id = author.get('authorId')
                    if not author_id or author_id in seen_author_ids:
                        continue

                    seen_author_ids.add(author_id)

                    # Fetch full author details
                    try:
                        author_details = await asyncio.to_thread(
                            self.ss.get_author,
                            author_id
                        )
                        if author_details:
                            researcher = self.ss.parse_author_to_researcher(author_details)
                            researcher["query_source"] = research_area
                            candidates.append(researcher)
                            logger.debug(f"Added researcher: {researcher.get('name')}")

                            # Stop if we have enough candidates
                            if len(candidates) >= self.max_per_query:
                                break
                    except:
                        pass  # Skip if author fetch fails

                if len(candidates) >= self.max_per_query:
                    break

        except Exception as e:
            logger.error(f"Semantic Scholar search failed: {e}")
            import traceback
            logger.error(traceback.format_exc())

        # Search OpenAlex (with country filter)
        target_countries = constraints.get("target_countries", [])
        if target_countries:
            try:
                # Convert country names to codes if needed
                country_codes = self._convert_country_names_to_codes(target_countries)
                logger.info(f"Calling OpenAlex API with query: '{search_query}', countries: {country_codes}")

                oa_results = await asyncio.to_thread(
                    self.openalex.search_authors,
                    search_query,
                    filters={"last_known_institutions.country_code": "|".join(country_codes)},
                    per_page=min(self.max_per_query, 25)
                )

                logger.info(f"OpenAlex returned {len(oa_results)} results")

                for author in oa_results:
                    researcher = self.openalex.parse_author_to_researcher(author)
                    researcher["query_source"] = research_area
                    candidates.append(researcher)
                    logger.debug(f"Added researcher from OpenAlex: {researcher.get('name')}")

            except Exception as e:
                logger.error(f"OpenAlex search failed: {e}")
                import traceback
                logger.error(traceback.format_exc())

        logger.info(f"Found {len(candidates)} candidates for '{research_area}'")

        return candidates

    def _convert_country_names_to_codes(self, country_names: List[str]) -> List[str]:
        """
        Convert country names to ISO codes

        Args:
            country_names: List of country names

        Returns:
            List of ISO country codes
        """
        # Common mappings
        mapping = {
            "USA": "US",
            "United States": "US",
            "UK": "GB",
            "United Kingdom": "GB",
            "England": "GB",
            "Canada": "CA",
            "Australia": "AU",
            "Germany": "DE",
            "France": "FR",
            "Netherlands": "NL",
            "Switzerland": "CH",
            "Sweden": "SE",
            "Denmark": "DK",
            "Norway": "NO",
            "Finland": "FI",
            "Belgium": "BE",
            "Austria": "AT",
            "Ireland": "IE",
            "New Zealand": "NZ",
            "Singapore": "SG",
            "Japan": "JP",
            "South Korea": "KR",
            "China": "CN",
            "India": "IN"
        }

        codes = []
        for name in country_names:
            # Check if already a code (2 letters)
            if len(name) == 2:
                codes.append(name.upper())
            elif name in mapping:
                codes.append(mapping[name])
            else:
                # Try to match partial
                name_lower = name.lower()
                for full_name, code in mapping.items():
                    if name_lower in full_name.lower():
                        codes.append(code)
                        break

        # Remove duplicates
        return list(set(codes)) if codes else ["US"]  # Default to US

    def filter_by_country(
        self,
        candidates: List[Dict[str, Any]],
        target_countries: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Hard filter candidates by country

        Args:
            candidates: List of candidates
            target_countries: Allowed countries

        Returns:
            Filtered candidates
        """
        if not target_countries:
            return candidates

        # Get country codes
        target_codes = set(self._convert_country_names_to_codes(target_countries))

        # Also accept full country names
        target_names = set(c.lower() for c in target_countries)

        filtered = []
        for candidate in candidates:
            country = candidate.get("country")
            if country:
                # Check code or name
                if country.upper() in target_codes or country.lower() in target_names:
                    filtered.append(candidate)
            else:
                # If no country info, keep for now (will be filtered later)
                filtered.append(candidate)

        logger.info(f"Country filter: {len(candidates)} → {len(filtered)} candidates")

        return filtered

    def deduplicate(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicate candidates (same person from different sources)

        Args:
            candidates: List of candidates

        Returns:
            Deduplicated list
        """
        seen = {}
        deduplicated = []

        for candidate in candidates:
            # Use name + institution as key
            name = candidate.get("name") or ""
            institution = candidate.get("institution") or ""
            name = name.lower().strip()
            institution = institution.lower().strip()
            key = f"{name}|{institution}"

            if key not in seen:
                seen[key] = candidate
                deduplicated.append(candidate)
            else:
                # Merge data from both sources
                existing = seen[key]

                # Prefer data from source with more info
                if candidate.get("h_index") and not existing.get("h_index"):
                    existing["h_index"] = candidate["h_index"]

                if candidate.get("country") and not existing.get("country"):
                    existing["country"] = candidate["country"]

                if candidate.get("research_areas") and not existing.get("research_areas"):
                    existing["research_areas"] = candidate["research_areas"]

        logger.info(f"Deduplication: {len(candidates)} → {len(deduplicated)} candidates")

        return deduplicated


def run_async_discovery(discoverer, queries, constraints):
    """
    Helper to run async discovery in sync context

    Args:
        discoverer: CandidateDiscoverer instance
        queries: Research queries
        constraints: Constraints

    Returns:
        List of candidates
    """
    return asyncio.run(discoverer.discover(queries, constraints))


if __name__ == "__main__":
    # Test candidate discoverer
    print("Testing CandidateDiscoverer...")

    # Mock APIs and DB
    class MockSS:
        def search_authors(self, query, limit=10):
            return [
                {
                    "authorId": "123",
                    "name": "Dr. Test Researcher",
                    "affiliations": ["Test University"],
                    "hIndex": 25,
                    "paperCount": 50,
                    "citationCount": 1500
                }
            ]

        def parse_author_to_researcher(self, author):
            return {
                "id": author["authorId"],
                "source": "semantic_scholar",
                "name": author["name"],
                "institution": author["affiliations"][0] if author.get("affiliations") else None,
                "h_index": author.get("hIndex")
            }

    class MockOA:
        def search_authors(self, query, filters=None, per_page=25):
            return []

        def parse_author_to_researcher(self, author):
            return {}

    class MockDB:
        def insert_researcher(self, researcher):
            pass

    discoverer = CandidateDiscoverer(MockSS(), MockOA(), MockDB())

    queries = [
        {"research_area": "Machine Learning", "semantic_query": "machine learning"}
    ]

    constraints = {"target_countries": ["USA", "UK"]}

    # Run discovery
    candidates = run_async_discovery(discoverer, queries, constraints)

    print(f"Found {len(candidates)} candidates")
    if candidates:
        print(f"First candidate: {candidates[0]['name']}")

    print("\nCandidateDiscoverer test complete!")
