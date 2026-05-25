"""CLI interface for PDF text extraction pipeline."""

from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.table import Table
from slugify import slugify

from .config import get_settings
from .state import State, Status
from .extractor import extract_pdf
from .processors import trim_content, add_frontmatter, parse_frontmatter, update_frontmatter
from .summarizer import summarize_content

app = typer.Typer(
    name="pdf2text",
    help="Extract text from research papers, clean it, and generate AI summaries.",
    no_args_is_help=True,
)
console = Console()


def make_slug(pdf_path: Path) -> str:
    """Create a slug from a PDF filename."""
    return slugify(pdf_path.stem, lowercase=True)


@app.command()
def init() -> None:
    """Scan pdfs/ directory and register documents in state.json."""
    settings = get_settings()
    state = State.load()

    pdf_files = list(settings.pdfs_path.glob("*.pdf"))

    if not pdf_files:
        console.print(f"[yellow]No PDF files found in {settings.pdfs_path}[/yellow]")
        raise typer.Exit(1)

    new_count = 0
    existing_count = 0

    for pdf_path in pdf_files:
        slug = make_slug(pdf_path)
        relative_path = str(pdf_path.relative_to(settings.project_root))

        if slug in state.documents:
            existing_count += 1
        else:
            state.add_document(slug, relative_path)
            new_count += 1
            console.print(f"  [green]+[/green] {slug}")

    state.save()

    console.print(
        f"\n[bold]Registered {new_count} new documents[/bold] "
        f"({existing_count} already tracked, {len(state.documents)} total)"
    )


@app.command()
def status() -> None:
    """Show pipeline progress for all documents."""
    state = State.load()

    if not state.documents:
        console.print("[yellow]No documents registered. Run 'pdf2text init' first.[/yellow]")
        raise typer.Exit(1)

    # Summary table
    summary = state.summary()
    summary_table = Table(title="Pipeline Summary")
    summary_table.add_column("Step", style="cyan")
    summary_table.add_column("Pending", justify="right")
    summary_table.add_column("Completed", justify="right", style="green")
    summary_table.add_column("Failed", justify="right", style="red")

    for step in ["extract", "trim", "summarize"]:
        summary_table.add_row(
            step.capitalize(),
            str(summary[step]["pending"]),
            str(summary[step]["completed"]),
            str(summary[step]["failed"]),
        )

    console.print(summary_table)
    console.print()

    # Document table
    doc_table = Table(title="Documents")
    doc_table.add_column("Slug", style="cyan", max_width=40)
    doc_table.add_column("Extract", justify="center")
    doc_table.add_column("Trim", justify="center")
    doc_table.add_column("Summarize", justify="center")
    doc_table.add_column("Error", style="red", max_width=30)

    status_icons = {
        Status.PENDING: "[dim]-[/dim]",
        Status.COMPLETED: "[green]✓[/green]",
        Status.FAILED: "[red]✗[/red]",
    }

    for slug, doc in sorted(state.documents.items()):
        doc_table.add_row(
            slug[:40],
            status_icons[doc.extract],
            status_icons[doc.trim],
            status_icons[doc.summarize],
            (doc.error or "")[:30],
        )

    console.print(doc_table)


