# PhD Shortlist Builder - Architecture & Implementation Guide

**A comprehensive guide to understanding how the system works**

---

## 📋 Table of Contents

1. [System Overview](#system-overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Pipeline Stages Deep Dive](#pipeline-stages-deep-dive)
4. [Technology Stack](#technology-stack)
5. [LLM Usage (AWS Bedrock)](#llm-usage-aws-bedrock)
6. [RAG Implementation](#rag-implementation)
7. [API Integration](#api-integration)
8. [Data Flow](#data-flow)
9. [Key Design Decisions](#key-design-decisions)

---

## 🎯 System Overview

The PhD Shortlist Builder is a **Generative AI-powered system** that automatically matches PhD applicants with potential supervisors based on research interests, using:

- **LLMs** (Claude Opus 4.6 via AWS Bedrock) for query generation and validation
- **RAG** (Retrieval-Augmented Generation) with FAISS for semantic matching
- **External APIs** (Semantic Scholar, OpenAlex) for researcher discovery
- **Embeddings** (Sentence Transformers) for semantic similarity

**Input:** Student profile (JSON with research interests, background, target countries)

**Output:** Ranked list of 50 PhD supervisors with match explanations

---

## 🏗️ Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        INPUT: Student Profile                    │
│  {research_interests, education, skills, target_countries, ...} │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 1: Profile Analysis                                       │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  LLM: Claude Opus 4.6 (AWS Bedrock)                      │   │
│  │  • Extracts research queries (5 queries)                 │   │
│  │  • Identifies constraints (countries, intake, funding)   │   │
│  │  • Parses background (education, skills, publications)   │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                  ┌───────────────────┴───────────────────┐
                  │ Queries: ["Medical Image Analysis",  │
                  │  "Clinical Decision Support", ...]    │
                  └───────────────────┬───────────────────┘
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 2: Candidate Discovery (Parallel Async)                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  For each query (5 parallel tasks):                      │   │
│  │  1. Semantic Scholar API: Search papers by topic         │   │
│  │     └─> Returns ~30 papers per query                     │   │
│  │  2. Extract authors from papers (top 3 per paper)        │   │
│  │  3. Fetch author details (h-index, papers, affiliation)  │   │
│  │  4. OpenAlex API: Search by topic + country filter       │   │
│  │                                                           │   │
│  │  Result: ~244 unique researchers                         │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                  ┌───────────────────┴───────────────────┐
                  │ Candidates: [researcher1, researcher2,│
                  │  ... researcher244]                   │
                  └───────────────────┬───────────────────┘
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 3: Evidence Collection (Parallel Async)                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  For each candidate:                                      │   │
│  │  • Fetch top 10 papers (Semantic Scholar/OpenAlex)       │   │
│  │  • Store in SQLite database                              │   │
│  │                                                           │   │
│  │  Result: 243 candidates with papers                      │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 4: Validation                                             │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Hard Filters:                                            │   │
│  │  1. Career Stage Check                                    │   │
│  │     • H-index >= 3, Paper count >= 5                     │   │
│  │     • Active in last 5 years                             │   │
│  │  2. Country Filter                                        │   │
│  │     • Must be in target countries (USA, UK, Canada)      │   │
│  │  3. Domain Fit Check (LLM validation)                    │   │
│  │     └─> Claude verifies research alignment               │   │
│  │                                                           │   │
│  │  Result: 95 validated candidates                         │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 5: Semantic Matching & Ranking (RAG)                     │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  1. Generate Embeddings (Sentence Transformers)          │   │
│  │     • Student profile → 384-dim vector                   │   │
│  │     • Each candidate → 384-dim vector                    │   │
│  │       (from: name + institution + research_areas +       │   │
│  │        paper titles)                                     │   │
│  │                                                           │   │
│  │  2. Build FAISS Index                                     │   │
│  │     • Add all candidate embeddings                       │   │
│  │     • Index type: IndexFlatL2 (exact search)            │   │
│  │                                                           │   │
│  │  3. Vector Search                                         │   │
│  │     • Query: student embedding                           │   │
│  │     • Returns: Top 100 by L2 distance                    │   │
│  │     • Convert distance → similarity score                │   │
│  │                                                           │   │
│  │  4. Generate Match Explanations (LLM)                    │   │
│  │     • For top 50 matches: Claude generates personalized  │   │
│  │       2-3 sentence "why_match" explanations              │   │
│  │                                                           │   │
│  │  Result: 50 ranked matches with explanations             │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────┐
│  STAGE 6: Output Generation                                      │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  For each match:                                          │   │
│  │  • Format supervisor details                             │   │
│  │  • Add top 3 papers as evidence                          │   │
│  │  • Assign tier (reach/target/safety based on rank)       │   │
│  │  • Include match score & explanation                     │   │
│  │                                                           │   │
│  │  Save to: sample_output/student_001.json                 │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────┬───────────────────────────┘
                                      │
                                      ▼
                        ┌─────────────────────────┐
                        │  OUTPUT: Shortlist JSON │
                        │  50 ranked supervisors  │
                        └─────────────────────────┘
```

---

## 🔍 Pipeline Stages Deep Dive

### **STAGE 1: Profile Analysis** 🤖

**Purpose:** Extract structured information from unstructured student profile

**Technology:** LLM (AWS Bedrock - Claude Opus 4.6)

**Process:**
1. **Input:** Student profile JSON
2. **LLM Prompt:** "Analyze this student profile and generate 3-5 targeted search queries..."
3. **LLM Output:** 
   - 5 research area queries (e.g., "Medical Image Analysis with Deep Learning")
   - Keywords list per query
   - Semantic query (detailed description)
4. **Constraint Extraction:** Target countries, intake semester, funding needs (rule-based)
5. **Background Parsing:** Education, skills, publications (rule-based)

**Example LLM Call:**
```python
# System prompt
"You are an expert at analyzing student profiles and generating 
 targeted research queries for PhD supervisor matching."

# User prompt
f"Analyze this student profile and generate 3-5 targeted search queries.
  Profile: {json.dumps(student_profile)}
  Output as JSON array: [
    {{"research_area": "...", "keywords": [...], "semantic_query": "..."}}
  ]"

# Response
[
  {
    "research_area": "Medical Image Analysis with Deep Learning",
    "keywords": ["medical image analysis", "deep learning", "CNNs", ...],
    "semantic_query": "PhD supervisor specializing in deep learning..."
  },
  ...
]
```

**Why LLM?** The student profile is unstructured text. LLM understands context, extracts intent, and generates semantically rich queries.

---

### **STAGE 2: Candidate Discovery** 🔎

**Purpose:** Find potential PhD supervisors matching research interests

**Technology:** 
- Semantic Scholar API (paper & author search)
- OpenAlex API (institutional/country filtering)
- Async/await for parallel processing

**Key Innovation:** **Search papers by topic, then extract authors** (not direct author search!)

**Why this approach?**
- Semantic Scholar's "author search" endpoint searches **author names**, not research topics
- Example: "Andrew Ng" ✅ works, "deep learning" ❌ doesn't work
- Solution: Search for **papers on "deep learning"**, then get **authors of those papers**

**Process (per query):**

```python
# Step 1: Search papers by research topic
papers = ss_api.search_papers(
    query="Medical Image Analysis with Deep Learning",
    year="2020-2024",  # Recent papers only
    limit=30
)
# Returns: 30 papers on this topic

# Step 2: Extract authors from each paper
for paper in papers:
    for author in paper['authors'][:3]:  # Top 3 authors per paper
        # Step 3: Fetch full author profile
        author_details = ss_api.get_author(author['authorId'])
        # Returns: {name, h_index, paper_count, affiliation, ...}
        
        candidates.append(author_details)

# Step 4: OpenAlex search with country filter
oa_results = oa_api.search_authors(
    query="Medical Image Analysis with Deep Learning",
    filters={"country_code": "US|GB|CA"}
)
```

**Parallel Execution:**
- All 5 queries run in parallel (using `asyncio.gather()`)
- Each query discovers ~50 candidates
- Total: ~244 unique candidates

**Rate Limiting:**
- Semantic Scholar free tier: **1 request per second**
- Code enforces 1-second wait between requests
- This is why Stage 2 takes ~5-10 minutes

---

### **STAGE 3: Evidence Collection** 📚

**Purpose:** Gather publications (evidence) for each candidate

**Technology:** 
- Semantic Scholar API (`get_author_papers`)
- OpenAlex API (`get_author_works`)
- SQLite database (caching)

**Process:**
```python
for candidate in candidates:
    # Fetch top 10 papers
    papers = ss_api.get_author_papers(
        author_id=candidate['id'],
        limit=10
    )
    
    # Parse & store
    for paper in papers:
        parsed = {
            'title': paper['title'],
            'year': paper['year'],
            'citations': paper['citationCount'],
            'venue': paper['venue'],
            'url': paper['url']
        }
        db.insert_paper(parsed)
```

**Why needed?** Papers serve as evidence for:
- Domain fit validation (Stage 4)
- Match explanation generation (Stage 5)
- Output display (Stage 6)

---

### **STAGE 4: Validation** ✅

**Purpose:** Filter out mismatches (PhD students, wrong domain, wrong country)

**Technology:** 
- Rule-based filters (career stage, country)
- LLM validation (domain fit)

**Three Checks:**

#### 4.1 Career Stage Check (Rule-based)
```python
# Hard thresholds
if h_index < 3:          # Too junior
    reject()
if paper_count < 5:      # Too few publications
    reject()
if last_paper_year < (current_year - 5):  # Inactive
    reject()
```

**Why?** Filter out PhD students who don't have established research profiles.

#### 4.2 Country Filter (Rule-based)
```python
target_countries = ["USA", "UK", "Canada"]
if candidate['country'] not in target_countries:
    reject()
```

**Why?** Hard constraint from student requirements.

#### 4.3 Domain Fit Check (LLM-based)
```python
# LLM Prompt
f"""Determine if this researcher is a good domain fit for the student.

Student Research Interests: {student_profile['research_interests']}
Researcher: {researcher['name']}
Research Areas: {researcher['research_areas']}
Recent Papers: {papers[:5]}

Answer in JSON:
{{
  "matches": true/false,
  "confidence": "high/medium/low",
  "reasoning": "Brief explanation..."
}}

Be strict: reject if domains don't align (e.g., military weapons vs biomaterials).
"""

# If matches == false, reject candidate
```

**Why LLM?** Detecting research domain mismatch requires semantic understanding. Rule-based systems can't distinguish "deep learning for medical imaging" from "deep learning for autonomous vehicles".

**Result:** 95 out of 243 candidates pass validation (~39% acceptance rate)

---

### **STAGE 5: Semantic Matching & Ranking (RAG)** 🧠

**Purpose:** Rank candidates by semantic similarity to student profile

**Technology:** 
- **Embeddings:** Sentence Transformers (`all-MiniLM-L6-v2`)
- **Vector Database:** FAISS (IndexFlatL2)
- **Similarity Metric:** L2 distance → exponential similarity score
- **LLM:** Claude Opus 4.6 for match explanations

**This is the RAG (Retrieval-Augmented Generation) stage!**

#### 5.1 Generate Embeddings

```python
# Student profile → embedding
student_text = ". ".join([
    *student_profile['research_interests'],
    student_profile['intro_call_summary'],
    *[edu['thesis_title'] for edu in student_profile['education']],
    *student_profile['skills'],
    *[proj['description'] for proj in student_profile['projects']]
])
student_embedding = embedder.encode(student_text)  # 384-dim vector

# Each candidate → embedding
for candidate in candidates:
    researcher_text = ". ".join([
        candidate['name'],
        candidate['institution'],
        *candidate['research_areas'],
        *[paper['title'] for paper in candidate['papers'][:5]]
    ])
    candidate_embedding = embedder.encode(researcher_text)  # 384-dim vector
```

**Why embeddings?** Convert text to vectors that capture semantic meaning. Similar research interests = nearby vectors in embedding space.

#### 5.2 Build FAISS Index

```python
import faiss

# Create index
dimension = 384
index = faiss.IndexFlatL2(dimension)  # L2 distance metric

# Add all candidate embeddings
embeddings_array = np.array(all_candidate_embeddings)
index.add(embeddings_array)  # Now searchable!
```

**Why FAISS?** Efficient similarity search over large vector collections. For 95 candidates, any method works, but FAISS scales to millions.

#### 5.3 Vector Search (Retrieval)

```python
# Search for top 100 similar candidates
k = 100
distances, indices = index.search(student_embedding, k)

# Convert L2 distance to similarity score
similarities = [np.exp(-distance / 100) for distance in distances]

# Result: [(candidate, similarity_score), ...]
matches = [(candidates[idx], sim) for idx, sim in zip(indices, similarities)]
```

**This is RAG!** We're **retrieving** the most relevant candidates based on semantic similarity.

#### 5.4 Generate Match Explanations (Generation)

```python
# For each top match, use LLM to generate personalized explanation
for candidate, score in matches[:50]:
    prompt = f"""Write a 2-3 sentence explanation of why this researcher 
    is a good match for the student.
    
    Student: {student_profile['research_interests']}
    Researcher: {candidate['name']} at {candidate['institution']}
    Top Papers: {candidate['papers'][:3]}
    
    Requirements:
    - Reference specific papers
    - Connect to student's background
    - Keep it concise (2-3 sentences)
    """
    
    why_match = bedrock.invoke(prompt)  # LLM call
```

**This is the "Generation" in RAG!** The LLM generates contextual explanations **augmented by** the retrieved candidate info.

**Example Output:**
```
"Dr. Smith's recent work on automated pneumonia detection from chest X-rays (2023) 
directly aligns with your interest in medical image analysis. Their paper on 
'Deep Learning for Radiology' addresses the challenges you mentioned in your 
project on COVID-19 detection. Their expertise in clinical AI deployment would 
provide strong mentorship for your proposed research."
```

---

### **STAGE 6: Output Generation** 📄

**Purpose:** Format results into structured JSON

**Technology:** Pure Python (no AI)

**Process:**
```python
for rank, (candidate, score, why_match) in enumerate(matches[:50], 1):
    match_entry = {
        "rank": rank,
        "supervisor": {
            "name": candidate['name'],
            "institution": candidate['institution'],
            "country": candidate['country'],
            "h_index": candidate['h_index'],
            "research_focus": candidate['research_areas']
        },
        "evidence": {
            "papers": candidate['papers'][:3]  # Top 3 papers
        },
        "match": {
            "why_match": why_match,  # From LLM
            "score": score,          # From FAISS
            "tier": assign_tier(rank, score)  # reach/target/safety
        }
    }
```

**Tier Assignment:**
- Rank ≤ 10 OR Score ≥ 0.8 → **Reach** (ambitious choices)
- Rank ≤ 30 OR Score ≥ 0.6 → **Target** (realistic matches)
- Otherwise → **Safety** (backup options)

---

## 🛠️ Technology Stack

### **1. Large Language Model**
- **Model:** Claude Opus 4.6 (via AWS Bedrock)
- **Model ID:** `us.anthropic.claude-opus-4-6-v1`
- **API:** boto3 (AWS SDK for Python)
- **Usage:**
  - Stage 1: Query extraction from profile
  - Stage 4: Domain fit validation
  - Stage 5: Match explanation generation

### **2. Embeddings**
- **Model:** `sentence-transformers/all-MiniLM-L6-v2`
- **Dimension:** 384
- **Library:** `sentence-transformers` (built on PyTorch + Transformers)
- **Why this model?** 
  - Fast (small model)
  - Good quality for semantic similarity
  - Works on CPU (no GPU needed)

### **3. Vector Database**
- **Library:** FAISS (Facebook AI Similarity Search)
- **Index Type:** IndexFlatL2 (exact search)
- **Metric:** L2 (Euclidean) distance
- **Size:** 95 candidates × 384 dimensions = ~37KB
- **Why FAISS?** Industry standard, fast, scales well

### **4. External APIs**

#### Semantic Scholar
- **Purpose:** Academic paper & author database
- **Endpoints Used:**
  - `/paper/search` - Search papers by keyword
  - `/author/{id}` - Get author profile
  - `/author/{id}/papers` - Get author's papers
- **Rate Limit:** 1 request/second (free tier)
- **Authentication:** API key in header (`x-api-key`)

#### OpenAlex
- **Purpose:** Open academic graph (papers, authors, institutions)
- **Endpoints Used:**
  - `/authors` - Search authors with filters
  - `/works` - Search papers
- **Rate Limit:** 10 requests/second (with polite pool)
- **Authentication:** Email in params (`mailto`)

### **5. Database**
- **Type:** SQLite
- **Location:** `data/shortlist.db`
- **Tables:**
  - `researchers` - Candidate profiles
  - `papers` - Publications
  - `matches` - Final shortlist results
  - `validation_log` - Audit trail
  - `api_cache` - Cache API responses (24hr TTL)

### **6. Programming Patterns**
- **Async/Await:** For parallel API calls (Stage 2, 3)
- **Rate Limiting:** Enforced at API client level
- **Caching:** SQLite-based API response cache
- **Error Handling:** Try-except with fallbacks
- **Logging:** Python logging module (DEBUG/INFO/WARNING)

---

## 🤖 LLM Usage (AWS Bedrock)

### **When is the LLM Called?**

| Stage | Purpose | Prompt Type | Output | Why LLM? |
|-------|---------|-------------|--------|----------|
| **Stage 1** | Extract queries from profile | Structured extraction | JSON (5 queries) | Understand unstructured text, generate semantically rich queries |
| **Stage 4** | Validate domain fit | Classification | JSON (match: true/false) | Detect subtle domain mismatches that rules can't catch |
| **Stage 5** | Generate match explanations | Creative generation | Natural language (2-3 sentences) | Create personalized, contextual explanations referencing specific papers |

### **LLM Configuration**

```python
bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')

request = {
    "anthropic_version": "bedrock-2023-05-31",
    "model": "us.anthropic.claude-opus-4-6-v1",
    "max_tokens": 4096,
    "temperature": 0.3,  # Low temp = more deterministic
    "messages": [{"role": "user", "content": prompt}],
    "system": system_prompt  # Task-specific instructions
}

response = bedrock.invoke_model(modelId=model_id, body=json.dumps(request))
```

### **Why Claude Opus 4.6?**
- **High reasoning capability** - Good at structured extraction and validation
- **Long context** - Can process entire student profiles + research papers
- **JSON mode** - Reliable structured output
- **Domain knowledge** - Trained on academic/scientific content

### **Cost Optimization**
- Only call LLM when necessary (not for every candidate)
- Cache results in database
- Use batch processing where possible (Stage 5: batch generate explanations)

---

## 🎯 RAG Implementation

### **What is RAG (Retrieval-Augmented Generation)?**

RAG = **Retrieve** relevant information from a database, then **Generate** a response using that retrieved context.

### **How RAG is Used in This System:**

**Traditional LLM approach:**
```
Student profile → LLM → "Find me supervisors"
❌ Problem: LLM doesn't know about specific researchers!
```

**Our RAG approach:**
```
1. RETRIEVAL: Student profile → Embeddings → FAISS search 
   → Top 100 relevant researchers

2. GENERATION: For each researcher:
   Researcher context + Student profile → LLM → Personalized explanation
```

### **RAG Pipeline (Stage 5)**

```python
# 1. RETRIEVAL PHASE
# ==================

# Encode student profile
student_embedding = embedder.encode(student_profile_text)

# Search vector database
relevant_candidates = faiss_index.search(student_embedding, k=100)

# 2. GENERATION PHASE
# ===================

for candidate in relevant_candidates[:50]:
    # Build context from retrieved candidate
    context = f"""
    Student Profile: {student_profile}
    
    Retrieved Candidate:
    - Name: {candidate['name']}
    - Institution: {candidate['institution']}
    - Research: {candidate['research_areas']}
    - Top Papers: {candidate['papers'][:3]}
    """
    
    # Generate personalized explanation using LLM
    prompt = f"{context}\n\nExplain why this is a good match (2-3 sentences):"
    explanation = llm.generate(prompt)
```

### **Benefits of RAG:**
1. **Factual grounding** - LLM explanations reference real papers/researchers
2. **Scalability** - Can work with thousands of candidates (FAISS scales)
3. **Relevance** - Only generate explanations for top matches (not all 244)
4. **Hallucination reduction** - LLM has concrete context to work with

### **RAG vs Non-RAG Comparison:**

| Aspect | Without RAG | With RAG (Our System) |
|--------|-------------|----------------------|
| **Data source** | LLM's training data (outdated) | Live API data (current researchers) |
| **Accuracy** | May hallucinate names/papers | Grounded in real profiles |
| **Relevance** | Generic suggestions | Personalized to student + ranked by similarity |
| **Scalability** | Limited by prompt size | Can handle unlimited candidates via indexing |

---

## 🔗 API Integration

### **API Orchestration Strategy**

```python
# Parallel execution with async/await
async def discover(queries):
    tasks = [search_query(q) for q in queries]  # 5 parallel tasks
    results = await asyncio.gather(*tasks)      # Wait for all
    return combine(results)

# Rate limiting (1 req/sec)
def _check_rate_limit(self):
    elapsed = time.time() - self.last_request_time
    if elapsed < 1.0:
        time.sleep(1.0 - elapsed)
    self.last_request_time = time.time()
```

### **API Call Flow (Stage 2)**

```
Query: "Medical Image Analysis with Deep Learning"
  ↓
┌─────────────────────────────────────┐
│ Semantic Scholar API                │
│ POST /paper/search                  │  ← 1 API call
│ {query: "Medical Image...", limit:30}│
└─────────────┬───────────────────────┘
              │
              ↓ Returns 30 papers
              │
    ┌─────────┴─────────┬─────────┬─────────┐
    │                   │         │         │
    ↓                   ↓         ↓         ↓
  Paper 1            Paper 2   Paper 3   ...Paper 30
  [Author 1,2,3]     [Authors] [Authors]  [Authors]
    │
    ↓
┌─────────────────────────────────────┐
│ Semantic Scholar API                │
│ GET /author/{authorId}              │  ← 1 API call per author
│                                     │     (~90 API calls)
└─────────────────────────────────────┘
              ↓
    {name, h_index, papers, affiliation}
```

### **Error Handling**

```python
try:
    response = api.search_papers(query)
except requests.exceptions.Timeout:
    logger.error("Timeout")
    return []  # Graceful degradation
except requests.exceptions.HTTPError as e:
    if e.response.status_code == 429:
        time.sleep(60)  # Wait and retry
        return api.search_papers(query)
    else:
        logger.error(f"API error: {e}")
        return []
```

---

## 📊 Data Flow

### **Complete Data Flow Diagram**

```
┌──────────────┐
│ student_     │
│ profile.json │
└──────┬───────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 1: LLM Extraction              │
│ Input:  JSON (unstructured text)     │
│ Output: 5 structured queries         │
│ Size:   ~2KB → ~1KB                  │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 2: API Discovery               │
│ Input:  5 queries                    │
│ Process: ~400 API calls              │
│ Output: 244 candidates               │
│ Size:   ~1KB → ~100KB                │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 3: Evidence Collection         │
│ Input:  244 candidates               │
│ Process: 244 API calls               │
│ Output: 243 candidates + papers      │
│ Size:   ~100KB → ~500KB              │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 4: Validation                  │
│ Input:  243 candidates               │
│ Process: Rules + ~95 LLM calls       │
│ Output: 95 validated candidates      │
│ Size:   ~500KB → ~200KB              │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 5: RAG Matching                │
│ Input:  95 candidates                │
│ Process:                             │
│  - Encode 96 texts (student + 95)   │
│  - FAISS search                      │
│  - 50 LLM calls for explanations     │
│ Output: 50 ranked matches            │
│ Size:   ~200KB → ~50KB               │
└──────┬───────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│ Stage 6: Output Formatting           │
│ Input:  50 matches                   │
│ Output: student_001.json             │
│ Size:   ~50KB                        │
└──────────────────────────────────────┘
```

### **Database Schema**

```sql
-- Researchers (candidates)
CREATE TABLE researchers (
    id TEXT PRIMARY KEY,
    source TEXT,  -- 'semantic_scholar' or 'openalex'
    name TEXT,
    institution TEXT,
    country TEXT,
    h_index INTEGER,
    paper_count INTEGER,
    citation_count INTEGER,
    research_areas TEXT  -- JSON array
);

-- Papers (evidence)
CREATE TABLE papers (
    id TEXT PRIMARY KEY,
    researcher_id TEXT,
    title TEXT,
    year INTEGER,
    citations INTEGER,
    url TEXT,
    FOREIGN KEY (researcher_id) REFERENCES researchers(id)
);

-- Final matches
CREATE TABLE matches (
    student_id TEXT,
    researcher_id TEXT,
    match_score REAL,
    why_match TEXT,
    tier TEXT,  -- 'reach', 'target', 'safety'
    rank INTEGER,
    PRIMARY KEY (student_id, researcher_id)
);

-- Validation audit trail
CREATE TABLE validation_log (
    researcher_id TEXT,
    validation_type TEXT,  -- 'career_stage', 'domain_fit', 'country_filter'
    passed BOOLEAN,
    reason TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 🎨 Key Design Decisions

### **1. Why search papers instead of authors?**

**Problem:** Semantic Scholar's `/author/search` endpoint searches **names**, not topics.
- "Andrew Ng" ✅ works
- "deep learning" ❌ returns 0 results

**Solution:** Search for **papers** on the topic, extract **authors** from those papers.

**Trade-off:** More API calls (1 per paper + 1 per author) but gets relevant researchers.

---

### **2. Why use embeddings + FAISS instead of just LLM?**

**Option A: Pure LLM approach**
```python
prompt = f"Rank these 95 researchers for the student: {candidates}"
response = llm.generate(prompt)
```
❌ Problems:
- Prompt too large (95 candidates × 500 chars = 47,500 tokens)
- Expensive (high token cost)
- Inconsistent rankings
- Can't handle 1000s of candidates

**Option B: Embedding + FAISS (Our approach)**
```python
student_emb = encode(student_profile)
candidates_emb = encode(candidates)
matches = faiss.search(student_emb, candidates_emb, k=100)
```
✅ Benefits:
- Fast (milliseconds for 95 candidates)
- Cheap (one-time encoding, then pure vector math)
- Consistent (same input = same output)
- Scalable (FAISS handles millions)

Then use LLM for **explanations** (where it excels) not ranking.

---

### **3. Why validate AFTER discovery instead of before?**

**Alternative:** Filter candidates during discovery
```python
if h_index < 3:
    skip()  # Don't add to candidates
```

**Our approach:** Discover everyone, validate later
```python
candidates = discover_all()  # No filtering
validated = validate(candidates)  # Filter afterward
```

**Why?**
- **Separation of concerns** - Discovery focuses on relevance, validation on quality
- **Debugging** - Can see what was discovered vs what was filtered
- **Flexibility** - Can adjust thresholds without re-running discovery
- **Caching** - Can reuse discovered candidates for different students

---

### **4. Why async/await for API calls?**

**Synchronous approach:**
```python
for query in queries:  # 5 queries
    results = api.search(query)  # 1 second per call
# Total: 5 seconds
```

**Async approach:**
```python
tasks = [api.search(q) for q in queries]
results = await asyncio.gather(*tasks)  # All run in parallel
# Total: 1 second (limited by slowest call)
```

**Impact:** 5× faster for Stage 2, 243× faster for Stage 3!

---

### **5. Why cache API responses?**

**Without cache:**
- Re-running pipeline = 400+ API calls × 1 sec = 6-10 minutes
- Testing different thresholds = start from scratch each time

**With cache (24-hour TTL):**
- Second run = instant (loads from SQLite)
- Can test different validation rules in seconds
- Reduces API quota usage

---

## 📈 Performance Characteristics

### **Timing Breakdown**

| Stage | Duration | Bottleneck | Optimization |
|-------|----------|------------|--------------|
| **1. Profile Analysis** | ~15 sec | LLM API latency | None needed (single call) |
| **2. Discovery** | ~4 min | Semantic Scholar rate limit (1 req/sec) | Parallel queries, caching |
| **3. Evidence** | ~2 min | API calls (244 candidates × 1 req) | Parallel execution |
| **4. Validation** | ~15 min | LLM domain fit checks (95 calls) | Batch processing, cache |
| **5. Matching** | ~3 min | Embedding generation + LLM explanations | GPU for embeddings (future) |
| **6. Output** | <1 sec | Formatting | None needed |
| **TOTAL** | **~25 min** | API rate limits | Already optimized |

### **API Call Count**

| API | Endpoint | Calls | Purpose |
|-----|----------|-------|---------|
| Bedrock | Claude Opus 4.6 | ~150 | Query extraction (1) + Domain validation (~95) + Match explanations (50) |
| Semantic Scholar | Paper search | 5 | Find papers per query |
| Semantic Scholar | Author details | ~90 | Get profiles for paper authors |
| Semantic Scholar | Author papers | 243 | Get publications for evidence |
| OpenAlex | Author search | 5 | Country-filtered discovery |
| **TOTAL** | | **~500** | |

### **Cost Estimate** (per student)

| Service | Usage | Cost |
|---------|-------|------|
| AWS Bedrock (Claude Opus 4.6) | ~150 API calls, ~100K input + 50K output tokens | ~$5-7 |
| Semantic Scholar | ~340 API calls | **FREE** (with 1 req/sec limit) |
| OpenAlex | 5 API calls | **FREE** |
| **TOTAL** | | **~$5-7 per student** |

---

## 🚀 How to Run

### **Quick Start**

```bash
# 1. Navigate to project
cd "C:\Generative Ai\Assignment\phd-shortlist-builder"

# 2. Activate virtual environment
venv\Scripts\activate

# 3. Run pipeline
python main.py sample_input/student_profile_example.json

# 4. View results
type sample_output\student_001.json
```

### **Expected Output**

```
============================================================
Shortlist Generation Complete!
============================================================
Student ID: student_001
Total Matches: 50
Output: sample_output/student_001.json
============================================================
```

---

## 📚 Further Reading

### **Papers & Concepts**

1. **RAG (Retrieval-Augmented Generation)**
   - Lewis et al. (2020): "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"
   - Our implementation: Embed candidates → FAISS search → LLM generation

2. **Semantic Search with Embeddings**
   - Our model: `all-MiniLM-L6-v2` (Sentence Transformers)
   - Produces 384-dimensional embeddings for text similarity

3. **Vector Databases**
   - FAISS (Facebook AI Similarity Search)
   - Efficient similarity search using L2/cosine distance

### **API Documentation**

- **Semantic Scholar API:** https://api.semanticscholar.org/api-docs/
- **OpenAlex API:** https://docs.openalex.org/
- **AWS Bedrock (Claude):** https://docs.aws.amazon.com/bedrock/

### **Libraries Used**

- `boto3`: AWS SDK for Bedrock
- `sentence-transformers`: Text embeddings
- `faiss-cpu`: Vector search
- `aiohttp`: Async HTTP
- `pydantic`: Data validation

---

## 🎓 Learning Outcomes

After reading this document, you should understand:

✅ **How LLMs are used** - Query generation, validation, explanation generation  
✅ **How RAG works** - Retrieval (FAISS) + Generation (LLM)  
✅ **How APIs integrate** - Semantic Scholar + OpenAlex for researcher discovery  
✅ **How embeddings work** - Text → vectors → similarity search  
✅ **How async/parallel processing works** - Speed up I/O-bound tasks  
✅ **Design trade-offs** - Why search papers not authors, why RAG vs pure LLM, etc.

---

## 📞 Contact & Contribution

This project demonstrates a production-grade Generative AI pipeline combining:
- **LLMs** (AWS Bedrock)
- **RAG** (FAISS + Embeddings)
- **External APIs** (Semantic Scholar, OpenAlex)
- **Software Engineering** (async, caching, error handling)

**Key Innovation:** Using paper search → author extraction to overcome API limitations.

---

**Built with ❤️ for PhD applicants worldwide**
