from pathlib import Path
from typing import Self

from dotenv import load_dotenv
from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Load .env from the repo root: two levels above this file's directory
# (core/ -> data/ -> repo).
# python-dotenv expands variable references (e.g. $DB_PASSWORD) so
# composite values like DATABASE_URL=$USER:$PASSWORD@... work correctly.
# override=True means .env values take precedence over already-exported shell variables.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(ENV_FILE, override=True)


class DatabaseConfig(BaseSettings):
    """Database connection configuration loaded from environment variables.

    The application uses a single local SQLite database. Set ``DATABASE_PATH``
    to point at the database file (defaults to ``/home/philiph/dbs/elections.db``).
    The live database is kept on local disk and archived by ``core/backup.py``; an
    hourly restic job outside the repo carries the newest copy to B2.
    """

    model_config = SettingsConfigDict(extra="ignore")

    database_path: str = Field(
        default="/home/philiph/dbs/elections.db",
        validation_alias="DATABASE_PATH",
    )
    simulations_path: str = Field(
        default="/home/philiph/dbs/simulations/westminster-latest.npz",
        validation_alias="SIMULATIONS_PATH",
    )
    holyrood_simulations_path: str = Field(
        default="/home/philiph/dbs/simulations/holyrood-latest.npz",
        validation_alias="HOLYROOD_SIMULATIONS_PATH",
    )

    @model_validator(mode="after")
    def _simulation_files_differ(self) -> Self:
        """Keep each parliament's runs from replacing the other's raw simulations.

        Checked here, so that neither model can start with one file for both.

        Raises:
            ValueError: The two settings lead to one file, by a link or by name.
        """
        westminster = Path(self.simulations_path).resolve()
        if westminster == Path(self.holyrood_simulations_path).resolve():
            raise ValueError(
                "SIMULATIONS_PATH and HOLYROOD_SIMULATIONS_PATH must be different "
                f"files, but both are {westminster}"
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def url(self) -> str:
        """Return a SQLAlchemy SQLite connection URL for the configured path.

        Returns:
            str: Connection URL of the form ``sqlite:////absolute/path.db``.
        """
        return f"sqlite:///{self.database_path}"

    @classmethod
    def from_env(cls) -> "DatabaseConfig":
        """Load configuration from environment variables.

        Returns:
            DatabaseConfig: A new instance populated from the current environment.
        """
        return cls()


class NytCacheConfig(BaseSettings):
    """Where downloaded New York Times results JSON is cached.

    Set ``NYT_CACHE_DIR`` to choose the folder (defaults to
    ``/home/philiph/dbs/nyt-cache``, outside the repo, beside the live
    database). ``.env`` is loaded with ``override=True`` above, so a value
    there beats one exported in the shell.
    """

    model_config = SettingsConfigDict(extra="ignore")

    nyt_cache_dir: Path = Field(
        default=Path("/home/philiph/dbs/nyt-cache"),
        validation_alias="NYT_CACHE_DIR",
    )


# Resolved once at import, after .env has been loaded.
NYT_CACHE_DIR: Path = NytCacheConfig().nyt_cache_dir
