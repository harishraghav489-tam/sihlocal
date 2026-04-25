"""
 STEP 4: FastAPI Server — REST API for the Agentic RAG
 USAGE: python server.py
"""
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

rag_engine = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag_engine
    from rag_engine import AgenticRAG
    rag_engine = AgenticRAG()
    yield
    rag_engine = None

app = FastAPI(title="SIH Agentic RAG API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173","http://localhost:3000",
    "http://127.0.0.1:5173","http://127.0.0.1:3000", "http://localhost:5174", "http://127.0.0.1:5174"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"])

class SearchRequest(BaseModel):
    query: str
    n_results: int = Field(default=15, ge=1, le=50)
    category: Optional[str] = None
    theme: Optional[str] = None

class SearchResult(BaseModel):
    ps_number: str; title: str; description: str; category: str; theme: str
    organization: str; ideas_count: str; deadline: str; match_score: float
    skills_matched: list[str]; skill_scores: dict; coverage: float; explanation: str = ""

class SearchResponse(BaseModel):
    query: str; parsed_skills: list[str]; results: list[SearchResult]; total_in_db: int

@app.post("/api/search", response_model=SearchResponse)
async def search_problems(req: SearchRequest):
    if not rag_engine: raise HTTPException(503, "RAG engine not ready")
    try:
        return SearchResponse(**(await rag_engine.search(req.query, req.n_results, req.category, req.theme)))
    except Exception as e:
        raise HTTPException(500, str(e))

@app.get("/api/themes")
async def get_themes():
    if not rag_engine: raise HTTPException(503)
    return {"themes": rag_engine.get_all_themes()}

@app.get("/api/categories")
async def get_categories():
    if not rag_engine: raise HTTPException(503)
    return {"categories": rag_engine.get_all_categories()}

@app.get("/api/stats")
async def get_stats():
    if not rag_engine: raise HTTPException(503)
    return rag_engine.get_stats()

@app.get("/api/health")
async def health():
    return {"status": "healthy", "rag": rag_engine is not None,
            "docs": rag_engine.collection.count() if rag_engine else 0}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
