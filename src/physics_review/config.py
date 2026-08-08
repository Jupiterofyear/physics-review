import os
from dataclasses import dataclass, field

from physics_review import __version__


@dataclass(frozen=True)
class RuntimeConfig:
    ai_enabled: bool = False
    deepseek_api_key: str | None = field(default=None, repr=False)
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    numeric_precision_digits: int = 80
    wolfram_enabled: bool = False
    lean_project_dir: str = "lean_review"
    lean_audit_dir: str | None = None
    lean_lake_command: str = "lake"

    @classmethod
    def from_environment(cls) -> "RuntimeConfig":
        api_key = os.getenv("DEEPSEEK_API_KEY")
        enabled = _env_bool("AI_ENABLED", bool(api_key)) and bool(api_key)
        return cls(
            ai_enabled=enabled,
            deepseek_api_key=api_key,
            deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-v4-flash"),
            numeric_precision_digits=int(os.getenv("NUMERIC_PRECISION_DIGITS", "80")),
            wolfram_enabled=_env_bool("WOLFRAM_ENABLED", False),
            lean_project_dir=os.getenv("LEAN_PROJECT_DIR", "lean_review"),
            lean_audit_dir=os.getenv("LEAN_AUDIT_DIR") or None,
            lean_lake_command=os.getenv("LEAN_LAKE_COMMAND", "lake"),
        )

    def safe_summary(self) -> dict[str, str]:
        """Return configuration metadata suitable for an audit record."""
        return {
            "ai_enabled": str(self.ai_enabled).lower(),
            "ai_provider": "deepseek" if self.ai_enabled else "disabled",
            "deepseek_base_url": self.deepseek_base_url,
            "deepseek_model": self.deepseek_model,
            "numeric_precision_digits": str(self.numeric_precision_digits),
            "wolfram_enabled": "false",
            "lean_project_dir": self.lean_project_dir,
            "lean_audit_dir": self.lean_audit_dir or "default",
            "lean_lake_command": self.lean_lake_command,
        }

    @property
    def software_version(self) -> str:
        return __version__


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}
