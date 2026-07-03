<div align="center">
  <img src="Screenshot%202026-07-03%20191627.png" alt="Job Application Assistant Screenshot" width="800">
  <h1>Job Application Assistant</h1>
  <p>
    <strong>AI-powered job search & cover letter generator</strong>
  </p>
  <p>
    Upload your resume, set your target role, and let the agent find matching jobs and write tailored cover letters — all using <strong>free</strong> APIs.
  </p>
  <p>
    <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python">
    <img src="https://img.shields.io/badge/LangGraph-%E2%9C%93-brightgreen" alt="LangGraph">
    <img src="https://img.shields.io/badge/Groq-%E2%9C%93-orange" alt="Groq">
    <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
  </p>
</div>

---

## Features

- **Smart Job Search** — Finds 5 relevant job postings matching your resume and preferences via DuckDuckGo
- **Tailored Cover Letters** — Generates a unique cover letter for each job found using Groq LLM (Llama 3.1)
- **Export to DOCX** — Download all cover letters as a formatted Word document
- **File Save** — Persist jobs (CSV/JSON) and cover letters (MD/DOCX) to local disk
- **Free APIs Only** — No paid subscriptions or API credits required
- **Gradio UI** — Simple web interface, runs in any browser

## Project Structure

```
├── app.py              # Main Gradio application
├── requirements.txt    # Python dependencies
├── .env                # API keys (never commit this!)
├── .gitignore          # Git ignore rules
└── README.md           # This file
```

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/yourusername/job-search-agent.git
cd job-search-agent
pip install -r requirements.txt
```

### 2. Get a Free Groq API Key

Sign up at [console.groq.com/keys](https://console.groq.com/keys) and copy your key.

### 3. Configure Environment

Create a `.env` file in the project root:

```ini
GROQ_API_KEY=gsk_your_key_here
# Optional — change model (default: llama-3.1-8b-instant)
# GROQ_MODEL=llama3-70b-8192
```

### 4. Run the App

```bash
python app.py
```

Open the local URL shown in the terminal — usually `http://127.0.0.1:7860`.

## Usage

1. **Upload your resume** (PDF, DOCX, or TXT)
2. **Enter target job title** — e.g. "Senior Machine Learning Engineer"
3. **Enter target location** — e.g. "Bangalore OR Remote"
4. **Optionally list skills** to prioritize — e.g. "Python, PyTorch, LLMs"
5. Click **Run** — the agent searches for 5 matching jobs
6. Review the **Jobs Found** table and generated **Cover Letters**
7. Click **Save All Results** to persist everything to disk

## How It Works

```
Upload Resume ──► LangGraph Agent ──► DuckDuckGo Search
                       │
                       ▼
               Groq LLM (Llama 3.1)
                       │
              ┌────────┴────────┐
              ▼                 ▼
        5 Job Listings     5 Cover Letters
              │                 │
              ▼                 ▼
         HTML Table          DOCX Download
```

The LangGraph agent uses a ReAct loop: it **searches** the web for jobs via DuckDuckGo, then **generates** cover letters via the Groq LLM. All results are extracted from structured JSON output.

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `GROQ_API_KEY` | Yes | — | Groq API key (free at console.groq.com) |
| `GROQ_MODEL` | No | `llama-3.1-8b-instant` | Groq model name |

## Troubleshooting

| Error | Solution |
|---|---|
| `GROQ_API_KEY not set` | Add your key to `.env` |
| `Could not extract text` | Ensure the file is a valid PDF/DOCX/TXT |
| `No jobs found` | Try a broader job title or location |
| `ImportError` | Run `pip install -r requirements.txt` |

## Tech Stack

- [LangGraph](https://langchain-ai.github.io/langgraph/) — Agent orchestration
- [Groq](https://groq.com) — Fast free LLM inference
- [DuckDuckGo Search](https://pypi.org/project/duckduckgo-search/) — Free web search
- [Gradio](https://www.gradio.app) — Web UI framework
- [pandas](https://pandas.pydata.org) — Data handling
- [python-docx](https://python-docx.readthedocs.io/) — DOCX export

## License

MIT
