"""Advanced mocking patterns for LLM-powered projects.

Copy relevant patterns into your test files. These show how to mock:
- OpenAI sync and async clients
- Anthropic clients
- Multiple LLM calls in sequence
- JSON parsing failures
- Rate limit errors
- Empty/invalid responses
"""

from unittest.mock import AsyncMock, MagicMock, patch
import json
import pytest


class TestMockOpenAI:
    """Patterns for mocking OpenAI API calls."""

    @pytest.mark.asyncio
    async def test_mock_openai_chat_completion(self):
        """Mock a single OpenAI chat completion call."""
        with patch("openai.AsyncOpenAI") as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client

            # Setup the mock response
            mock_response = MagicMock()
            mock_response.choices = [
                MagicMock(
                    message=MagicMock(content='{"category": "billing", "confidence": 0.95}'),
                    finish_reason="stop",
                )
            ]
            mock_response.usage = MagicMock(
                prompt_tokens=50, completion_tokens=20, total_tokens=70
            )
            mock_response.model = "gpt-4o-mini"

            mock_client.chat.completions.create = AsyncMock(return_value=mock_response)

            # Your function call here
            # result = await classify_email("Refund please", client=mock_client)
            # assert result.category == "billing"

            # Verify the call was made with expected params
            mock_client.chat.completions.create.assert_called_once()
            call_kwargs = mock_client.chat.completions.create.call_args.kwargs
            assert call_kwargs["model"] == "gpt-4o-mini"
            assert "messages" in call_kwargs

    def test_mock_openai_with_context_manager(self):
        """Mock using context manager for cleaner code."""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(
                message=MagicMock(content="This is the answer"),
                finish_reason="stop",
            )
        ]

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = mock_response

            # result = generate_answer("What is AI?")
            # assert result == "This is the answer"

    def test_mock_sequential_calls(self):
        """Mock multiple sequential calls with different responses."""
        mock_response_1 = MagicMock()
        mock_response_1.choices = [MagicMock(message=MagicMock(content="Step 1 result"))]

        mock_response_2 = MagicMock()
        mock_response_2.choices = [MagicMock(message=MagicMock(content="Step 2 result"))]

        mock_responses = [mock_response_1, mock_response_2]

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.chat.completions.create.side_effect = mock_responses

            # Call your function that makes 2 LLM calls
            # result = multi_step_pipeline("input")
            # assert result == "Step 2 result"

            assert mock_client.return_value.chat.completions.create.call_count == 2

    def test_mock_json_parsing_failure(self):
        """Test graceful handling of invalid JSON from LLM."""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(
                message=MagicMock(content="This is not valid JSON"),
                finish_reason="stop",
            )
        ]

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = mock_response

            # Your function should handle this gracefully
            # with pytest.raises(JSONParseError):
            #     parse_structured_output("test")

    def test_mock_rate_limit_error(self):
        """Test handling of OpenAI rate limit errors."""
        from openai import RateLimitError

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.chat.completions.create.side_effect = RateLimitError(
                "Rate limit exceeded",
                response=MagicMock(status_code=429),
                body=MagicMock(message="Rate limit exceeded"),
            )

            # Your function should retry or fallback
            # with pytest.raises(RateLimitError):
            #     generate_answer("test")

    def test_mock_empty_response(self):
        """Test handling of empty/None content."""
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(
                message=MagicMock(content=None),
                finish_reason="stop",
            )
        ]

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.chat.completions.create.return_value = mock_response

            # Your function should handle empty content
            # result = generate_answer("test")
            # assert result == "" or result is None

    def test_mock_embedding(self):
        """Mock OpenAI embedding API call."""
        mock_response = MagicMock()
        mock_response.data = [
            MagicMock(embedding=[0.1, 0.2, 0.3] * 512)  # 1536-dim vector
        ]
        mock_response.usage = MagicMock(total_tokens=10)

        with patch("openai.OpenAI") as mock_client:
            mock_client.return_value.embeddings.create.return_value = mock_response

            # embeddings = get_embeddings(["test text"])
            # assert len(embeddings[0]) == 1536


class TestMockAnthropic:
    """Patterns for mocking Anthropic API calls."""

    def test_mock_anthropic_message(self):
        """Mock Anthropic message completion."""
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="Anthropic response")]
        mock_response.usage = MagicMock(input_tokens=10, output_tokens=5)
        mock_response.model = "claude-3-haiku-20240307"

        with patch("anthropic.Anthropic") as mock_client:
            mock_client.return_value.messages.create.return_value = mock_response

            # result = generate_with_anthropic("Hello")
            # assert result == "Anthropic response"


class TestMockSlack:
    """Patterns for mocking Slack webhook calls."""

    def test_mock_slack_webhook(self):
        """Mock Slack incoming webhook."""
        import httpx

        with patch("httpx.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200, text="ok")

            # send_slack_alert("Test message", webhook_url="https://hooks.slack.com/...")
            # mock_post.assert_called_once()

    def test_mock_slack_failure(self):
        """Test handling of Slack webhook failure."""
        import httpx

        with patch("httpx.post") as mock_post:
            mock_post.return_value = MagicMock(
                status_code=500, text="Internal Server Error"
            )

            # Your function should log the error but not crash
            # send_slack_alert("Test message")
            # Should log error, not raise exception
