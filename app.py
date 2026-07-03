"""
Job Search Project (Using Deep agents)
=======================================
A job application assistant powered by LangGraph.
Searches for jobs and generates tailored cover letters automatically.
"""

import os
import io
import json
import re
import tempfile
from datetime import datetime
from typing import Dict, Any, List

import gradio as gr
import pandas as pd
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq
from duckduckgo_search import DDGS
from langgraph.prebuilt import create_react_agent
from dotenv import load_dotenv

load_dotenv()

# ============================================
# Helper: File processing
# ============================================
def extract_text(file) -> str:
    if not file:
        return ""
    name = file.name.lower() if hasattr(file, "name") else str(file).lower()
    if name.endswith(".txt"):
        if hasattr(file, "read"):
            content = file.read()
            if isinstance(content, bytes):
                return content.decode("utf-8", errors="ignore")
            return content
        return ""
    if name.endswith(".pdf"):
        import pypdf
        with open(file if isinstance(file, str) else file.name, "rb") as f:
            pdf = pypdf.PdfReader(f)
            return "\n".join((p.extract_text() or "") for p in pdf.pages)
    if name.endswith(".docx"):
        import docx
        with open(file if isinstance(file, str) else file.name, "rb") as f:
            d = docx.Document(f)
            return "\n".join(p.text for p in d.paragraphs)
    return ""


def md_to_docx(md_text: str) -> bytes:
    import docx
    doc = docx.Document()
    for raw in md_text.splitlines():
        line = raw.rstrip()
        if not line:
            doc.add_paragraph("")
            continue
        if line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")), 3)
            doc.add_heading(line.lstrip("#").strip(), level=level)
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(line)
    bio = io.BytesIO()
    doc.save(bio)
    bio.seek(0)
    return bio.read()


# ============================================
# Helper: Job data extraction
# ============================================
def normalize_jobs(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    normed = []
    for it in items:
        if not isinstance(it, dict):
            continue
        lower_map = {str(k).strip().lower(): it[k] for k in it.keys()}
        company = str(lower_map.get("company", "") or "").strip()
        title = str(lower_map.get("title", "") or "").strip()
        location = str(lower_map.get("location", "") or "").strip()
        link = str(lower_map.get("link", "") or "").strip()
        why_fit = str(lower_map.get("why_fit", lower_map.get("good match", "")) or "").strip()
        if not link:
            continue
        normed.append({
            "company": company or "—",
            "title": title or "—",
            "location": location or "—",
            "link": link,
            "Good Match": "Yes" if why_fit else "—",
        })
    return normed[:5]


def extract_jobs_from_text(text: str) -> List[Dict[str, Any]]:
    if not text:
        return []
    pattern = r"<JOBS>\s*(?:```[\w-]*\s*)?(\[.*?\])\s*(?:```)?\s*</JOBS>"
    m = re.search(pattern, text, flags=re.S | re.I)
    if not m:
        return []
    raw = m.group(1).strip().strip("`").strip()
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, list) else []
    except Exception:
        try:
            salvaged = re.sub(r"(?<!\\)'", '"', raw)
            obj = json.loads(salvaged)
            return obj if isinstance(obj, list) else []
        except Exception:
            return []


# ============================================
# Tool: Internet search via DuckDuckGo
# ============================================
@tool
def internet_search(query: str, max_results: int = 5) -> str:
    """Search the internet for up-to-date job postings using DuckDuckGo."""
    try:
        results: List[str] = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                title = r.get("title", "")
                url = r.get("href", "")
                body = r.get("body", "")
                results.append(f"Title: {title}\nURL: {url}\nSnippet: {body}")
        if results:
            return "\n\n---\n\n".join(results)
        return f"No results found for query: {query}"
    except Exception as e:
        return f"Search error for query '{query}': {e}"


# ============================================
# Agent configuration
# ============================================
SYSTEM_PROMPT = (
    "You are a job application assistant powered by a free Groq API. Do two things:\n"
    "1) Use the web search tool to find exactly 5 CURRENT job postings (matching the user's target title, locations, and skills). "
    "Return them ONLY as JSON in this exact wrapper:\n"
    "<JOBS>\n"
    '[{"company":"...","title":"...","location":"...","link":"https://...","Good Match":"one sentence"}, ... five total]\n'
    "</JOBS>\n"
    "Rules: The list must be valid JSON (no comments), real links to the job page or application page, no duplicates. "
    "Do not invent jobs. Prefer reputable sources (company career pages, LinkedIn, Lever, Greenhouse).\n"
    "2) After listing jobs, write a concise cover letter (<=150 words) for EACH job. "
    "Format them as markdown with a heading per job. Include a subject line for each."
)


def build_agent():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set. Please add it to your .env file.")
    llm = ChatGroq(
        model=os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant"),
        temperature=0.2,
    )
    return create_react_agent(
        model=llm,
        tools=[internet_search],
        prompt=SYSTEM_PROMPT,
    )


