"""
 STEP 2: Embedding Generator & Vector Store Builder
 Generates semantic embeddings and stores in ChromaDB.
 USAGE: python embeddings.py
"""
import json
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer
from rich.console import Console

console = Console()
DATA_DIR = Path(__file__).parent / "data"
INPUT_FILE = DATA_DIR / "sih_problem_statements.json"
CHROMA_DIR = DATA_DIR / "chroma_db"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
COLLECTION_NAME = "sih_problems"

def create_enriched_text(p: dict) -> str:
    return " | ".join([
        f"Title: {p['title']}", f"Description: {p.get('description', p['title'])}",
        f"Category: {p['category']}", f"Theme: {p['theme']}",
        f"Organization: {p['organization']}", f"PS Number: {p['ps_number']}",
    ])

def build_vector_store():
    console.print("\n[bold cyan]🧠 Embedding Generator[/bold cyan]\n" + "=" * 60)
    if not INPUT_FILE.exists():
        console.print("[red]✗ Run 'python scraper.py' first.[/red]"); return
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        problems = json.load(f)
    console.print(f"[green]✓[/green] Loaded {len(problems)} problem statements")

    console.print(f"Loading model: {EMBEDDING_MODEL}...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    console.print(f"[green]✓[/green] Model loaded (dim={model.get_embedding_dimension()})")

    enriched_texts, ids, metadatas = [], [], []
    seen_ids = {}
    for i, p in enumerate(problems):
        enriched_texts.append(create_enriched_text(p))

        # Use ps_number as ID, fall back to s_no-based ID
        raw_id = p.get("ps_number") or f"PS_{p.get('s_no', i+1)}"
        # Deduplicate: append counter if ID already seen
        if raw_id in seen_ids:
            seen_ids[raw_id] += 1
            unique_id = f"{raw_id}_{seen_ids[raw_id]}"
        else:
            seen_ids[raw_id] = 1
            unique_id = raw_id

        ids.append(unique_id)
        metadatas.append({
            "ps_number": p.get("ps_number", ""), "title": p["title"], "category": p.get("category", ""),
            "theme": p.get("theme", ""), "organization": p.get("organization", ""),
            "ideas_count": p.get("ideas_count", ""), "deadline": p.get("deadline", ""),
            "description": p.get("description", "")[:1000], "s_no": p.get("s_no", i+1),
        })

    console.print(f"Generating embeddings for {len(enriched_texts)} texts...")
    embeddings = model.encode(enriched_texts, show_progress_bar=True, batch_size=32, normalize_embeddings=True)
    console.print(f"[green]✓[/green] Generated {len(embeddings)} embeddings")

    chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try: chroma_client.delete_collection(COLLECTION_NAME)
    except: pass
    collection = chroma_client.create_collection(name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    collection.add(ids=ids, documents=enriched_texts, embeddings=embeddings.tolist(), metadatas=metadatas)
    console.print(f"[green]✓[/green] Stored {collection.count()} docs in ChromaDB at {CHROMA_DIR}")

    # Quick test
    test_emb = model.encode(["machine learning healthcare"], normalize_embeddings=True)
    res = collection.query(query_embeddings=test_emb.tolist(), n_results=3)
    for i, (d, m) in enumerate(zip(res["distances"][0], res["metadatas"][0])):
        console.print(f"  {i+1}. [{1-d:.3f}] {m['title'][:60]}...")
    console.print("[bold green]✅ Done![/bold green]")

if __name__ == "__main__":
    build_vector_store()
