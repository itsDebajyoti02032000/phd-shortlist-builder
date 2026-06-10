-- PhD Shortlist Builder - Database Schema
-- SQLite Database for caching API responses and storing results

-- ============================================
-- RESEARCHERS TABLE
-- ============================================
-- Stores information about PhD supervisors/researchers
CREATE TABLE IF NOT EXISTS researchers (
    -- Identifiers
    id TEXT PRIMARY KEY,                    -- Semantic Scholar or OpenAlex ID
    source TEXT NOT NULL,                   -- 'semantic_scholar' or 'openalex'

    -- Basic Information
    name TEXT NOT NULL,
    institution TEXT,
    department TEXT,
    country TEXT,
    email TEXT,

    -- Academic Metrics
    h_index INTEGER,
    paper_count INTEGER,
    citation_count INTEGER,
    last_publication_year INTEGER,

    -- Research Areas (stored as JSON array)
    research_areas TEXT,                    -- JSON: ["Machine Learning", "Computer Vision"]

    -- External IDs
    orcid TEXT,
    google_scholar_id TEXT,
    homepage_url TEXT,

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Indexes for faster queries
    CHECK (source IN ('semantic_scholar', 'openalex'))
);

CREATE INDEX IF NOT EXISTS idx_researchers_name ON researchers(name);
CREATE INDEX IF NOT EXISTS idx_researchers_country ON researchers(country);
CREATE INDEX IF NOT EXISTS idx_researchers_institution ON researchers(institution);
CREATE INDEX IF NOT EXISTS idx_researchers_h_index ON researchers(h_index);


