# Valid Person Finder 🔍

A real-time intelligence tool that discovers **who holds any role** at any company using public data. Enter a company name and designation (e.g., "Tesla" + "CEO") — the tool returns the person's full name, confidence score, and source URL.

---

## Features

- **Smart query construction** — 5 query variations + title alias expansion (CEO → Chief Executive Officer)
- **DuckDuckGo search** — no API key required
- **Name extraction** — regex heuristics + BeautifulSoup page scraping
- **Source cross-validation** — confirms from ≥2 independent sources
- **Confidence scoring** — based on source credibility tier + count
- **Structured JSON output** — `first_name`, `last_name`, `current_title`, `source_url`, `confidence_score`
- **🤖 Bonus: CrewAI multi-agent mode** — Researcher → Validator → Reporter pipeline
- **Premium dark UI** — glassmorphism design, animated results, example chips

---

## Project Structure

```
demo/
├── backend/
│   ├── main.py              # FastAPI entry point
│   ├── query_builder.py     # Query construction + alias mapping
│   ├── search.py            # DuckDuckGo integration
│   ├── extractor.py         # Name extraction + page scraping
│   ├── scorer.py            # Confidence scoring
│   ├── crew.py              # CrewAI orchestration
│   ├── agents/
│   │   ├── researcher.py    # Researcher agent
│   │   ├── validator.py     # Validator agent
│   │   └── reporter.py      # Reporter agent
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

---

## Setup & Run

### 1. Clone / open the project

```bash
cd /path/to/demo
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env — no keys required for standard mode.
# Add OPENAI_API_KEY only if using CrewAI mode.
```

### 5. Start the backend

```bash
uvicorn main:app --reload --port 8000
```

API will be live at: `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

### 6. Open the frontend

Open `frontend/index.html` in any browser (double-click or use a live server):

```bash
# Quick option using Python's built-in server:
cd frontend
python3 -m http.server 3000
# Then open http://localhost:3000
```

---

## API Usage

### `POST /search`

**Request:**
```json
{
  "company": "Facebook",
  "designation": "CEO",
  "use_crew": false
}
```

**Response:**
```json
{
  "first_name": "Mark",
  "last_name": "Zuckerberg",
  "full_name": "Mark Zuckerberg",
  "current_title": "CEO",
  "company": "Facebook",
  "source_url": "https://en.wikipedia.org/wiki/Mark_Zuckerberg",
  "confidence_score": 0.91,
  "sources_checked": [
    "https://en.wikipedia.org/wiki/Mark_Zuckerberg",
    "https://www.bloomberg.com/..."
  ],
  "agent_mode": false,
  "error": null
}
```

### `GET /health`
Returns `{"status": "ok"}`.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | Optional | Only needed for CrewAI bonus mode |
| `BRAVE_API_KEY` | Optional | Alternative search fallback |

> **Never hardcode API keys.** All keys must be stored in `.env` and that file must NOT be committed to git.

---

## 🤖 CrewAI Bonus Mode

Enable **CrewAI Mode** in the UI toggle or set `use_crew: true` in the API request.

Three agents collaborate:
1. **Researcher** — runs search queries, collects snippets and URLs
2. **Validator** — cross-validates the top candidate from a second independent source  
3. **Reporter** — formats the final result into structured JSON with a confidence score

Requires `OPENAI_API_KEY` in `.env`.

---

## Test Data

The test data file (`Test data.xlsx`) contains 25 company+designation pairs to use for validation. Run the tool against each pair and verify the name returned matches the expected output.

---

## Demo Video

> 📺 **[Watch demo on YouTube / Google Drive]** — *(https://drive.google.com/file/d/1G_qoLB27wOU7qpL9z3cFaaV1PkNLlmPZ/view?usp=sharing)*

---

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, DuckDuckGo Search, BeautifulSoup4, CrewAI, LangChain
- **Frontend**: Vanilla HTML / CSS / JavaScript
- **Search**: DuckDuckGo (zero API key), optional Brave Search
