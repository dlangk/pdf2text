"""AI-powered summarization using Claude API."""

from typing import Any

import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import get_settings

SUMMARY_PROMPT = """You are an expert research paper analyst. Analyze the following research paper content and provide:

1. A concise summary (2-3 paragraphs) capturing the main contributions and findings
2. A list of 3-5 key findings or takeaways
3. The publication date of the paper

Respond in the following exact format (valid YAML):

summary: |
  <Your 2-3 paragraph summary here>

key_findings:
  - "<Finding 1>"
  - "<Finding 2>"
  - "<Finding 3>"

title: "<Extracted or inferred paper title>"

authors:
  - "<Author 1>"
  - "<Author 2>"

publication_date: "YYYY-MM-DD"

IMPORTANT:
- Use proper YAML formatting
- Escape any special characters in strings
- The summary should use the literal block scalar (|) for multiline text
- Each key finding should be a quoted string
- For publication_date, extract from submission date, publication date, arxiv date, or conference year. Use format YYYY-MM-DD. If only year is known, use YYYY-01-01. If unknown, use "unknown".

Paper content:

{content}"""


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=60),
    retry=retry_if_exception_type((anthropic.RateLimitError, anthropic.APIConnectionError)),
)
def summarize_content(content: str, api_key: str) -> dict[str, Any]:
    """Generate a summary of the paper content using Claude.

    Args:
        content: The paper content to summarize (markdown).
        api_key: Anthropic API key.

    Returns:
        Dictionary with summary, key_findings, title, and authors.

    Raises:
        RuntimeError: If summarization fails after retries.
    """
    settings = get_settings()

    # Truncate content if too long (Claude has context limits)
    max_chars = 150000  # ~37k tokens, leaving room for prompt and response
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n[Content truncated...]"

    client = anthropic.Anthropic(api_key=api_key)

    try:
        message = client.messages.create(
            model=settings.claude_model,
            max_tokens=settings.claude_max_tokens,
            messages=[
                {
                    "role": "user",
                    "content": SUMMARY_PROMPT.format(content=content),
                }
            ],
        )

        response_text = message.content[0].text

        # Strip markdown code block markers if present
        import re

        response_text = re.sub(r"^```ya?ml\s*\n?", "", response_text, flags=re.IGNORECASE)
        response_text = re.sub(r"\n?```\s*$", "", response_text)

        # Parse the YAML response
        import yaml

        try:
            result = yaml.safe_load(response_text)
            if not isinstance(result, dict):
                raise ValueError("Response is not a valid dictionary")

            # Ensure required fields exist
            return {
                "summary": result.get("summary", ""),
                "key_findings": result.get("key_findings", []),
                "title": result.get("title", ""),
                "authors": result.get("authors", []),
                "publication_date": result.get("publication_date", "unknown"),
            }

        except yaml.YAMLError as e:
            # If YAML parsing fails, try to extract content manually
            return {
                "summary": response_text,
                "key_findings": [],
                "title": "",
                "authors": [],
                "publication_date": "unknown",
            }

    except anthropic.APIError as e:
        raise RuntimeError(f"Claude API error: {e}") from e
