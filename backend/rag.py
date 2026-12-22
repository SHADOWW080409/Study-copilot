import os
import json
import pymupdf
import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types
from backend.db import save_chunks, get_all_chunks

load_dotenv()

def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    return genai.Client(api_key=api_key)

EMBED_MODEL = "gemini-embedding-2"
CHAT_MODEL = "gemini-3.8-flash"

def embed_text(text: str) -> list[float]:
    res = get_client().models.embed_content(
        model=EMBED_MODEL,
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return res.embeddings[0].values

def ingest_pdf(file_bytes: bytes, filename: str) -> int:
    doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    rows = []

    for page_idx, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if not text:
            continue

        # Split long pages into ~900-character overlapping chunks
        chunk_size, overlap = 900, 150
        start = 0
        while start < len(text):
            chunk = text[start : start + chunk_size].strip()
            if len(chunk) > 40:
                vec = embed_text(chunk)
                rows.append((page_idx, chunk, vec))
            start += chunk_size - overlap

    save_chunks(filename, rows)
    return len(rows)

def retrieve_top_chunks(query: str, filename: str | None = None, top_k: int = 5):
    chunks = get_all_chunks(filename)
    if not chunks:
        return []

    q_vec = np.array(embed_text(query), dtype=np.float32)
    scored = []
    for c in chunks:
        c_vec = np.array(c["embedding"], dtype=np.float32)
        score = float(np.dot(q_vec, c_vec))
        scored.append((score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]

def answer_question(question: str, filename: str | None = None) -> dict:
    top_chunks = retrieve_top_chunks(question, filename, top_k=5)
    if not top_chunks:
        return {"answer": "No documents uploaded yet. Upload a PDF first.", "citations": []}

    context = "\n\n".join(
        f"[{c['filename']} | Page {c['page']}]\n{c['content']}"
        for c in top_chunks
    )

    prompt = f"""You are a strict, helpful study assistant.
Answer the student's question using ONLY the provided notes below.
Every factual claim MUST include an inline citation like [Page 3].
If the answer is not in the notes, say "I couldn't find this in your uploaded notes."

NOTES:
{context}

QUESTION: {question}
"""
    res = get_client().models.generate_content(model=CHAT_MODEL, contents=prompt)
    citations = [
        {"filename": c["filename"], "page": c["page"], "snippet": c["content"][:180] + "..."}
        for c in top_chunks
    ]
    return {"answer": res.text, "citations": citations}

def generate_quiz(filename: str, num_questions: int = 5) -> list[dict]:
    chunks = get_all_chunks(filename)
    if not chunks:
        return []

    # Sample up to 6 chunks evenly across the document
    step = max(1, len(chunks) // 6)
    sample = chunks[::step][:6]
    context = "\n\n".join(f"[Page {c['page']}]: {c['content']}" for c in sample)

    prompt = f"""Create {num_questions} multiple-choice exam questions based ONLY on these notes.
Return ONLY a valid JSON array with no markdown fences. Each object must have:
"question" (string), "options" (array of 4 strings), "answer_index" (0-3), "page" (integer), "explanation" (string).

NOTES:
{context}
"""
    res = get_client().models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return json.loads(res.text)