@app.command()
def extract(
    slug: Annotated[Optional[str], typer.Argument(help="Document slug to extract")] = None,
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Re-process completed items")
    ] = False,
) -> None:
    """Extract text from PDFs to raw markdown."""
    settings = get_settings()
    state = State.load()

    if slug:
        slugs = [slug]
        if slug not in state.documents:
            console.print(f"[red]Document '{slug}' not found in state[/red]")
            raise typer.Exit(1)
    else:
        slugs = list(state.documents.keys())

    processed = 0
    skipped = 0
    failed = 0

    for s in slugs:
        doc = state.documents[s]

        if doc.extract == Status.COMPLETED and not force:
            skipped += 1
            continue

        console.print(f"[cyan]Extracting:[/cyan] {s}")

        try:
            pdf_path = settings.project_root / doc.source
            output_path = settings.raw_path / f"{s}.md"

            markdown = extract_pdf(pdf_path)

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(markdown)

            state.update_status(s, "extract", Status.COMPLETED)
            console.print(
                f"  [green]✓[/green] Saved to {output_path.relative_to(settings.project_root)}"
            )
            processed += 1

        except Exception as e:
            state.update_status(s, "extract", Status.FAILED, str(e))
            console.print(f"  [red]✗[/red] {e}")
            failed += 1

    console.print(
        f"\n[bold]Extraction complete:[/bold] {processed} processed, {skipped} skipped, {failed} failed"
    )


@app.command()
def trim(
    slug: Annotated[Optional[str], typer.Argument(help="Document slug to trim")] = None,
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Re-process completed items")
    ] = False,
) -> None:
    """Clean extracted markdown and add frontmatter."""
    settings = get_settings()
    state = State.load()

    if slug:
        slugs = [slug]
        if slug not in state.documents:
            console.print(f"[red]Document '{slug}' not found in state[/red]")
            raise typer.Exit(1)
    else:
        slugs = list(state.documents.keys())

    processed = 0
    skipped = 0
    failed = 0

    for s in slugs:
        doc = state.documents[s]

        if doc.trim == Status.COMPLETED and not force:
            skipped += 1
            continue

        if doc.extract != Status.COMPLETED:
            console.print(f"[yellow]Skipping {s}:[/yellow] extraction not complete")
            skipped += 1
            continue

        console.print(f"[cyan]Trimming:[/cyan] {s}")

        try:
            input_path = settings.raw_path / f"{s}.md"
            output_path = settings.trimmed_path / f"{s}.md"

            if not input_path.exists():
                raise FileNotFoundError(f"Raw file not found: {input_path}")

            content = input_path.read_text()
            trimmed = trim_content(content)

            # Add frontmatter with basic metadata
            frontmatter = {
                "title": "",  # Will be extracted if possible
                "authors": [],
                "source_file": Path(doc.source).name,
            }
            final_content = add_frontmatter(trimmed, frontmatter)

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(final_content)

            state.update_status(s, "trim", Status.COMPLETED)
            console.print(
                f"  [green]✓[/green] Saved to {output_path.relative_to(settings.project_root)}"
            )
            processed += 1

        except Exception as e:
            state.update_status(s, "trim", Status.FAILED, str(e))
            console.print(f"  [red]✗[/red] {e}")
            failed += 1

    console.print(
        f"\n[bold]Trimming complete:[/bold] {processed} processed, {skipped} skipped, {failed} failed"
    )


