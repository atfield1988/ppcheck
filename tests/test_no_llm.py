"""STRICT NO-LLM: 생성형 AI·임베딩·외부 OCR 패키지가 의존성이나 import 에 들어오면 실패한다."""
from __future__ import annotations

import json
import re

BANNED = ["openai", "anthropic", "google.generativeai", "google-generativeai", "google-genai", "vertexai", "ollama", "vllm", "transformers", "torch", "tensorflow", "sentence_transformers", "sentence-transformers", "langchain", "llama_index", "llama-index", "llama_cpp", "cohere", "mistralai", "huggingface_hub", "litellm", "paddleocr", "easyocr", "pytesseract", "boto3", "azure"]
IMPORT = re.compile(r"^\s*(?:from|import)\s+([\w.]+)", re.M)


def test_python_dependencies_and_imports(repo_root):
    requirements = (repo_root / "backend" / "requirements.txt").read_text(encoding="utf-8").lower()
    names = {re.split(r"[=<>!~\[ ]", line.strip())[0] for line in requirements.splitlines() if line.strip() and not line.startswith("#")}
    assert not names & {name.lower() for name in BANNED}
    assert all("==" in line for line in requirements.splitlines() if line.strip() and not line.startswith("#"))
    for path in [*(repo_root / "backend" / "app").rglob("*.py"), *(repo_root / "scripts").glob("*.py")]:
        for module in IMPORT.findall(path.read_text(encoding="utf-8")):
            assert not any(module == name or module.startswith(name + ".") for name in BANNED), f"{path}: {module}"


def test_frontend_dependencies(repo_root):
    package = json.loads((repo_root / "frontend" / "package.json").read_text(encoding="utf-8"))
    names = {*package.get("dependencies", {}), *package.get("devDependencies", {})}
    assert not [name for name in names if any(word in name.lower() for word in ("openai", "anthropic", "langchain", "generative", "ollama", "llm", "transformers"))]
    assert package["dependencies"]["react"].lstrip("^~").startswith("18.")
