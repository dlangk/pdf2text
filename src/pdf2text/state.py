"""JSON-based state management for pipeline tracking."""

import json
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any

from .config import get_settings


class Status(str, Enum):
    """Pipeline step status."""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class DocumentState:
    """State for a single document in the pipeline."""

    source: str
    extract: Status = Status.PENDING
    trim: Status = Status.PENDING
    summarize: Status = Status.PENDING
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "extract": self.extract.value,
            "trim": self.trim.value,
            "summarize": self.summarize.value,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentState":
        return cls(
            source=data["source"],
            extract=Status(data.get("extract", "pending")),
            trim=Status(data.get("trim", "pending")),
            summarize=Status(data.get("summarize", "pending")),
            error=data.get("error"),
        )


@dataclass
class State:
    """Pipeline state manager."""

    documents: dict[str, DocumentState] = field(default_factory=dict)
    _path: Path | None = field(default=None, repr=False)

    @classmethod
    def load(cls, path: Path | None = None) -> "State":
        """Load state from JSON file."""
        if path is None:
            path = get_settings().state_path

        state = cls(_path=path)

        if path.exists():
            with open(path) as f:
                data = json.load(f)
                for slug, doc_data in data.items():
                    state.documents[slug] = DocumentState.from_dict(doc_data)

        return state

    def save(self) -> None:
        """Save state to JSON file."""
        if self._path is None:
            self._path = get_settings().state_path

        data = {slug: doc.to_dict() for slug, doc in self.documents.items()}

        with open(self._path, "w") as f:
            json.dump(data, f, indent=2)

    def add_document(self, slug: str, source: str) -> DocumentState:
        """Add a new document to track."""
        if slug not in self.documents:
            self.documents[slug] = DocumentState(source=source)
        return self.documents[slug]

    def get_document(self, slug: str) -> DocumentState | None:
        """Get document state by slug."""
        return self.documents.get(slug)

    def update_status(self, slug: str, step: str, status: Status, error: str | None = None) -> None:
        """Update the status of a pipeline step for a document."""
        if slug not in self.documents:
            raise KeyError(f"Document '{slug}' not found in state")

        doc = self.documents[slug]
        if step == "extract":
            doc.extract = status
        elif step == "trim":
            doc.trim = status
        elif step == "summarize":
            doc.summarize = status
        else:
            raise ValueError(f"Unknown step: {step}")

        doc.error = error
        self.save()

    def reset_document(self, slug: str, step: str | None = None) -> None:
        """Reset a document to pending status."""
        if slug not in self.documents:
            raise KeyError(f"Document '{slug}' not found in state")

        doc = self.documents[slug]
        doc.error = None

        if step is None or step == "extract":
            doc.extract = Status.PENDING
        if step is None or step == "trim":
            doc.trim = Status.PENDING
        if step is None or step == "summarize":
            doc.summarize = Status.PENDING

        self.save()

    def get_documents_by_status(self, step: str, status: Status) -> list[str]:
        """Get slugs of documents with a specific status for a step."""
        results = []
        for slug, doc in self.documents.items():
            doc_status = getattr(doc, step, None)
            if doc_status == status:
                results.append(slug)
        return results

    def summary(self) -> dict[str, dict[str, int]]:
        """Get summary counts by step and status."""
        summary: dict[str, dict[str, int]] = {
            "extract": {"pending": 0, "completed": 0, "failed": 0},
            "trim": {"pending": 0, "completed": 0, "failed": 0},
            "summarize": {"pending": 0, "completed": 0, "failed": 0},
        }

        for doc in self.documents.values():
            summary["extract"][doc.extract.value] += 1
            summary["trim"][doc.trim.value] += 1
            summary["summarize"][doc.summarize.value] += 1

        return summary
