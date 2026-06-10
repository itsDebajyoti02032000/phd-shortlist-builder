# Output JSON Schema

Complete documentation of the shortlist output format.

## Top-Level Schema

```json
{
  "student_id": "string",
  "generated_at": "ISO 8601 datetime",
  "total_matches": "integer",
  "matches": [
    {
      "rank": "integer",
      "supervisor": { /* Supervisor object */ },
      "evidence": { /* Evidence object */ },
      "match": { /* Match object */ }
    }
  ]
}
```

## Field Definitions

### Root Object

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `student_id` | string | Yes | Unique student identifier from input |
| `generated_at` | string | Yes | ISO 8601 timestamp of generation |
| `total_matches` | integer | Yes | Number of matches in shortlist (50-200) |
| `matches` | array | Yes | Array of match objects, sorted by rank |

### Match Object

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `rank` | integer | Yes | Position in shortlist (1-N, 1 is best) |
| `supervisor` | object | Yes | Supervisor profile information |
| `evidence` | object | Yes | Supporting papers and grants |
| `match` | object | Yes | Match explanation and scoring |

### Supervisor Object

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `name` | string | Yes | Full name with title | "Dr. Jane Smith" |
| `institution` | string | Yes | Primary institution | "MIT" |
| `country` | string | Yes | Country code or name | "USA" or "US" |
| `email` | string | No | Contact email (if available) | "jsmith@mit.edu" |
| `research_focus` | array[string] | Yes | Research areas/topics | ["Machine Learning", "Computer Vision"] |
| `profile_url` | string | Yes | Link to researcher profile | "https://www.semanticscholar.org/author/..." |
| `h_index` | integer | Yes | H-index metric | 42 |
| `citation_count` | integer | No | Total citations | 15000 |

### Evidence Object

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `papers` | array | Yes | Array of paper objects (max 3-5) |
| `grants` | array | No | Array of grant objects (optional) |

### Paper Object (within Evidence)

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `title` | string | Yes | Full paper title | "Deep Learning for Medical Image Segmentation" |
| `year` | integer | Yes | Publication year | 2024 |
| `citations` | integer | Yes | Citation count | 156 |
| `url` | string | Yes | Link to paper | "https://..." |

### Grant Object (within Evidence)

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `title` | string | Yes | Grant title | "AI for Healthcare Research" |
| `agency` | string | Yes | Funding agency | "NIH" |
| `amount` | integer | No | Amount in USD | 500000 |
| `year` | integer | Yes | Award year | 2023 |
| `role` | string | Yes | PI or Co-I | "PI" |

### Match Object

| Field | Type | Required | Description | Example |
|-------|------|----------|-------------|---------|
| `why_match` | string | Yes | 2-3 sentence personalized explanation | "Dr. Smith's recent work on..." |
| `score` | float | Yes | Similarity score (0-1, higher is better) | 0.89 |
| `tier` | string | Yes | Reach/target/safety classification | "target" |

## Tier Classification

| Tier | Criteria | Typical Range |
|------|----------|---------------|
| `reach` | Top candidates, high scores | Rank 1-10 OR score ≥ 0.8 |
| `target` | Good matches | Rank 11-30 OR score 0.6-0.8 |
| `safety` | Solid fallbacks | Rank 31+ OR score < 0.6 |

## Complete Example

