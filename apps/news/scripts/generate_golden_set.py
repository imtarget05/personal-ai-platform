"""Utility to generate a golden test set for Ragas evaluation.

This script demonstrates a simple approach:
1. Load a few sample documents from `docs/data.json`.
2. For each document, ask an LLM (via Ollama) to generate 5 QA pairs.
3. Save the resulting list of {"question", "answer", "contexts", "ground_truth"} to
   `config/golden_set.json`.

The script is intentionally lightweight – it can be extended with richer prompting,
validation, or manual review steps as needed.
"""

import json
from pathlib import Path

import requests

# Adjust these paths as needed
DOCS_DATA = Path(__file__).parent.parent / "docs" / "data.json"
GOLDEN_PATH = Path(__file__).parent.parent / "config" / "golden_set.json"

# Ollama endpoint (must match Settings.ollama_url)
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:3b"


def generate_qa(document: str, n: int = 5) -> list[dict]:
    """Ask Ollama to generate `n` question‑answer pairs for a given document."""
    prompt = (
        f"Given the following Vietnamese tech article, generate {n} concise "
        f"question‑answer pairs. Return a JSON array where each element has "
        f"'question' and 'answer' fields.\n\nDocument:\n{document}"
    )
    response = requests.post(
        OLLAMA_URL,
        json={"model": MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.7}},
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()
    try:
        return json.loads(result.get("response", "[]"))
    except json.JSONDecodeError:
        return []


def main() -> None:
    # Load sample documents (fallback to empty list)
    try:
        docs = json.loads(DOCS_DATA.read_text(encoding="utf-8"))
    except Exception:
        docs = []

    golden_set = []
    for doc in docs[:5]:  # limit to a few docs for quick generation
        qa_pairs = generate_qa(doc.get("content", ""), n=5)
        for qa in qa_pairs:
            golden_set.append(
                {
                    "question": qa.get("question", ""),
                    "answer": qa.get("answer", ""),
                    "contexts": [doc.get("content", "")],
                    "ground_truth": qa.get("answer", ""),
                }
            )

    GOLDEN_PATH.write_text(json.dumps(golden_set, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Golden set written to {GOLDEN_PATH}, {len(golden_set)} samples.")


if __name__ == "__main__":
    main()