@app.command()
def summarize(
    slug: Annotated[Optional[str], typer.Argument(help="Document slug to summarize")] = None,
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Re-process completed items")
    ] = False,
) -> None:
    """Generate AI summaries for trimmed documents."""
    settings = get_settings()
    state = State.load()

    if not settings.anthropic_api_key:
        console.print("[red]ANTHROPIC_API_KEY not set in environment or .env file[/red]")
        raise typer.Exit(1)

    if slug:
        slugs = [slug]
        if slug not in state.documents:
            console.print(f"[red]Document '{slug}' not found in state[/red]")
            raise typer.Exit(1)
    else:
        slugs = list(state.documents.keys())

    processed = 0
    skipped = 0
    failed = 0

    for s in slugs:
        doc = state.documents[s]

        if doc.summarize == Status.COMPLETED and not force:
            skipped += 1
            continue

        if doc.trim != Status.COMPLETED:
            console.print(f"[yellow]Skipping {s}:[/yellow] trimming not complete")
            skipped += 1
            continue

        console.print(f"[cyan]Summarizing:[/cyan] {s}")

        try:
            input_path = settings.trimmed_path / f"{s}.md"
            output_path = settings.final_path / f"{s}.md"

            if not input_path.exists():
                raise FileNotFoundError(f"Trimmed file not found: {input_path}")

            content = input_path.read_text()
            frontmatter, body = parse_frontmatter(content)

            # Generate summary
            summary_data = summarize_content(body, settings.anthropic_api_key.get_secret_value())

            # Update frontmatter with summary
            frontmatter.update(summary_data)
            final_content = update_frontmatter(content, frontmatter)

            # Build new filename from publication_date and title
            title = summary_data.get("title", "").strip()
            pub_date = summary_data.get("publication_date", "unknown")

            if title:
                # Remove special characters, replace spaces with underscores
                import re

                clean_title = re.sub(r"[^\w\s-]", "", title)
                clean_title = re.sub(r"\s+", "_", clean_title).lower()
                clean_title = clean_title[:100]  # Limit length

                # Build filename with date prefix
                if pub_date and pub_date != "unknown":
                    new_basename = f"{pub_date}_{clean_title}"
                else:
                    new_basename = clean_title

                output_path = settings.final_path / f"{new_basename}.md"

                # Rename the source PDF
                old_pdf_path = settings.project_root / doc.source
                new_pdf_path = old_pdf_path.parent / f"{new_basename}.pdf"
                if old_pdf_path.exists() and old_pdf_path != new_pdf_path:
                    old_pdf_path.rename(new_pdf_path)
                    # Update source in state
                    doc.source = str(new_pdf_path.relative_to(settings.project_root))
                    console.print(f"  [blue]→[/blue] Renamed PDF to {new_pdf_path.name}")
            else:
                output_path = settings.final_path / f"{s}.md"

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(final_content)

            state.update_status(s, "summarize", Status.COMPLETED)
            console.print(
                f"  [green]✓[/green] Saved to {output_path.relative_to(settings.project_root)}"
            )
            processed += 1

        except Exception as e:
            state.update_status(s, "summarize", Status.FAILED, str(e))
            console.print(f"  [red]✗[/red] {e}")
            failed += 1

    console.print(
        f"\n[bold]Summarization complete:[/bold] {processed} processed, {skipped} skipped, {failed} failed"
    )


@app.command()
def run(
    slug: Annotated[Optional[str], typer.Argument(help="Document slug to process")] = None,
    force: Annotated[
        bool, typer.Option("--force", "-f", help="Re-process completed items")
    ] = False,
) -> None:
    """Run the full pipeline (extract, trim, summarize)."""
    console.print("[bold]Running full pipeline...[/bold]\n")

    console.print("[bold cyan]Step 1/3: Extract[/bold cyan]")
    extract(slug=slug, force=force)

    console.print("\n[bold cyan]Step 2/3: Trim[/bold cyan]")
    trim(slug=slug, force=force)

    console.print("\n[bold cyan]Step 3/3: Summarize[/bold cyan]")
    summarize(slug=slug, force=force)

    console.print("\n[bold green]Pipeline complete![/bold green]")


@app.command()
def reset(
    slug: Annotated[str, typer.Argument(help="Document slug to reset")],
    step: Annotated[
        Optional[str], typer.Option("--step", "-s", help="Reset only this step")
    ] = None,
) -> None:
    """Reset a document to pending status."""
    state = State.load()

    if slug not in state.documents:
        console.print(f"[red]Document '{slug}' not found in state[/red]")
        raise typer.Exit(1)

    valid_steps = {"extract", "trim", "summarize"}
    if step and step not in valid_steps:
        console.print(f"[red]Invalid step '{step}'. Must be one of: {', '.join(valid_steps)}[/red]")
        raise typer.Exit(1)

    state.reset_document(slug, step)

    if step:
        console.print(f"[green]Reset '{slug}' step '{step}' to pending[/green]")
    else:
        console.print(f"[green]Reset '{slug}' all steps to pending[/green]")


if __name__ == "__main__":
    app()