def make_task_prompt(resume_text: str, skills_hint: str, title: str, location: str) -> str:
    skills = skills_hint.strip()
    skill_line = f" Prioritize these skills: {skills}." if skills else ""
    return (
        f"Target title: {title}\n"
        f"Target location(s): {location}\n"
        f"{skill_line}\n\n"
        f"RESUME RAW TEXT:\n{resume_text[:8000]}"
    )


# ============================================
# Main function
# ============================================
def run_assistant(resume_file, target_title, target_location, skills_hint):
    if not resume_file:
        return "Please upload your resume.", "", None, []

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return "GROQ_API_KEY not set. Please add it to your .env file.", "", None, []

    try:
        resume_text = extract_text(resume_file)
    except Exception as e:
        return f"Error reading resume: {e}", "", None, []

    if not resume_text.strip():
        return "Could not extract text from the uploaded file.", "", None, []

    task = make_task_prompt(resume_text, skills_hint, target_title, target_location)

    try:
        agent = build_agent()
        result = agent.invoke({"messages": [HumanMessage(content=task)]})
    except Exception as e:
        err_msg = str(e)
        if "role:tool" in err_msg and "content" in err_msg:
            return ("The agent received an empty tool result. "
                    "This is usually a temporary API issue. Please try again."), "", None, []
        return f"Agent error: {e}", "", None, []

    messages = result.get("messages", [])
    final_text = ""
    for msg in messages:
        if hasattr(msg, "content") and msg.content:
            final_text = msg.content

    raw_jobs = extract_jobs_from_text(final_text)
    jobs_list = normalize_jobs(raw_jobs)

    jobs_html = ""
    if jobs_list:
        df = pd.DataFrame(jobs_list)

        def make_link(u):
            return f'<a href="{u}" target="_blank">Apply</a>' if u else "—"

        df["link"] = df["link"].apply(make_link)
        cols = [c for c in ["company", "title", "location", "link", "Good Match"] if c in df.columns]
        df = df[cols]
        jobs_html = df.to_html(escape=False, index=False)

    docx_path = None
    if final_text:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
        tmp.write(md_to_docx(final_text))
        tmp.close()
        docx_path = tmp.name

    return jobs_html, final_text, docx_path, raw_jobs


# ============================================
# Save results to local files
# ============================================
def save_results(jobs_json, cover_md):
    if not jobs_json and not cover_md:
        return "No results to save. Run the assistant first."

    results_dir = os.path.join(os.path.dirname(__file__) or ".", "results")
    os.makedirs(results_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    saved = []

    if jobs_json:
        csv_path = os.path.join(results_dir, f"jobs_{timestamp}.csv")
        pd.DataFrame(jobs_json).to_csv(csv_path, index=False)
        saved.append(csv_path)

        json_path = os.path.join(results_dir, f"jobs_{timestamp}.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(jobs_json, f, indent=2, ensure_ascii=False)
        saved.append(json_path)

    if cover_md:
        md_path = os.path.join(results_dir, f"cover_letters_{timestamp}.md")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(cover_md)
        saved.append(md_path)

        docx_path = os.path.join(results_dir, f"cover_letters_{timestamp}.docx")
        with open(docx_path, "wb") as f:
            f.write(md_to_docx(cover_md))
        saved.append(docx_path)

    return f"Saved {len(saved)} files to:\n" + "\n".join(f"- {p}" for p in saved)


# ============================================
# Gradio UI
# ============================================
with gr.Blocks(title="Job Application Assistant") as demo:
    gr.Markdown("#  Job Application Assistant")
    gr.Markdown("*Powered by LangGraph + Groq (free API) - Search jobs & generate tailored cover letters*")

    with gr.Row():
        resume_input = gr.File(label="Upload Resume (PDF/DOCX/TXT)", file_types=[".pdf", ".docx", ".txt"])
        title_input = gr.Textbox(label="Target Title", value="Senior Machine Learning Engineer")
        location_input = gr.Textbox(label="Target Location(s)", value="Bangalore OR Remote")

    skills_input = gr.Textbox(
        label="Add/override skills (optional)",
        placeholder="Python, PyTorch, LLMs, RAG, Azure, vLLM, FastAPI",
    )

    run_btn = gr.Button("Run", variant="primary")

    gr.Markdown("## Jobs Found")
    jobs_output = gr.HTML(value="<p>No jobs to show yet. Upload your resume and click Run.</p>")

    gr.Markdown("## Cover Letters")
    cover_output = gr.Markdown(value="")

    gr.Markdown("## Download")
    with gr.Row():
        download_output = gr.File(label="Download cover_letters.docx")
        save_btn = gr.Button("Save All Results to File", variant="secondary")
    save_output = gr.Textbox(label="Save Status", interactive=False)

    with gr.Accordion("Raw Agent Output (debug)", open=False):
        raw_output = gr.Markdown(value="")

    raw_jobs_state = gr.State([])

    run_btn.click(
        fn=run_assistant,
        inputs=[resume_input, title_input, location_input, skills_input],
        outputs=[jobs_output, cover_output, download_output, raw_jobs_state],
    )

    save_btn.click(
        fn=save_results,
        inputs=[raw_jobs_state, cover_output],
        outputs=[save_output],
    )

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft())
