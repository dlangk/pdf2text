"""YAML frontmatter handling for markdown files."""

import re
from typing import Any

import yaml


def add_frontmatter(content: str, metadata: dict[str, Any]) -> str:
    """Add YAML frontmatter to markdown content.

    Args:
        content: Markdown content (without existing frontmatter).
        metadata: Dictionary of metadata to include.

    Returns:
        Markdown content with YAML frontmatter prepended.
    """
    # Remove existing frontmatter if present
    content = re.sub(r"^---\n.*?\n---\n*", "", content, flags=re.DOTALL)

    frontmatter = yaml.dump(metadata, default_flow_style=False, allow_unicode=True, sort_keys=False)
    return f"---\n{frontmatter}---\n\n{content}"


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from markdown content.

    Args:
        content: Markdown content with optional frontmatter.

    Returns:
        Tuple of (metadata dict, body content without frontmatter).
    """
    match = re.match(r"^---\n(.*?)\n---\n*(.*)", content, flags=re.DOTALL)

    if match:
        frontmatter_str = match.group(1)
        body = match.group(2)
        try:
            metadata = yaml.safe_load(frontmatter_str) or {}
        except yaml.YAMLError:
            metadata = {}
        return metadata, body

    return {}, content


def update_frontmatter(content: str, new_metadata: dict[str, Any]) -> str:
    """Update frontmatter in markdown content, preserving body.

    Args:
        content: Markdown content with optional existing frontmatter.
        new_metadata: New metadata to set (replaces existing).

    Returns:
        Markdown content with updated frontmatter.
    """
    _, body = parse_frontmatter(content)
    return add_frontmatter(body, new_metadata)
