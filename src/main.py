from dotenv import load_dotenv

import os
import requests

load_dotenv()

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:2b")

messages = [
    {
        "role": "user",
        "content": "Halo selamat sore."
    }
]

payload = {
    "model": OLLAMA_MODEL,
    "messages": messages,
    "stream": False,
    "think": False,
    "option": {
        "temperature": 0.5
    }
}

response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600)

print(response.json())