# PhD Shortlist Builder 🎓

An intelligent PhD supervisor matching system powered by Generative AI, RAG, and semantic search.

Automatically matches PhD applicants with potential supervisors based on research interests using LLMs, embeddings, FAISS vector search, and academic APIs.

---

## 🎯 Overview

**Input:** Student profile (research interests, background, target countries)

**Output:** Ranked list of 50 PhD supervisors with match scores, explanations, and evidence

**Key Results:**
- 244 candidates discovered
- 95 validated through multi-stage filtering
- 50 personalized matches with explanations

---

## ✨ Features

- 🤖 **LLM-Powered Analysis** - Intelligent query generation and validation
- 🔍 **Semantic Search** - RAG with FAISS for accurate matching
- 🌐 **Multi-Source Discovery** - Semantic Scholar + OpenAlex integration
- ✅ **Smart Validation** - Career stage, country, and domain fit filtering
- 📊 **Evidence-Based** - Backed by actual publications
- ⚡ **High Performance** - Async architecture with parallel processing

---

## 🏗️ Architecture

**6-Stage Pipeline:**
1. Profile Analysis (LLM extraction)
2. Candidate Discovery (API integration)
3. Evidence Collection (Publications)
4. Validation (Multi-criteria filtering)
5. Semantic Matching (RAG with FAISS)
6. Output Generation (Structured results)

```
Student Profile → LLM Query → API Discovery → Evidence → Validation
                                                              ↓
              Output JSON ← LLM Explanations ← FAISS Ranking ←
```

📖 **[Full Architecture Documentation](docs/ARCHITECTURE.md)**

---

## 🛠️ Technology Stack

| Component | Technology |
|-----------|------------|
| LLM | Claude Opus 4.6 (AWS Bedrock) |
| Embeddings | Sentence Transformers |
| Vector Search | FAISS (IndexFlatL2) |
| APIs | Semantic Scholar, OpenAlex |
| Database | SQLite |
| Language | Python 3.9+ with asyncio |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- AWS Account with Bedrock access
- Semantic Scholar API key

### Installation

```bash
# Clone repository
git clone <repository-url>
cd phd-shortlist-builder

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Mac/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### Run Pipeline

```bash
python main.py sample_input/student_profile_example.json
```

**Expected Runtime:** ~25 minutes

**Output:** `sample_output/student_001.json`

---

## 📊 Results

```
Stage 1: Profile Analysis       →  5 research queries
Stage 2: Candidate Discovery    →  244 researchers found
Stage 3: Evidence Collection    →  243 with publications
Stage 4: Validation             →  95 candidates passed
Stage 5: Semantic Matching      →  50 best matches
Stage 6: Output Generation      →  Shortlist complete

Total: ~25 minutes | ~500 API calls | $5-7 per student
```

---

## 📁 Project Structure

```
phd-shortlist-builder/
├── README.md
├── main.py                    # Pipeline orchestrator
├── config.yaml                # Configuration
├── requirements.txt
├── docs/                      # Documentation
│   ├── ARCHITECTURE.md        # System design
│   ├── SETUP.md               # Installation guide
│   └── PROJECT_STRUCTURE.md   # Code organization
├── src/
│   ├── profile_analyzer.py    # Stage 1
│   ├── candidate_discoverer.py # Stage 2
│   ├── evidence_collector.py  # Stage 3
│   ├── validator.py           # Stage 4
│   ├── semantic_matcher.py    # Stage 5
│   ├── output_generator.py    # Stage 6
│   ├── apis/                  # API clients
│   ├── utils/                 # Utilities
│   └── db/                    # Database
├── sample_input/
└── sample_output/
```

---

## 🔧 Configuration

### API Rate Limits

- **Semantic Scholar:** 1 request/second (free tier)
- **OpenAlex:** 10 requests/second

Rate limiting is automatically enforced in the code.

### Adjust Parameters

Edit `config.yaml`:

```yaml
discovery:
  max_candidates_per_query: 50
  max_total_candidates: 500

validation:
  min_h_index: 3
  min_paper_count: 5

matching:
  final_output_count: 50
```

---

## 📖 Documentation

- **[Architecture Guide](docs/ARCHITECTURE.md)** - Complete system design, RAG implementation, and technical decisions
- **[Setup Guide](docs/SETUP.md)** - Detailed installation instructions
- **[Project Structure](docs/PROJECT_STRUCTURE.md)** - Codebase organization

---

## 🎨 Key Innovations

### 1. Paper-Based Discovery
Traditional author search doesn't work with research topics. Solution: Search papers by topic, extract authors.

### 2. RAG Implementation
- **Retrieval:** FAISS vector search for top candidates
- **Generation:** LLM creates personalized match explanations

### 3. Hybrid Validation
- Rule-based: Career stage, country (fast)
- LLM-based: Domain fit (catches subtle mismatches)

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/

# Test specific components
python src/profile_analyzer.py
python src/semantic_matcher.py
```

---

## 🐛 Troubleshooting

**No candidates found:**
- Verify API keys in `.env`
- Check network connectivity
- Ensure no spaces in API key values

**Rate limit messages:**
- Normal behavior (1 req/sec limit)
- Pipeline automatically waits and retries

**Import errors:**
- Activate virtual environment
- Reinstall: `pip install -r requirements.txt`

---

## 💰 Cost Analysis

| Service | Usage | Cost |
|---------|-------|------|
| AWS Bedrock | ~150 API calls | $5-7 per student |
| Semantic Scholar | ~340 calls | FREE |
| OpenAlex | ~5 calls | FREE |

---

## 🔐 Security

⚠️ **Never commit sensitive files:**
- `.env` (API keys)
- `*.db` (databases)
- `logs/` (log files)

The `.gitignore` is configured to protect these files.

---

## 📈 Performance

**Bottleneck:** API rate limits (1 req/sec)

**Optimizations:**
- Parallel async API calls
- SQLite caching (24h TTL)
- Batch LLM processing

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with tests
4. Submit pull request

---

## 📄 License

MIT License

---

## 🙏 Acknowledgments

- Semantic Scholar API
- OpenAlex API
- AWS Bedrock
- FAISS
- Sentence Transformers

---

## 📞 Support

- Open an issue for bugs
- Check [docs/](docs/) for detailed guides
- Review [ARCHITECTURE.md](docs/ARCHITECTURE.md) for technical details

---

**Built for PhD applicants worldwide** 🎓