```json
{
  "student_id": "student_001",
  "generated_at": "2026-06-10T14:30:00.000Z",
  "total_matches": 65,
  "matches": [
    {
      "rank": 1,
      "supervisor": {
        "name": "Dr. Jane Smith",
        "institution": "Massachusetts Institute of Technology",
        "country": "USA",
        "email": "jsmith@mit.edu",
        "research_focus": [
          "Machine Learning",
          "Computer Vision",
          "Medical Imaging"
        ],
        "profile_url": "https://www.semanticscholar.org/author/12345",
        "h_index": 42,
        "citation_count": 15234
      },
      "evidence": {
        "papers": [
          {
            "title": "Deep Learning for Automated Medical Image Segmentation",
            "year": 2024,
            "citations": 156,
            "url": "https://doi.org/10.1234/example"
          },
          {
            "title": "Transfer Learning in Medical Imaging: A Survey",
            "year": 2023,
            "citations": 289,
            "url": "https://doi.org/10.1234/example2"
          },
          {
            "title": "CNN Architectures for Chest X-Ray Analysis",
            "year": 2023,
            "citations": 203,
            "url": "https://doi.org/10.1234/example3"
          }
        ],
        "grants": []
      },
      "match": {
        "why_match": "Dr. Smith's recent work on deep learning for medical image segmentation (2024) directly aligns with your thesis on chest X-ray classification. Her survey paper on transfer learning in medical imaging addresses the exact techniques you've been exploring. Her lab's focus on CNN architectures for diagnostic imaging would provide ideal mentorship for your proposed research on clinical decision support systems.",
        "score": 0.89,
        "tier": "reach"
      }
    },
    {
      "rank": 2,
      "supervisor": {
        "name": "Prof. Robert Chen",
        "institution": "Stanford University",
        "country": "USA",
        "email": null,
        "research_focus": [
          "Healthcare AI",
          "Medical Image Analysis",
          "Explainable AI"
        ],
        "profile_url": "https://www.semanticscholar.org/author/67890",
        "h_index": 38,
        "citation_count": 12456
      },
      "evidence": {
        "papers": [
          {
            "title": "Explainable AI for Clinical Decision Support",
            "year": 2024,
            "citations": 98,
            "url": "https://doi.org/10.1234/example4"
          },
          {
            "title": "Multi-modal Medical Image Fusion Using Deep Learning",
            "year": 2023,
            "citations": 134,
            "url": "https://doi.org/10.1234/example5"
          }
        ],
        "grants": []
      },
      "match": {
        "why_match": "Prof. Chen's work on explainable AI for clinical decision support (2024) matches your interest in interpretable models for healthcare. His research on multi-modal medical image fusion addresses the challenge of combining different imaging modalities, which could extend your current work on X-ray analysis.",
        "score": 0.85,
        "tier": "reach"
      }
    }
  ]
}
```

## Validation Rules

### Required Checks

1. **All supervisors must have:**
   - Name
   - Institution
   - Country (within target_countries)
   - At least 1 paper in evidence
   - h_index ≥ 3

2. **All matches must have:**
   - Unique rank (no duplicates)
   - Valid tier ("reach", "target", or "safety")
   - Non-empty why_match

3. **Country constraint:**
   - 100% of matches must be in target_countries
   - Hard fail if any mismatch

### Data Consistency

- Ranks must be sequential (1, 2, 3, ...)
- Scores must be between 0 and 1
- Papers must have valid years (1900-current)
- URLs must be valid HTTP/HTTPS

## Usage Notes

### For Students

- **why_match** is the most important field - reference this when emailing professors
- **tier** helps prioritize: contact "reach" first, "safety" as backups
- **papers** provide conversation starters and research context

### For Mentors

- Verify **country** matches student eligibility
- Check **h_index** and **citation_count** for academic standing
- Review **papers** to confirm domain match
- Assess **why_match** for personalization quality

### For Developers

- Parse JSON using strict schema validation
- Handle missing optional fields gracefully (email, grants)
- Sort by `rank` field for display
- Cache responses using `student_id` + `generated_at`

## Error Cases

### Empty Shortlist

```json
{
  "student_id": "student_001",
  "generated_at": "2026-06-10T14:30:00.000Z",
  "total_matches": 0,
  "matches": [],
  "error": "No candidates found or passed validation"
}
```

Causes:
- No researchers found for research interests
- All candidates filtered by country constraint
- All candidates failed validation (career stage, domain fit)

## Schema Version

**Version:** 1.0  
**Last Updated:** 2026-06-10  
**Compatibility:** This schema is stable for the MVP
