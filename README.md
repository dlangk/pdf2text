# pdf2text

Extract text from research papers, clean it, and generate AI summaries.

## Installation

```bash
uv venv
uv pip install -e .
```

## Usage

```bash
# Initialize state from PDFs
pdf2text init

# Check status
pdf2text status

# Run full pipeline
pdf2text run

# Or run individual steps
pdf2text extract
pdf2text trim
pdf2text summarize
```

## Configuration

Create a `.env` file with:

```
ANTHROPIC_API_KEY=sk-ant-api03-...
```
