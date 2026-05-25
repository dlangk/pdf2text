"""Content trimming to remove references and tables."""

import re


def trim_content(content: str) -> str:
    """Remove references section and tables from markdown content.

    Args:
        content: Raw markdown content.

    Returns:
        Cleaned markdown content.
    """
    # Remove existing YAML frontmatter if present
    content = re.sub(r"^---\n.*?\n---\n", "", content, flags=re.DOTALL)

    # Remove references section (common headers)
    # Match "References", "Bibliography", "Works Cited" etc. and everything after
    references_patterns = [
        r"\n#+\s*References\s*\n.*",
        r"\n#+\s*Bibliography\s*\n.*",
        r"\n#+\s*Works Cited\s*\n.*",
        r"\n#+\s*Literature\s*\n.*",
        r"\n\*\*References\*\*\s*\n.*",
        r"\nReferences\n-+\n.*",
    ]

    for pattern in references_patterns:
        content = re.sub(pattern, "", content, flags=re.DOTALL | re.IGNORECASE)

    # Remove markdown tables (lines starting with |)
    lines = content.split("\n")
    filtered_lines = []
    in_table = False

    for line in lines:
        stripped = line.strip()

        # Detect table start/continuation
        if stripped.startswith("|") and stripped.endswith("|"):
            in_table = True
            continue

        # Table separator line (|---|---|)
        if in_table and re.match(r"^\|[-:\s|]+\|$", stripped):
            continue

        # Exit table mode on non-table line
        if in_table and not stripped.startswith("|"):
            in_table = False

        if not in_table:
            filtered_lines.append(line)

    content = "\n".join(filtered_lines)

    # Remove figure captions and image references
    content = re.sub(r"!\[.*?\]\(.*?\)", "", content)
    content = re.sub(r"Figure \d+[.:][^\n]*\n?", "", content, flags=re.IGNORECASE)

    # Remove excessive blank lines (more than 2 consecutive)
    content = re.sub(r"\n{4,}", "\n\n\n", content)

    # Remove leading/trailing whitespace
    content = content.strip()

    return content
