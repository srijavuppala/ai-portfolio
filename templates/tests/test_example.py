"""Template unit tests. Copy this pattern for your actual test files."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# Example: testing a classifier module
# from src.classifier import classify_email


class TestExample:
    """Template test class showing patterns to use."""

    def test_basic_assertion(self):
        """Always passes — verifies test setup works."""
        assert True

    def test_with_fixture(self, sample_email):
        """Use fixtures from conftest.py."""
        assert sample_email["expected_category"] == "billing"
        assert "refund" in sample_email["subject"].lower()

    def test_mocked_llm_call(self, mock_openai_client):
        """Pattern: mock external API calls."""
        # Arrange
        response = mock_openai_client.chat.completions.create

        # Act (this would call your function)
        # result = await classify_email("test email", client=mock_openai_client)

        # Assert
        assert response is not None
        # assert result.category == "billing"

    @pytest.mark.asyncio
    async def test_async_function(self, mock_openai_client):
        """Pattern: test async functions with pytest-asyncio."""
        result = await mock_openai_client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role": "user", "content": "hi"}]
        )
        assert result.choices[0].message.content == "Mocked response"

    def test_database_operations(self, tmp_db):
        """Pattern: test database logic with temporary DB."""
        import sqlite3

        conn = sqlite3.connect(tmp_db)
        conn.execute("CREATE TABLE test (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("INSERT INTO test (name) VALUES ('hello')")
        conn.commit()

        cursor = conn.execute("SELECT name FROM test WHERE id = 1")
        row = cursor.fetchone()
        assert row[0] == "hello"
        conn.close()

    @pytest.mark.parametrize(
        "input_text,expected",
        [
            ("hello", "greeting"),
            ("goodbye", "farewell"),
            ("help", "request"),
        ],
    )
    def test_parametrized(self, input_text, expected):
        """Pattern: run same test with multiple inputs."""
        # Replace with your actual classification logic
        # assert classify(input_text) == expected
        assert isinstance(input_text, str)
        assert isinstance(expected, str)

    @pytest.mark.slow
    def test_real_llm_api(self):
        """Pattern: mark expensive tests as 'slow' to skip in CI."""
        # Only run with: pytest -m slow
        # Or skip in CI: pytest -m "not slow"
        pytest.skip("Requires real API key — run locally with -m slow")

    def test_error_handling(self):
        """Pattern: test that errors are handled gracefully."""
        with pytest.raises(ValueError):
            # Your function that should raise ValueError on bad input
            # bad_function(None)
            raise ValueError("This is expected")

    def test_json_output_parsing(self):
        """Pattern: test structured output parsing."""
        import json

        raw_output = '{"category": "billing", "confidence": 0.95}'
        parsed = json.loads(raw_output)
        assert parsed["category"] == "billing"
        assert 0 <= parsed["confidence"] <= 1
