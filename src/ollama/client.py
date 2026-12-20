import os
import requests
import time

from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = os.getenv('OLLAMA_URL')

OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3.5:2b')

TIMEOUT = 180

class LLMError(RuntimeError):
    pass

def chat(messages, model=None, timeout=TIMEOUT, temperature=0.3):
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperature,
        }
    }

    start = time.perf_counter()

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload,
            timeout=timeout
        )

        elapsed = time.perf_counter() - start

        response.raise_for_status()


        data = response.json()

    except requests.RequestException / ValueError:
        raise LLMError(

        )

    return {
        "answer": data["messages"]["content"],
        "model": model,
        "latency_ms": round(elapsed, 2),
    }