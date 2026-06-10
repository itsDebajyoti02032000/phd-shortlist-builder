"""
SQLite Database Manager for PhD Shortlist Builder
Handles all database operations including initialization, CRUD, and caching
"""

import sqlite3
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


class SQLiteDB:
    """
    SQLite database manager with connection pooling and caching support
    """

    def __init__(self, db_path: str):
        """
        Initialize database connection

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.connection = None

        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

        # Initialize database
        self._init_db()

    def _init_db(self):
        """Initialize database with schema"""
        try:
            # Read schema file
            schema_path = Path(__file__).parent / "schema.sql"
            with open(schema_path, 'r', encoding='utf-8') as f:
                schema_sql = f.read()

            # Execute schema
            conn = self.get_connection()
            conn.executescript(schema_sql)
            conn.commit()

            logger.info(f"Database initialized at {self.db_path}")

        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise

    def get_connection(self) -> sqlite3.Connection:
        """
        Get database connection (creates if doesn't exist)

        Returns:
            sqlite3.Connection: Database connection
        """
        if self.connection is None:
            self.connection = sqlite3.connect(
                self.db_path,
                check_same_thread=False
            )
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            # Return rows as dictionaries
            self.connection.row_factory = sqlite3.Row

        return self.connection

    def close(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            self.connection = None
            logger.info("Database connection closed")

    # ==========================================
    # RESEARCHER OPERATIONS
    # ==========================================

    def insert_researcher(self, researcher: Dict[str, Any]) -> bool:
        """
        Insert or update researcher

        Args:
            researcher: Researcher data dictionary

        Returns:
            bool: Success status
        """
        try:
            conn = self.get_connection()

            # Convert research_areas to JSON if it's a list
            if isinstance(researcher.get('research_areas'), list):
                researcher['research_areas'] = json.dumps(researcher['research_areas'])

            conn.execute("""
                INSERT OR REPLACE INTO researchers
                (id, source, name, institution, department, country, email,
                 h_index, paper_count, citation_count, last_publication_year,
                 research_areas, orcid, google_scholar_id, homepage_url, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                researcher.get('id'),
                researcher.get('source'),
                researcher.get('name'),
                researcher.get('institution'),
                researcher.get('department'),
                researcher.get('country'),
                researcher.get('email'),
                researcher.get('h_index'),
                researcher.get('paper_count'),
                researcher.get('citation_count'),
                researcher.get('last_publication_year'),
                researcher.get('research_areas'),
                researcher.get('orcid'),
                researcher.get('google_scholar_id'),
                researcher.get('homepage_url')
            ))

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to insert researcher: {e}")
            return False

    def get_researcher(self, researcher_id: str) -> Optional[Dict[str, Any]]:
        """
        Get researcher by ID

        Args:
            researcher_id: Researcher ID

        Returns:
            Dict with researcher data or None
        """
        try:
            conn = self.get_connection()
            cursor = conn.execute(
                "SELECT * FROM researchers WHERE id = ?",
                (researcher_id,)
            )
            row = cursor.fetchone()

            if row:
                result = dict(row)
                # Parse JSON fields
                if result.get('research_areas'):
                    result['research_areas'] = json.loads(result['research_areas'])
                return result

            return None

        except Exception as e:
            logger.error(f"Failed to get researcher: {e}")
            return None

    def get_researchers_by_country(self, countries: List[str]) -> List[Dict[str, Any]]:
        """
        Get all researchers in specified countries

        Args:
            countries: List of country names

        Returns:
            List of researcher dictionaries
        """
        try:
            conn = self.get_connection()
            placeholders = ','.join('?' * len(countries))
            cursor = conn.execute(
                f"SELECT * FROM researchers WHERE country IN ({placeholders})",
                countries
            )

            results = []
            for row in cursor.fetchall():
                researcher = dict(row)
                if researcher.get('research_areas'):
                    researcher['research_areas'] = json.loads(researcher['research_areas'])
                results.append(researcher)

            return results

        except Exception as e:
            logger.error(f"Failed to get researchers by country: {e}")
            return []

    # ==========================================
    # PAPER OPERATIONS
    # ==========================================

    def insert_paper(self, paper: Dict[str, Any]) -> bool:
        """Insert paper"""
        try:
            conn = self.get_connection()

            conn.execute("""
                INSERT OR REPLACE INTO papers
                (id, researcher_id, title, abstract, year, venue, citations,
                 influential_citations, url, pdf_url, doi, author_position,
                 is_corresponding_author)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                paper.get('id'),
                paper.get('researcher_id'),
                paper.get('title'),
                paper.get('abstract'),
                paper.get('year'),
                paper.get('venue'),
                paper.get('citations', 0),
                paper.get('influential_citations', 0),
                paper.get('url'),
                paper.get('pdf_url'),
                paper.get('doi'),
                paper.get('author_position'),
                paper.get('is_corresponding_author', False)
            ))

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to insert paper: {e}")
            return False

    def get_papers_by_researcher(self, researcher_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get papers for a researcher

        Args:
            researcher_id: Researcher ID
            limit: Maximum number of papers

        Returns:
            List of paper dictionaries
        """
        try:
            conn = self.get_connection()
            cursor = conn.execute("""
                SELECT * FROM papers
                WHERE researcher_id = ?
                ORDER BY year DESC, citations DESC
                LIMIT ?
            """, (researcher_id, limit))

            return [dict(row) for row in cursor.fetchall()]

        except Exception as e:
            logger.error(f"Failed to get papers: {e}")
            return []

    # ==========================================
    # CACHE OPERATIONS
    # ==========================================

    def get_cached(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """
        Get cached API response

        Args:
            cache_key: Unique cache key

        Returns:
            Cached response or None if expired/not found
        """
        try:
            conn = self.get_connection()
            cursor = conn.execute("""
                SELECT response FROM api_cache
                WHERE cache_key = ? AND expires_at > datetime('now')
            """, (cache_key,))

            row = cursor.fetchone()
            if row:
                return json.loads(row['response'])

            return None

        except Exception as e:
            logger.error(f"Failed to get cache: {e}")
            return None

    def set_cache(self, cache_key: str, response: Dict[str, Any],
                  api_source: str, ttl_hours: int = 24) -> bool:
        """
        Cache API response

        Args:
            cache_key: Unique cache key
            response: Response to cache
            api_source: API source name
            ttl_hours: Time to live in hours

        Returns:
            Success status
        """
        try:
            conn = self.get_connection()
            expires_at = datetime.now() + timedelta(hours=ttl_hours)

            conn.execute("""
                INSERT OR REPLACE INTO api_cache
                (cache_key, response, api_source, expires_at)
                VALUES (?, ?, ?, ?)
            """, (
                cache_key,
                json.dumps(response),
                api_source,
                expires_at.isoformat()
            ))

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to set cache: {e}")
            return False

    def clear_expired_cache(self) -> int:
        """
        Clear expired cache entries

        Returns:
            Number of deleted entries
        """
        try:
            conn = self.get_connection()
            cursor = conn.execute("""
                DELETE FROM api_cache WHERE expires_at < datetime('now')
            """)
            conn.commit()
            return cursor.rowcount

        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")
            return 0

    # ==========================================
    # MATCH OPERATIONS
    # ==========================================

    def insert_match(self, match: Dict[str, Any]) -> bool:
        """Insert shortlist match"""
        try:
            conn = self.get_connection()

            # Convert arrays to JSON
            evidence_papers = json.dumps(match.get('evidence_paper_ids', []))
            evidence_grants = json.dumps(match.get('evidence_grant_ids', []))

            conn.execute("""
                INSERT OR REPLACE INTO matches
                (student_id, researcher_id, match_score, why_match, tier,
                 evidence_paper_ids, evidence_grant_ids, rank)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                match.get('student_id'),
                match.get('researcher_id'),
                match.get('match_score'),
                match.get('why_match'),
                match.get('tier'),
                evidence_papers,
                evidence_grants,
                match.get('rank')
            ))

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to insert match: {e}")
            return False

    def get_matches_for_student(self, student_id: str) -> List[Dict[str, Any]]:
        """Get all matches for a student"""
        try:
            conn = self.get_connection()
            cursor = conn.execute("""
                SELECT m.*, r.name, r.institution, r.country, r.email, r.research_areas
                FROM matches m
                JOIN researchers r ON m.researcher_id = r.id
                WHERE m.student_id = ?
                ORDER BY m.rank ASC
            """, (student_id,))

            results = []
            for row in cursor.fetchall():
                match = dict(row)
                # Parse JSON fields
                if match.get('evidence_paper_ids'):
                    match['evidence_paper_ids'] = json.loads(match['evidence_paper_ids'])
                if match.get('evidence_grant_ids'):
                    match['evidence_grant_ids'] = json.loads(match['evidence_grant_ids'])
                if match.get('research_areas'):
                    match['research_areas'] = json.loads(match['research_areas'])
                results.append(match)

            return results

        except Exception as e:
            logger.error(f"Failed to get matches: {e}")
            return []

    # ==========================================
    # VALIDATION LOG
    # ==========================================

    def log_validation(self, researcher_id: str, validation_type: str,
                      passed: bool, reason: str = None, student_id: str = None) -> bool:
        """Log validation result"""
        try:
            conn = self.get_connection()

            conn.execute("""
                INSERT INTO validation_log
                (researcher_id, validation_type, passed, reason, student_id)
                VALUES (?, ?, ?, ?, ?)
            """, (researcher_id, validation_type, passed, reason, student_id))

            conn.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to log validation: {e}")
            return False

    # ==========================================
    # UTILITY METHODS
    # ==========================================

    def execute_query(self, query: str, params: Tuple = ()) -> List[Dict[str, Any]]:
        """
        Execute custom query

        Args:
            query: SQL query
            params: Query parameters

        Returns:
            List of result dictionaries
        """
        try:
            conn = self.get_connection()
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

        except Exception as e:
            logger.error(f"Failed to execute query: {e}")
            return []

    def get_stats(self) -> Dict[str, int]:
        """Get database statistics"""
        try:
            conn = self.get_connection()

            stats = {}
            tables = ['researchers', 'papers', 'grants', 'matches', 'api_cache']

            for table in tables:
                cursor = conn.execute(f"SELECT COUNT(*) as count FROM {table}")
                stats[table] = cursor.fetchone()['count']

            return stats

        except Exception as e:
            logger.error(f"Failed to get stats: {e}")
            return {}
