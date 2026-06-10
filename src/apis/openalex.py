"""
OpenAlex API Client
Fetches researcher profiles, papers, and institutional data
Better for country/institution filtering than Semantic Scholar
"""

import logging
import time
import requests
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class OpenAlexAPI:
    """
    Client for OpenAlex API
    API Docs: https://docs.openalex.org/
    """

    def __init__(
        self,
        email: Optional[str] = None,
        base_url: str = "https://api.openalex.org",
        rate_limit_per_second: int = 10,
        timeout: int = 30
    ):
        """
        Initialize OpenAlex API client

        Args:
            email: Email for polite pool (gets better rate limits)
            base_url: API base URL
            rate_limit_per_second: Rate limit (10/sec with polite pool)
            timeout: Request timeout
        """
        self.email = email
        self.base_url = base_url
        self.rate_limit = rate_limit_per_second
        self.timeout = timeout

        # Request tracking
        self.last_request_time = 0

        # Headers
        self.headers = {
            "Accept": "application/json",
            "User-Agent": f"PhD-Shortlist-Builder (mailto:{email})" if email else "PhD-Shortlist-Builder"
        }

    def _rate_limit(self):
        """Enforce rate limiting"""
        if self.rate_limit > 0:
            min_interval = 1.0 / self.rate_limit
            elapsed = time.time() - self.last_request_time
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
        self.last_request_time = time.time()

    def _make_request(self, endpoint: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """
        Make API request

        Args:
            endpoint: API endpoint (e.g., 'authors')
            params: Query parameters

        Returns:
            Response JSON or None
        """
        self._rate_limit()

        url = f"{self.base_url}/{endpoint}"

        # Add mailto to params for polite pool
        if params is None:
            params = {}
        if self.email:
            params["mailto"] = self.email

        try:
            logger.debug(f"Making OpenAlex request to: {url} with params: {params}")
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout
            )

            logger.debug(f"OpenAlex response status: {response.status_code}")

            if response.status_code == 200:
                return response.json()

            elif response.status_code == 404:
                logger.warning(f"Not found: {endpoint}")
                return None

            elif response.status_code == 429:
                logger.error("OpenAlex rate limit exceeded")
                time.sleep(5)
                return self._make_request(endpoint, params)

            else:
                logger.error(f"OpenAlex API error {response.status_code}: {response.text[:500]}")
                return None

        except requests.exceptions.Timeout:
            logger.error(f"OpenAlex request timeout for {endpoint}")
            return None

        except Exception as e:
            logger.error(f"OpenAlex request failed for {url}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None

    # ==========================================
    # AUTHOR METHODS
    # ==========================================

    def search_authors(
        self,
        query: str,
        filters: Optional[Dict[str, str]] = None,
        per_page: int = 25,
        page: int = 1
    ) -> List[Dict[str, Any]]:
        """
        Search for authors

        Args:
            query: Search query
            filters: Filter dictionary (e.g., {'institutions.country_code': 'US'})
            per_page: Results per page (max 200)
            page: Page number

        Returns:
            List of author dictionaries
        """
        params = {
            "search": query,
            "per-page": min(per_page, 200),
            "page": page
        }

        # Add filters
        if filters:
            filter_str = ",".join([f"{k}:{v}" for k, v in filters.items()])
            params["filter"] = filter_str

        logger.info(f"Searching OpenAlex authors with query: '{query}', filters: {filters}")
        logger.debug(f"OpenAlex params: {params}")
        response = self._make_request("authors", params)

        if response and "results" in response:
            logger.info(f"Found {len(response['results'])} authors from OpenAlex for query '{query}'")
            return response["results"]
        elif response:
            logger.warning(f"OpenAlex response received but no 'results' field: {response.keys()}")
        else:
            logger.warning(f"No response from OpenAlex for query: '{query}'")

        return []

    def get_author(self, author_id: str) -> Optional[Dict[str, Any]]:
        """
        Get author by OpenAlex ID or ORCID

        Args:
            author_id: OpenAlex ID (e.g., 'A123456789') or ORCID

        Returns:
            Author dictionary or None
        """
        # Handle different ID formats
        if not author_id.startswith("http"):
            if author_id.startswith("A"):
                author_id = f"https://openalex.org/{author_id}"
            else:
                author_id = f"https://openalex.org/A{author_id}"

        logger.debug(f"Fetching author: {author_id}")
        response = self._make_request(author_id, {})

        return response

    def get_author_works(
        self,
        author_id: str,
        per_page: int = 25,
        sort: str = "cited_by_count:desc"
    ) -> List[Dict[str, Any]]:
        """
        Get works (papers) by author

        Args:
            author_id: Author ID
            per_page: Results per page
            sort: Sort order

        Returns:
            List of work dictionaries
        """
        params = {
            "filter": f"author.id:{author_id}",
            "per-page": min(per_page, 200),
            "sort": sort
        }

        logger.debug(f"Fetching works for author: {author_id}")
        response = self._make_request("works", params)

        if response and "results" in response:
            logger.info(f"Found {len(response['results'])} works")
            return response["results"]

        return []

    # ==========================================
    # INSTITUTION METHODS
    # ==========================================

    def get_institution(self, institution_id: str) -> Optional[Dict[str, Any]]:
        """
        Get institution details

        Args:
            institution_id: Institution ID

        Returns:
            Institution dictionary
        """
        logger.debug(f"Fetching institution: {institution_id}")
        response = self._make_request(institution_id, {})

        return response

    def search_institutions(
        self,
        query: str,
        country_code: Optional[str] = None,
        per_page: int = 25
    ) -> List[Dict[str, Any]]:
        """
        Search institutions

        Args:
            query: Search query
            country_code: Filter by country (e.g., 'US', 'GB', 'CA')
            per_page: Results per page

        Returns:
            List of institution dictionaries
        """
        params = {
            "search": query,
            "per-page": min(per_page, 200)
        }

        if country_code:
            params["filter"] = f"country_code:{country_code}"

        logger.info(f"Searching institutions: {query}")
        response = self._make_request("institutions", params)

        if response and "results" in response:
            return response["results"]

        return []

    # ==========================================
    # HELPER METHODS
    # ==========================================

    def parse_author_to_researcher(self, author: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert OpenAlex author to our researcher format

        Args:
            author: Author data from API

        Returns:
            Researcher dictionary
        """
        # Extract institution info
        institution = None
        country = None
        if author.get("last_known_institution"):
            inst = author["last_known_institution"]
            institution = inst.get("display_name")
            country = inst.get("country_code")

        # Extract OpenAlex ID
        openalex_id = author.get("id", "").split("/")[-1]

        # Extract ORCID
        orcid = None
        if author.get("orcid"):
            orcid = author["orcid"].split("/")[-1]

        researcher = {
            "id": openalex_id,
            "source": "openalex",
            "name": author.get("display_name"),
            "institution": institution,
            "country": country,
            "email": None,  # Not available
            "h_index": author.get("summary_stats", {}).get("h_index"),
            "paper_count": author.get("works_count"),
            "citation_count": author.get("cited_by_count"),
            "last_publication_year": None,  # Need to fetch works
            "research_areas": [],  # Need to infer
            "orcid": orcid,
            "google_scholar_id": None,
            "homepage_url": None
        }

        return researcher

    def parse_work_to_paper(self, work: Dict[str, Any], researcher_id: str) -> Dict[str, Any]:
        """
        Convert OpenAlex work to our paper format

        Args:
            work: Work data from API
            researcher_id: Associated researcher ID

        Returns:
            Paper dictionary
        """
        # Extract OpenAlex ID
        work_id = work.get("id", "").split("/")[-1]

        # Extract DOI
        doi = None
        if work.get("doi"):
            doi = work["doi"].replace("https://doi.org/", "")

        # Determine author position
        author_position = 0
        if work.get("authorships"):
            for i, authorship in enumerate(work["authorships"]):
                author_openalex_id = authorship.get("author", {}).get("id", "").split("/")[-1]
                if author_openalex_id == researcher_id:
                    if i == 0:
                        author_position = 1  # First author
                    elif i == len(work["authorships"]) - 1:
                        author_position = -1  # Last author
                    break

        # Get abstract inverted index if available
        abstract = None
        if work.get("abstract_inverted_index"):
            # Reconstruct abstract from inverted index (simplified)
            abstract = "[Abstract available]"  # Full reconstruction is complex

        paper = {
            "id": work_id,
            "researcher_id": researcher_id,
            "title": work.get("title"),
            "abstract": abstract,
            "year": work.get("publication_year"),
            "venue": work.get("primary_location", {}).get("source", {}).get("display_name"),
            "citations": work.get("cited_by_count", 0),
            "influential_citations": 0,  # Not available
            "url": work.get("id"),  # OpenAlex URL
            "pdf_url": work.get("open_access", {}).get("oa_url"),
            "doi": doi,
            "author_position": author_position,
            "is_corresponding_author": False  # Not easily available
        }

        return paper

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
            paper_limit: Max papers
            recent_years: Only recent papers

        Returns:
            Complete researcher profile
        """
        # Get author
        author = self.get_author(author_id)
        if not author:
            return None

        # Convert to researcher format
        researcher = self.parse_author_to_researcher(author)

        # Get works
        works = self.get_author_works(author_id, per_page=paper_limit)

        # Filter recent works
        current_year = datetime.now().year
        cutoff_year = current_year - recent_years

        recent_papers = [
            self.parse_work_to_paper(w, researcher["id"])
            for w in works
            if w.get("publication_year") and w["publication_year"] >= cutoff_year
        ]

        # Update last publication year
        if recent_papers:
            researcher["last_publication_year"] = max(
                p["year"] for p in recent_papers if p.get("year")
            )

        # Infer research areas from concepts
        if author.get("x_concepts"):
            top_concepts = sorted(
                author["x_concepts"],
                key=lambda x: x.get("score", 0),
                reverse=True
            )[:5]
            researcher["research_areas"] = [c.get("display_name") for c in top_concepts]

        researcher["papers"] = recent_papers

        return researcher

    def get_authors_by_country(
        self,
        countries: List[str],
        research_area: Optional[str] = None,
        min_works: int = 5,
        per_page: int = 25
    ) -> List[Dict[str, Any]]:
        """
        Get authors filtered by country

        Args:
            countries: List of country codes (e.g., ['US', 'GB', 'CA'])
            research_area: Optional research area filter
            min_works: Minimum number of works
            per_page: Results per page

        Returns:
            List of author dictionaries
        """
        filters = {
            "last_known_institution.country_code": "|".join(countries),
            "works_count": f">{min_works}"
        }

        params = {
            "filter": ",".join([f"{k}:{v}" for k, v in filters.items()]),
            "per-page": min(per_page, 200)
        }

        if research_area:
            params["search"] = research_area

        logger.info(f"Fetching authors from countries: {countries}")
        response = self._make_request("authors", params)

        if response and "results" in response:
            logger.info(f"Found {len(response['results'])} authors")
            return response["results"]

        return []


if __name__ == "__main__":
    # Test OpenAlex API
    print("Testing OpenAlex API...")

    api = OpenAlexAPI(email="test@example.com")

    # Test author search
    print("\nSearching for 'machine learning'...")
    results = api.search_authors("machine learning", per_page=3)
    print(f"Found {len(results)} results")

    if results:
        author = results[0]
        print(f"Name: {author.get('display_name')}")
        print(f"H-Index: {author.get('summary_stats', {}).get('h_index')}")
        print(f"Works: {author.get('works_count')}")
        print(f"Institution: {author.get('last_known_institution', {}).get('display_name')}")
        print(f"Country: {author.get('last_known_institution', {}).get('country_code')}")

    # Test country filter
    print("\nFetching authors from USA...")
    us_authors = api.get_authors_by_country(["US"], per_page=3)
    print(f"Found {len(us_authors)} US-based authors")

    print("\nOpenAlex API test complete!")
