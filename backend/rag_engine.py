"""
 STEP 3: Agentic RAG Engine
 Multi-skill search + LLM-powered query parsing + result explanation.
"""
import json, os
from pathlib import Path
from typing import Optional
import chromadb
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")
try:
    from google import genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

DATA_DIR = Path(__file__).parent / "data"
CHROMA_DIR = DATA_DIR / "chroma_db"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
COLLECTION_NAME = "sih_problems"

SKILL_KEYWORDS = {
    "machine learning": "Machine Learning", "ml": "Machine Learning",
    "deep learning": "Deep Learning", "ai": "Artificial Intelligence",
    "artificial intelligence": "Artificial Intelligence",
    "computer vision": "Computer Vision", "image processing": "Image Processing",
    "nlp": "Natural Language Processing", "natural language": "NLP",
    "iot": "IoT", "internet of things": "IoT", "sensor": "Sensor Integration",
    "embedded": "Embedded Systems", "robotics": "Robotics", "robot": "Robotics",
    "autonomous": "Autonomous Systems", "drone": "Drone Technology",
    "big data": "Big Data Analytics", "data analytics": "Data Analytics",
    "data science": "Data Science", "cloud": "Cloud Computing",
    "web": "Web Development", "full stack": "Full Stack", "fullstack": "Full Stack",
    "mobile": "Mobile App Development", "blockchain": "Blockchain",
    "cyber": "Cybersecurity", "security": "Cybersecurity",
    "ar": "AR/VR", "vr": "AR/VR",
    "agriculture": "Agriculture", "agri": "Agriculture", "farming": "Agriculture",
    "crop": "Agriculture", "healthcare": "Healthcare", "health": "Healthcare",
    "medical": "Healthcare", "education": "Education",
    "transport": "Transportation", "logistics": "Transportation & Logistics",
    "smart city": "Smart Cities", "smart cities": "Smart Cities",
    "mechanical": "Mechanical Engineering", "manufacturing": "Manufacturing",
    "fabrication": "Manufacturing", "3d print": "3D Printing",
    "renewable": "Renewable Energy", "energy": "Energy",
    "environment": "Environmental Science", "water": "Water Management",
    "gis": "GIS/Remote Sensing", "remote sensing": "GIS/Remote Sensing",
    "precision agriculture": "Precision Agriculture",
}

