"""Project configuration."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING")
LANGSMITH_ENDPOINT = os.getenv("LANGSMITH_ENDPOINT")
LANGSMITH_API_KEY = os.getenv("LANGSMITH_API_KEY")
LANGSMITH_AGENT_ENVIRONMENT = os.getenv("LANGSMITH_AGENT_ENVIRONMENT")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


# Model Configuration
LLM_MODEL_NAME = "gpt-4.1-mini"
TEMPERATURE = 0.0
EMBEDDING_MODEL_NAME = "text-embedding-3-small"

# The Playwright framework that receives the generated scripts.
PLAYWRIGHT_DIR = Path(__file__).resolve().parent.parent / "playwright"
