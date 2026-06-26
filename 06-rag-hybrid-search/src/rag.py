"""RAG: retrieve → generate grounded answer with citations."""
import os, json
from openai import OpenAI
from retriever import retrieve
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def answer(question: str, top_k: int = 4) -> dict:
    chunks = retrieve(question, top_k)
    if not chunks:
        return {"answer": "No relevant documents found.", "sources": [], "confidence": 0.0}

    context = "\n\n".join([f"[Source {i+1}: {c['source']}]\n{c['text']}" for i, c in enumerate(chunks)])
    prompt = f"""Answer the question using ONLY the provided context. 
Cite sources as [Source N]. If the answer isn't in the context, say "I don't have enough information."

Context:
{context}

Question: {question}

Return JSON: {{"answer":"...","sources":["Source 1","Source 2"],"confidence":0.0-1.0,"grounded":true/false}}"""

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":prompt}],
        response_format={"type":"json_object"},
    )
    result = json.loads(r.choices[0].message.content)
    result["retrieved_chunks"] = [{"source": c["source"], "text": c["text"][:200]} for c in chunks]
    return result

if __name__ == "__main__":
    q = "How do I install the package?"
    result = answer(q)
    print(f"Q: {q}")
    print(f"A: {result['answer']}")
    print(f"Sources: {result['sources']}")
    print(f"Confidence: {result['confidence']}")
