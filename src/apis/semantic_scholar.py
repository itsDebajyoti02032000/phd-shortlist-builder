"""
Semantic Scholar API Client
Fetches researcher profiles, papers, and citations
"""

import logging
import time
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class SemanticScholarAPI:
    """
    Client for Semantic Scholar API
    API Docs: https://api.semanticscholar.org/api-docs/
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://api.semanticscholar.org/graph/v1",
        rate_limit_per_5min: int = 100,
        timeout: int = 30
    ):
        """
        Initialize Semantic Scholar API client

        Args:
            api_key: Optional API key for higher rate limits
            base_url: API base URL
            rate_limit_per_5min: Rate limit (1 req/sec = 300/5min)
            timeout: Request timeout in seconds
        """
        self.api_key = api_key
        self.base_url = base_url
        self.rate_limit = rate_limit_per_5min
        self.timeout = timeout

        # Request tracking for rate limiting (1 req/sec)
        self.last_request_time = 0
        self.min_interval = 1.0  # 1 second between requests

        # Headers
        self.headers = {
            "Accept": "application/json"
        }
        if api_key:
            self.headers["x-api-key"] = api_key

    def _check_rate_limit(self):
        """Check and enforce rate limiting - 1 request per second"""
        now = time.time()
        elapsed = now - self.last_request_time

        if elapsed < self.min_interval:
            sleep_time = self.min_interval - elapsed
            logger.debug(f"Rate limiting: sleeping for {sleep_time:.2f}s")
            time.sleep(sleep_time)

        self.last_request_time = time.time()

    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Make API request with rate limiting and error handling

        Args:
            endpoint: API endpoint
            params: Query parameters

        Returns:
            Response JSON or None on error
        """
        self._check_rate_limit()

        url = f"{self.base_url}/{endpoint}"

        try:
            logger.debug(f"Making request to: {url} with params: {params}")
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )

            logger.debug(f"Response status: {response.status_code}")

            if response.status_code == 200:
                return response.json()

            elif response.status_code == 404:
                logger.warning(f"Not found: {endpoint}")
                return None

            elif response.status_code == 429:
                logger.error("Rate limit exceeded")
                time.sleep(60)  # Wait 1 minute
                return self._make_request(endpoint, params)  # Retry

            else:
                logger.error(f"API error {response.status_code}: {response.text[:500]}")
                return None

        except requests.exceptions.Timeout:
            logger.error(f"Request timeout for {endpoint}")
            return None

        except Exception as e:
            logger.error(f"Request failed for {url}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None

    # ==========================================
    # AUTHOR / RESEARCHER METHODS
    # ==========================================

    def search_authors(
        self,
        query: str,
        fields: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for authors by name or keywords

        Args:
            query: Search query (name, keywords)
            fields: Fields to return
            limit: Maximum results (max 1000)

        Returns:
            List of author dictionaries
        """
        if fields is None:
            fields = [
                "authorId", "name", "affiliations", "homepage",
                "paperCount", "citationCount", "hIndex"
            ]

        params = {
            "query": query,
            "fields": ",".join(fields),
            "limit": min(limit, 1000)
        }

        logger.info(f"Searching authors with query: '{query}', limit: {limit}")
        response = self._make_request("author/search", params)

        if response and "data" in response:
            logger.info(f"Found {len(response['data'])} authors for query '{query}'")
            return response["data"]
        elif response:
            logger.warning(f"Response received but no 'data' field: {response}")
        else:
            logger.warning(f"No response from Semantic Scholar for query: '{query}'")

        return []

    def get_author(
        self,
        author_id: str,
        fields: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get author details by ID

        Args:
            author_id: Semantic Scholar author ID
            fields: Fields to return

        Returns:
            Author dictionary or None
        """
        if fields is None:
            fields = [
                "authorId", "name", "affiliations",
                "homepage", "paperCount", "citationCount", "hIndex"
            ]

        params = {
            "fields": ",".join(fields)
        }

        logger.debug(f"Fetching author: {author_id}")
        response = self._make_request(f"author/{author_id}", params)

        return response

    def get_author_papers(
        self,
        author_id: str,
        fields: Optional[List[str]] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get papers by author

        Args:
            author_id: Author ID
            fields: Paper fields to return
            limit: Maximum results (max 1000)
            offset: Pagination offset

        Returns:
            List of paper dictionaries
        """
        if fields is None:
            fields = [
                "paperId", "title", "abstract", "year", "venue",
                "citationCount", "influentialCitationCount",
                "authors", "url", "externalIds"
            ]

        params = {
            "fields": ",".join(fields),
            "limit": min(limit, 1000),
            "offset": offset
        }

        logger.debug(f"Fetching papers for author: {author_id}")
        response = self._make_request(f"author/{author_id}/papers", params)

        if response and "data" in response:
            logger.info(f"Found {len(response['data'])} papers")
            return response["data"]

        return []

    # ==========================================
    # PAPER METHODS
    # ==========================================

    def search_papers(
        self,
        query: str,
        fields: Optional[List[str]] = None,
        year: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for papers

        Args:
            query: Search query
            fields: Fields to return
            year: Year filter (e.g., "2020-2024")
            limit: Maximum results

        Returns:
            List of paper dictionaries
        """
        if fields is None:
            fields = [
                "paperId", "title", "abstract", "year", "venue",
                "citationCount", "authors", "url"
            ]

        params = {
            "query": query,
            "fields": ",".join(fields),
            "limit": min(limit, 100)
        }

        if year:
            params["year"] = year

        logger.info(f"Searching papers: {query}")
        response = self._make_request("paper/search", params)

        if response and "data" in response:
            logger.info(f"Found {len(response['data'])} papers")
            return response["data"]

        return []

    def get_paper(
        self,
        paper_id: str,
        fields: Optional[List[str]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get paper details by ID

        Args:
            paper_id: Paper ID
            fields: Fields to return

        Returns:
            Paper dictionary or None
        """
        if fields is None:
            fields = [
                "paperId", "title", "abstract", "year", "venue",
                "citationCount", "authors", "url", "externalIds"
            ]

        params = {
            "fields": ",".join(fields)
        }

        logger.debug(f"Fetching paper: {paper_id}")
        response = self._make_request(f"paper/{paper_id}", params)

        return response

    # ==========================================
    # HELPER METHODS
    # ==========================================

    def parse_author_to_researcher(self, author: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert Semantic Scholar author to our researcher format

        Args:
            author: Author data from API

        Returns:
            Researcher dictionary for our database
        """
        # Extract affiliation (take first one if multiple)
        affiliation = None
        if author.get("affiliations"):
            affiliation = author["affiliations"][0] if isinstance(author["affiliations"], list) else author["affiliations"]

        researcher = {
            "id": author.get("authorId"),
            "source": "semantic_scholar",
            "name": author.get("name"),
            "institution": affiliation,
            "country": None,  # Not available in API
            "email": None,  # Not available in API
            "h_index": author.get("hIndex"),
            "paper_count": author.get("paperCount"),
            "citation_count": author.get("citationCount"),
            "last_publication_year": None,  # Need to fetch papers
            "research_areas": [],  # Need to infer from papers
            "orcid": None,
            "google_scholar_id": None,
            "homepage_url": author.get("homepage")
        }

        return researcher

    def parse_paper(self, paper: Dict[str, Any], researcher_id: str) -> Dict[str, Any]:
        """
        Convert Semantic Scholar paper to our format

        Args:
            paper: Paper data from API
            researcher_id: Associated researcher ID

        Returns:
            Paper dictionary for our database
        """
        # Determine author position
        author_position = 0
        if paper.get("authors"):
            for i, author in enumerate(paper["authors"]):
                if author.get("authorId") == researcher_id:
                    if i == 0:
                        author_position = 1  # First author
                    elif i == len(paper["authors"]) - 1:
                        author_position = -1  # Last author
                    break

        # Extract DOI
        doi = None
        if paper.get("externalIds"):
            doi = paper["externalIds"].get("DOI")

        parsed_paper = {
            "id": paper.get("paperId"),
            "researcher_id": researcher_id,
            "title": paper.get("title"),
            "abstract": paper.get("abstract"),
            "year": paper.get("year"),
            "venue": paper.get("venue"),
            "citations": paper.get("citationCount", 0),
            "influential_citations": paper.get("influentialCitationCount", 0),
            "url": paper.get("url"),
            "pdf_url": None,  # Not always available
            "doi": doi,
            "author_position": author_position,
            "is_corresponding_author": False  # Not available in API
        }

        return parsed_paper

    def get_researcher_with_papers(
        self,
        author_id: str,
        paper_limit: int = 10,
        recent_years: int = 5
    ) -> Optional[Dict[str, Any]]:
        """
        Get complete researcher profile with papers

        Args:
            author_id: Author ID
            paper_limit: Max papers to fetch
            recent_years: Only papers from last N years

        Returns:
            Complete researcher profile with papers
        """
        # Get author details
        author = self.get_author(author_id)
        if not author:
            return None

        # Convert to researcher format
        researcher = self.parse_author_to_researcher(author)

        # Get papers
        papers = self.get_author_papers(author_id, limit=paper_limit)

        # Filter recent papers
        current_year = datetime.now().year
        cutoff_year = current_year - recent_years

        recent_papers = [
            self.parse_paper(p, author_id)
            for p in papers
            if p.get("year") and p["year"] >= cutoff_year
        ]

        # Update last publication year
        if recent_papers:
            researcher["last_publication_year"] = max(
                p["year"] for p in recent_papers if p.get("year")
            )

        # Infer research areas from paper venues/titles (simple heuristic)
        venues = [p.get("venue") for p in papers if p.get("venue")]
        researcher["research_areas"] = list(set(venues[:5]))  # Top 5 unique venues

        researcher["papers"] = recent_papers

        return researcher


if __name__ == "__main__":
    # Test Semantic Scholar API
    print("Testing Semantic Scholar API...")

    api = SemanticScholarAPI()

    # Test author search
    print("\nSearching for 'Geoffrey Hinton'...")
    results = api.search_authors("Geoffrey Hinton", limit=3)
    print(f"Found {len(results)} results")

    if results:
        author = results[0]
        print(f"Name: {author.get('name')}")
        print(f"H-Index: {author.get('hIndex')}")
        print(f"Papers: {author.get('paperCount')}")

        # Get papers
        author_id = author.get("authorId")
        if author_id:
            print(f"\nFetching papers for {author.get('name')}...")
            papers = api.get_author_papers(author_id, limit=5)
            print(f"Retrieved {len(papers)} papers")

            if papers:
                print(f"Latest paper: {papers[0].get('title')}")

    print("\nSemantic Scholar API test complete!")