class AgenticRAG:
    def __init__(self):
        print("🤖 Initializing Agentic RAG Engine...")
        self.model = SentenceTransformer(EMBEDDING_MODEL)
        self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.chroma_client.get_collection(COLLECTION_NAME)
        print(f"  ✓ {self.collection.count()} documents loaded")
        self.gemini_client = None
        if GEMINI_AVAILABLE:
            api_key = os.getenv("GEMINI_API_KEY")
            if api_key and api_key != "your_gemini_api_key_here":
                self.gemini_client = genai.Client(api_key=api_key)
                print("  ✓ Gemini API connected")
            else:
                print("  ⚠ No Gemini key — using keyword skill parsing")
        print("✅ RAG Engine ready!\n")

    async def parse_skills(self, query: str) -> list[str]:
        if self.gemini_client:
            return await self._parse_skills_llm(query)
        return self._parse_skills_keyword(query)

    async def _parse_skills_llm(self, query: str) -> list[str]:
        prompt = f"""Extract technical skills/domains from this search query for Smart India Hackathon.
Return ONLY a JSON array of skill strings. No explanations.
Query: "{query}"
JSON array:"""
        try:
            resp = self.gemini_client.models.generate_content(model="gemini-2.0-flash", contents=prompt)
            text = resp.text.strip()
            if "[" in text:
                skills = json.loads(text[text.index("["):text.rindex("]")+1])
                return [s.strip() for s in skills if isinstance(s, str)]
        except Exception as e:
            print(f"  ⚠ Gemini failed: {e}")
        return self._parse_skills_keyword(query)

    def _parse_skills_keyword(self, query: str) -> list[str]:
        q = query.lower()
        found = []
        for kw, skill in SKILL_KEYWORDS.items():
            if kw in q and skill not in found:
                found.append(skill)
        if not found:
            parts = query.replace(",", " and ").replace("+", " and ").split(" and ")
            found = [p.strip() for p in parts if p.strip()]
        return found

    def multi_skill_search(self, skills, n_results=20, category_filter=None, theme_filter=None):
        where_filter = None
        filters = []
        if category_filter and category_filter != "All":
            filters.append({"category": {"$eq": category_filter}})
        if theme_filter and theme_filter != "All":
            filters.append({"theme": {"$contains": theme_filter}})
        if len(filters) == 1: where_filter = filters[0]
        elif len(filters) > 1: where_filter = {"$and": filters}

        candidates = {}
        for skill in skills:
            qemb = self.model.encode([skill], normalize_embeddings=True).tolist()
            params = {"query_embeddings": qemb, "n_results": min(n_results*2, self.collection.count()),
                      "include": ["documents", "metadatas", "distances"]}
            if where_filter: params["where"] = where_filter
            try: results = self.collection.query(**params)
            except: continue

            for i in range(len(results["ids"][0])):
                ps = results["ids"][0][i]
                sim = 1 - results["distances"][0][i]
                meta = results["metadatas"][0][i]
                if ps not in candidates:
                    candidates[ps] = {"scores": [], "metadata": meta, "skills_matched": [], "skill_scores": {}}
                candidates[ps]["scores"].append(sim)
                candidates[ps]["skills_matched"].append(skill)
                candidates[ps]["skill_scores"][skill] = round(sim, 4)
        return candidates

    def rank_results(self, candidates, total_skills, n_results=15):
        ranked = []
        for ps, data in candidates.items():
            avg = sum(data["scores"]) / len(data["scores"])
            unique = len(set(data["skills_matched"]))
            coverage = unique / max(total_skills, 1)
            score = avg * (1 + coverage * 0.5)
            if unique == total_skills and total_skills > 1: score *= 1.2
            m = data["metadata"]
            ranked.append({
                "ps_number": ps, "title": m.get("title",""), "description": m.get("description",""),
                "category": m.get("category",""), "theme": m.get("theme",""),
                "organization": m.get("organization",""), "ideas_count": m.get("ideas_count",""),
                "deadline": m.get("deadline",""), "match_score": round(min(score,1.0)*100, 1),
                "skills_matched": list(set(data["skills_matched"])),
                "skill_scores": data["skill_scores"], "coverage": round(coverage*100, 1),
            })
        ranked.sort(key=lambda x: x["match_score"], reverse=True)
        return ranked[:n_results]

    async def explain_results(self, query, skills, results):
        if not self.gemini_client or not results:
            for r in results:
                r["explanation"] = f"Matches {len(r['skills_matched'])} skill(s): {', '.join(r['skills_matched'])}"
            return results
        top = results[:10]
        rtxt = "\n".join([f"{i+1}. [{r['ps_number']}] {r['title']} ({r['theme']})\n   {r['description'][:150]}..."
                          for i, r in enumerate(top)])
        prompt = f"""For each SIH problem statement, explain in 1-2 sentences WHY it matches the user's skills.
User query: "{query}" | Skills: {json.dumps(skills)}
Problem statements:\n{rtxt}
Return JSON array: [{{"ps_number":"...","explanation":"..."}}]"""
        try:
            resp = self.gemini_client.models.generate_content(model="gemini-2.0-flash", contents=prompt)
            text = resp.text.strip()
            if "[" in text:
                exps = json.loads(text[text.index("["):text.rindex("]")+1])
                emap = {e["ps_number"]: e["explanation"] for e in exps}
                for r in results:
                    r["explanation"] = emap.get(r["ps_number"],
                        f"Matches {len(r['skills_matched'])} skill(s): {', '.join(r['skills_matched'])}")
        except:
            for r in results:
                r["explanation"] = f"Matches {len(r['skills_matched'])} skill(s): {', '.join(r['skills_matched'])}"
        return results

    async def search(self, query, n_results=15, category=None, theme=None):
        print(f"\n🔍 Search: '{query}'")
        skills = await self.parse_skills(query)
        print(f"  📋 Skills: {skills}")
        candidates = self.multi_skill_search(skills, n_results, category, theme)
        print(f"  🔎 {len(candidates)} candidates")
        ranked = self.rank_results(candidates, len(skills), n_results)
        explained = await self.explain_results(query, skills, ranked)
        return {"query": query, "parsed_skills": skills, "results": explained, "total_in_db": self.collection.count()}

    def get_all_themes(self):
        data = self.collection.get(include=["metadatas"])
        return sorted({m["theme"] for m in data["metadatas"] if m.get("theme")})

    def get_all_categories(self):
        data = self.collection.get(include=["metadatas"])
        return sorted({m["category"] for m in data["metadatas"] if m.get("category")})

    def get_stats(self):
        data = self.collection.get(include=["metadatas"])
        themes, cats, orgs = {}, {}, set()
        for m in data["metadatas"]:
            t, c = m.get("theme","?"), m.get("category","?")
            themes[t] = themes.get(t,0)+1; cats[c] = cats.get(c,0)+1; orgs.add(m.get("organization",""))
        return {"total_problems": self.collection.count(), "themes": dict(sorted(themes.items(), key=lambda x:-x[1])),
                "categories": cats, "organizations": len(orgs)}
