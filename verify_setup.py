import sys
from importlib import import_module
from importlib.metadata import version
import requests

OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"
results = []

def check(label, fn):
    try:
        detail = fn()
        results.append((label, True))
        print(f"OK   {label}: {detail}")
    except Exception as exc:
        results.append((label, False))
        print(f"FAIL {label}: {exc}")

def ollama_models():
    r = requests.get(OLLAMA_TAGS_URL, timeout=5)
    r.raise_for_status()
    return [m["name"] for m in r.json().get("models", [])]

def check_ollama():
    return f"running, models: {ollama_models()}"

def check_mistral():
    models = ollama_models()
    if not any("mistral" in m.lower() for m in models):
        raise RuntimeError(f"'mistral' not found, run: ollama pull mistral (available: {models})")
    return "found"

def check_edgar():
    from config import EDGAR_COMPANY_TICKERS_URL, EDGAR_HEADERS
    r = requests.get(EDGAR_COMPANY_TICKERS_URL, headers=EDGAR_HEADERS, timeout=15)
    r.raise_for_status()
    return f"{len(r.json()):,} tickers available"

def check_embedding_model():
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("all-MiniLM-L6-v2")
    dim = model.get_embedding_dimension()
    assert model.encode(["hello world"]).shape == (1, dim)
    return f"dim={dim}"

def check_project_imports():
    for module in ["config", "tools.edgar_fetcher", "tools.xbrl_parser", "tools.text_parser", "tools.vector_store", "tools.kpi_store", "tools.numerical_comparator", "agents.graph"]:
        import_module(module)
    import_module("agents.graph").build_graph()
    return "all imports OK"

print(f"\nFinancial Doc Agent setup check\n{'=' * 60}")
check("Python", lambda: f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
for package in ["langgraph", "langchain-core", "chromadb", "sentence-transformers", "requests", "beautifulsoup4", "lxml", "streamlit", "pandas", "ollama"]:
    check(package, lambda: version(package))
check("Ollama service", check_ollama)
check("Mistral model", check_mistral)
check("EDGAR API", check_edgar)
check("Embedding model", check_embedding_model)
check("Project imports", check_project_imports)

passed = sum(1 for _, ok in results if ok)
print("=" * 60)
print(f"{passed}/{len(results)} checks passed")
if passed != len(results):
    print("Failed: " + ", ".join(label for label, ok in results if not ok))
    sys.exit(1)
print("Setup complete")