-- ============================================
-- PAPERS TABLE
-- ============================================
-- Stores papers/publications for evidence
CREATE TABLE IF NOT EXISTS papers (
    -- Identifiers
    id TEXT PRIMARY KEY,                    -- Paper ID (DOI, Semantic Scholar ID, etc.)
    researcher_id TEXT NOT NULL,

    -- Paper Information
    title TEXT NOT NULL,
    abstract TEXT,
    year INTEGER,
    venue TEXT,                             -- Journal/Conference name

    -- Metrics
    citations INTEGER DEFAULT 0,
    influential_citations INTEGER DEFAULT 0,

    -- URLs
    url TEXT,
    pdf_url TEXT,
    doi TEXT,

    -- Author Information
    author_position INTEGER,                -- 1 = first author, -1 = last author, 0 = middle
    is_corresponding_author BOOLEAN DEFAULT 0,

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (researcher_id) REFERENCES researchers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_papers_researcher ON papers(researcher_id);
CREATE INDEX IF NOT EXISTS idx_papers_year ON papers(year);
CREATE INDEX IF NOT EXISTS idx_papers_citations ON papers(citations);


-- ============================================
-- GRANTS TABLE
-- ============================================
-- Stores grant/funding information (optional, mainly for US)
CREATE TABLE IF NOT EXISTS grants (
    -- Identifiers
    id TEXT PRIMARY KEY,                    -- Grant ID from NIH/NSF/etc.
    researcher_id TEXT NOT NULL,

    -- Grant Information
    title TEXT NOT NULL,
    abstract TEXT,
    agency TEXT,                            -- NIH, NSF, UKRI, etc.
    program TEXT,                           -- Specific program within agency

    -- Funding Details
    amount INTEGER,                         -- In USD or local currency
    currency TEXT DEFAULT 'USD',
    start_year INTEGER,
    end_year INTEGER,

    -- Role
    role TEXT,                              -- PI, Co-PI, Co-I
    is_principal_investigator BOOLEAN DEFAULT 0,

    -- URLs
    url TEXT,

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (researcher_id) REFERENCES researchers(id) ON DELETE CASCADE,
    CHECK (role IN ('PI', 'Co-PI', 'Co-I', 'Other'))
);

CREATE INDEX IF NOT EXISTS idx_grants_researcher ON grants(researcher_id);
CREATE INDEX IF NOT EXISTS idx_grants_agency ON grants(agency);
CREATE INDEX IF NOT EXISTS idx_grants_role ON grants(role);


-- ============================================
-- API CACHE TABLE
-- ============================================
-- Caches API responses to avoid redundant calls
CREATE TABLE IF NOT EXISTS api_cache (
    -- Cache Key (unique identifier for the request)
    cache_key TEXT PRIMARY KEY,             -- e.g., "semantic_scholar:author:12345"

    -- Cached Data
    response TEXT NOT NULL,                 -- JSON response from API

    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL,

    -- Metadata
    api_source TEXT NOT NULL,               -- 'semantic_scholar', 'openalex', 'arxiv'
    request_type TEXT,                      -- 'author', 'paper', 'search'

    CHECK (api_source IN ('semantic_scholar', 'openalex', 'arxiv', 'bedrock'))
);

CREATE INDEX IF NOT EXISTS idx_cache_expires ON api_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_cache_source ON api_cache(api_source);


-- ============================================
-- MATCHES TABLE
-- ============================================
-- Stores final shortlist matches for each student
CREATE TABLE IF NOT EXISTS matches (
    -- Composite Primary Key
    student_id TEXT NOT NULL,
    researcher_id TEXT NOT NULL,

    -- Match Information
    match_score REAL NOT NULL,              -- Similarity score (0-1)
    why_match TEXT,                         -- LLM-generated explanation
    tier TEXT,                              -- 'reach', 'target', 'safety'

    -- Evidence Used
    evidence_paper_ids TEXT,                -- JSON array of paper IDs
    evidence_grant_ids TEXT,                -- JSON array of grant IDs

    -- Ranking
    rank INTEGER,                           -- Position in shortlist (1-N)

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (student_id, researcher_id),
    FOREIGN KEY (researcher_id) REFERENCES researchers(id) ON DELETE CASCADE,
    CHECK (tier IN ('reach', 'target', 'safety'))
);

CREATE INDEX IF NOT EXISTS idx_matches_student ON matches(student_id);
CREATE INDEX IF NOT EXISTS idx_matches_score ON matches(match_score DESC);
CREATE INDEX IF NOT EXISTS idx_matches_rank ON matches(student_id, rank);


-- ============================================
-- STUDENT PROFILES TABLE
-- ============================================
-- Stores student profiles for reference
CREATE TABLE IF NOT EXISTS student_profiles (
    -- Identifier
    student_id TEXT PRIMARY KEY,

    -- Profile Data
    profile_json TEXT NOT NULL,             -- Full JSON profile

    -- Extracted Key Info
    target_countries TEXT,                  -- JSON array
    research_interests TEXT,                -- JSON array
    target_intake TEXT,                     -- e.g., "Fall 2027"

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- ============================================
-- VALIDATION LOG TABLE
-- ============================================
-- Tracks validation results for debugging
CREATE TABLE IF NOT EXISTS validation_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- What was validated
    researcher_id TEXT NOT NULL,
    validation_type TEXT NOT NULL,          -- 'career_stage', 'domain_fit', 'name_disambiguation'

    -- Result
    passed BOOLEAN NOT NULL,
    reason TEXT,

    -- Context
    student_id TEXT,

    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (researcher_id) REFERENCES researchers(id) ON DELETE CASCADE,
    CHECK (validation_type IN ('career_stage', 'domain_fit', 'name_disambiguation', 'country_filter'))
);

CREATE INDEX IF NOT EXISTS idx_validation_researcher ON validation_log(researcher_id);
CREATE INDEX IF NOT EXISTS idx_validation_type ON validation_log(validation_type);


-- ============================================
-- UTILITY VIEWS
-- ============================================

-- View: Active researchers (published recently, sufficient h-index)
CREATE VIEW IF NOT EXISTS active_researchers AS
SELECT
    r.*,
    COUNT(DISTINCT p.id) as recent_paper_count,
    AVG(p.citations) as avg_citations
FROM researchers r
LEFT JOIN papers p ON r.id = p.researcher_id
    AND p.year >= (strftime('%Y', 'now') - 5)
WHERE r.h_index >= 3
    AND r.last_publication_year >= (strftime('%Y', 'now') - 5)
GROUP BY r.id;


-- View: Researcher summary with evidence counts
CREATE VIEW IF NOT EXISTS researcher_summary AS
SELECT
    r.id,
    r.name,
    r.institution,
    r.country,
    r.h_index,
    r.research_areas,
    COUNT(DISTINCT p.id) as paper_count,
    COUNT(DISTINCT g.id) as grant_count,
    MAX(p.year) as latest_paper_year
FROM researchers r
LEFT JOIN papers p ON r.id = p.researcher_id
LEFT JOIN grants g ON r.id = g.researcher_id
GROUP BY r.id;


-- ============================================
-- CLEANUP QUERIES (for maintenance)
-- ============================================

-- Delete expired cache entries
-- Run periodically: DELETE FROM api_cache WHERE expires_at < datetime('now');

-- Delete old validation logs (keep last 30 days)
-- Run periodically: DELETE FROM validation_log WHERE created_at < datetime('now', '-30 days');
