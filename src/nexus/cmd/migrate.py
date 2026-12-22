from pathlib import Path

from alembic.config import Config

from alembic import command
from nexus.shared.config import get_settings


def build_alembic_config(config_path: Path | None) -> Config:
    """Build an Alembic Config pointing at the repo root ini/scripts and settings DB URL."""
    repo_root = Path(__file__).resolve().parents[3]
    resolved_path = config_path or (repo_root / "alembic.ini")
    cfg = Config(str(resolved_path))
    if not cfg.get_main_option("script_location"):
        cfg.set_main_option("script_location", str(repo_root / "alembic"))

    settings = get_settings()
    database_url = getattr(settings, "database_url", None)
    if database_url:
        url_str = str(database_url)
        # Normalize async drivers for synchronous Alembic runners if needed.
        if url_str.startswith("postgresql+asyncpg://"):
            url_str = "postgresql+psycopg://" + url_str.removeprefix("postgresql+asyncpg://")
        cfg.set_main_option("sqlalchemy.url", url_str)
    return cfg


def run_migrate(
    *,
    action: str,
    revision: str,
    message: str | None,
    config_path: Path | None,
) -> int:
    """Execute an Alembic migration subcommand."""
    cfg = build_alembic_config(config_path)
    match action:
        case "upgrade":
            command.upgrade(cfg, revision)
        case "downgrade":
            command.downgrade(cfg, revision)
        case "current":
            command.current(cfg)
        case "heads":
            command.heads(cfg)
        case "history":
            command.history(cfg)
        case "revision":
            command.revision(cfg, message=message, autogenerate=True)
        case _:
            raise ValueError(f"Unsupported migration action: {action}")
    return 0
