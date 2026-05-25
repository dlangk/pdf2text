"""Configuration management using Pydantic settings."""

from pathlib import Path
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Paths (relative to project root)
    project_root: Path = Path(__file__).parent.parent.parent
    pdfs_dir: Path = Path("pdfs")
    output_dir: Path = Path("output")
    state_file: Path = Path("state.json")

    # API keys
    anthropic_api_key: SecretStr | None = None

    # Claude model settings
    claude_model: str = "claude-sonnet-4-20250514"
    claude_max_tokens: int = 4096

    @property
    def pdfs_path(self) -> Path:
        return self.project_root / self.pdfs_dir

    @property
    def output_path(self) -> Path:
        return self.project_root / self.output_dir

    @property
    def raw_path(self) -> Path:
        return self.output_path / "raw"

    @property
    def trimmed_path(self) -> Path:
        return self.output_path / "trimmed"

    @property
    def final_path(self) -> Path:
        return self.output_path / "final"

    @property
    def state_path(self) -> Path:
        return self.project_root / self.state_file


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
