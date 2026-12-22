from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.db import init_db, list_documents
from backend.rag import ingest_pdf, answer_question, generate_quiz

app = FastAPI(title="Study Copilot")
init_db()

class AskRequest(BaseModel):
    question: str
    filename: str | None = None

class QuizRequest(BaseModel):
    filename: str
    num_questions: int = 5

@app.get("/api/docs")
def get_docs():
    return {"documents": list_documents()}

@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    data = await file.read()
    count = ingest_pdf(data, file.filename)
    return {"filename": file.filename, "chunks_indexed": count}

@app.post("/api/ask")
def ask(req: AskRequest):
    return answer_question(req.question, req.filename)

@app.post("/api/quiz")
def quiz(req: QuizRequest):
    return {"questions": generate_quiz(req.filename, req.num_questions)}

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def serve_home():
    return FileResponse("static/index.html")
