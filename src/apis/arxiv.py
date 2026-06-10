"""
arXiv API Client
Fetches recent pre-prints for cutting-edge research
Optional supplement to Semantic Scholar / OpenAlex
"""

import logging
import time
import requests
import xml.etree.ElementTree as ET
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ArXivAPI:
    """
    Client for arXiv API
    API Docs: https://arxiv.org/help/api/
    """

    def __init__(
        self,
        base_url: str = "http://export.arxiv.org/api/query",
        rate_limit_per_3sec: int = 1,
        timeout: int = 30
    ):
        """
        Initialize arXiv API client

        Args:
            base_url: API base URL
            rate_limit_per_3sec: Rate limit (1 call per 3 seconds)
            timeout: Request timeout
        """
        self.base_url = base_url
        self.rate_limit = rate_limit_per_3sec
        self.timeout = timeout

        # Request tracking
        self.last_request_time = 0

    def _rate_limit(self):
        """Enforce rate limiting (3 seconds between requests)"""
        elapsed = time.time() - self.last_request_time
        if elapsed < 3.0:
            time.sleep(3.0 - elapsed)
        self.last_request_time = time.time()

    def _make_request(self, params: Dict[str, Any]) -> Optional[str]:
        """
        Make API request

        Args:
            params: Query parameters

        Returns:
            XML response text or None
        """
        self._rate_limit()

        try:
            response = requests.get(
                self.base_url,
                params=params,
                timeout=self.timeout
            )

            if response.status_code == 200:
                return response.text

            else:
                logger.error(f"API error {response.status_code}: {response.text}")
                return None

        except requests.exceptions.Timeout:
            logger.error("Request timeout")
            return None

        except Exception as e:
            logger.error(f"Request failed: {e}")
            return None

    def _parse_entry(self, entry: ET.Element) -> Dict[str, Any]:
        """
        Parse arXiv entry XML to dictionary

        Args:
            entry: XML entry element

        Returns:
            Paper dictionary
        """
        # Namespaces
        ns = {
            'atom': 'http://www.w3.org/2005/Atom',
            'arxiv': 'http://arxiv.org/schemas/atom'
        }

        paper = {}

        # ID
        id_elem = entry.find('atom:id', ns)
        if id_elem is not None:
            paper['id'] = id_elem.text.split('/')[-1]  # Extract arXiv ID

        # Title
        title_elem = entry.find('atom:title', ns)
        if title_elem is not None:
            paper['title'] = title_elem.text.strip()

        # Abstract
        summary_elem = entry.find('atom:summary', ns)
        if summary_elem is not None:
            paper['abstract'] = summary_elem.text.strip()

        # Authors
        authors = []
        for author_elem in entry.findall('atom:author', ns):
            name_elem = author_elem.find('atom:name', ns)
            if name_elem is not None:
                authors.append(name_elem.text)
        paper['authors'] = authors

        # Published date
        published_elem = entry.find('atom:published', ns)
        if published_elem is not None:
            try:
                date = datetime.strptime(published_elem.text[:10], '%Y-%m-%d')
                paper['year'] = date.year
            except:
                paper['year'] = None

        # Categories
        categories = []
        for cat_elem in entry.findall('arxiv:primary_category', ns):
            term = cat_elem.get('term')
            if term:
                categories.append(term)
        for cat_elem in entry.findall('atom:category', ns):
            term = cat_elem.get('term')
            if term and term not in categories:
                categories.append(term)
        paper['categories'] = categories

        # URL
        link_elem = entry.find('atom:id', ns)
        if link_elem is not None:
            paper['url'] = link_elem.text

        return paper

    def search(
        self,
        query: str,
        max_results: int = 10,
        sort_by: str = "relevance",
        sort_order: str = "descending"
    ) -> List[Dict[str, Any]]:
        """
        Search arXiv papers

        Args:
            query: Search query (use arXiv query syntax)
            max_results: Maximum results
            sort_by: Sort by ('relevance', 'lastUpdatedDate', 'submittedDate')
            sort_order: Sort order ('ascending', 'descending')

        Returns:
            List of paper dictionaries
        """
        params = {
            'search_query': query,
            'max_results': max_results,
            'sortBy': sort_by,
            'sortOrder': sort_order
        }

        logger.info(f"Searching arXiv: {query}")
        xml_response = self._make_request(params)

        if not xml_response:
            return []

        # Parse XML
        try:
            root = ET.fromstring(xml_response)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}

            papers = []
            for entry in root.findall('atom:entry', ns):
                paper = self._parse_entry(entry)
                papers.append(paper)

            logger.info(f"Found {len(papers)} papers")
            return papers

        except ET.ParseError as e:
            logger.error(f"Failed to parse XML response: {e}")
            return []

    def search_by_author(
        self,
        author_name: str,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search papers by author name

        Args:
            author_name: Author name
            max_results: Maximum results

        Returns:
            List of paper dictionaries
        """
        query = f"au:{author_name}"
        return self.search(query, max_results=max_results)

    def search_by_category(
        self,
        category: str,
        query: Optional[str] = None,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search papers by category

        Args:
            category: arXiv category (e.g., 'cs.AI', 'cs.LG', 'physics.optics')
            query: Optional additional query
            max_results: Maximum results

        Returns:
            List of paper dictionaries
        """
        search_query = f"cat:{category}"
        if query:
            search_query += f" AND all:{query}"

        return self.search(search_query, max_results=max_results)

    def get_recent_papers(
        self,
        category: str,
        days: int = 30,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Get recent papers from a category

        Args:
            category: arXiv category
            days: Papers from last N days
            max_results: Maximum results

        Returns:
            List of paper dictionaries
        """
        return self.search_by_category(
            category,
            max_results=max_results
        )

    def parse_to_paper_format(
        self,
        arxiv_paper: Dict[str, Any],
        researcher_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Convert arXiv paper to our format

        Args:
            arxiv_paper: arXiv paper dictionary
            researcher_id: Optional researcher ID

        Returns:
            Paper dictionary for our database
        """
        paper = {
            "id": f"arxiv_{arxiv_paper.get('id', '')}",
            "researcher_id": researcher_id,
            "title": arxiv_paper.get('title'),
            "abstract": arxiv_paper.get('abstract'),
            "year": arxiv_paper.get('year'),
            "venue": "arXiv",
            "citations": 0,  # Not available for pre-prints
            "influential_citations": 0,
            "url": arxiv_paper.get('url'),
            "pdf_url": arxiv_paper.get('url', '').replace('/abs/', '/pdf/') + '.pdf' if arxiv_paper.get('url') else None,
            "doi": None,
            "author_position": 0,  # Unknown without matching
            "is_corresponding_author": False
        }

        return paper


if __name__ == "__main__":
    # Test arXiv API
    print("Testing arXiv API...")

    api = ArXivAPI()

    # Test search
    print("\nSearching for 'machine learning'...")
    papers = api.search("all:machine learning", max_results=3)
    print(f"Found {len(papers)} papers")

    if papers:
        paper = papers[0]
        print(f"\nFirst paper:")
        print(f"Title: {paper.get('title')}")
        print(f"Authors: {', '.join(paper.get('authors', []))[:100]}")
        print(f"Year: {paper.get('year')}")
        print(f"Categories: {paper.get('categories')}")

    # Test category search
    print("\nSearching cs.AI category...")
    ai_papers = api.search_by_category("cs.AI", max_results=2)
    print(f"Found {len(ai_papers)} AI papers")

    print("\narXiv API test complete!")
