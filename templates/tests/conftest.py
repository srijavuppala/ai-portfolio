# Test Configuration & Shared Fixtures

import os
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Add src to path so tests can import modules
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))


@pytest.fixture(scope="session", autouse=True)
def env_setup():
    """Set test environment variables."""
    os.environ.setdefault("OPENAI_API_KEY", "sk-test-key")
    os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test-key")
    yield


@pytest.fixture
def mock_openai_response():
    """Mock a standard OpenAI chat completion response."""
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": "This is a mocked response.",
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        "model": "gpt-4o-mini",
    }


@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client for unit tests."""
    client = MagicMock()
    client.chat = MagicMock()
    client.chat.completions = MagicMock()
    client.chat.completions.create = AsyncMock(
        return_value=MagicMock(
            choices=[
                MagicMock(
                    message=MagicMock(content="Mocked response"),
                    finish_reason="stop",
                )
            ],
            usage=MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15),
            model="gpt-4o-mini",
        )
    )
    return client


@pytest.fixture
def mock_anthropic_response():
    """Mock Anthropic message response."""
    return MagicMock(
        content=[MagicMock(text="Mocked Anthropic response")],
        usage=MagicMock(input_tokens=10, output_tokens=5),
        model="claude-3-haiku-20240307",
    )


@pytest.fixture
def sample_email():
    """Sample email for testing classifiers."""
    return {
        "id": "test-001",
        "subject": "Refund request for order #12345",
        "body": "I need a refund for my order #12345. The product arrived damaged.",
        "expected_category": "billing",
    }


@pytest.fixture
def tmp_db(tmp_path):
    """Create a temporary SQLite database for testing."""
    db_path = tmp_path / "test.db"
    return str(db_path)


@pytest.fixture
def mock_slack_webhook():
    """Mock Slack webhook URL."""
    return "https://hooks.slack.com/services/FAKE/FAKE/FAKEFAKEFAKE"
