"""Configuração lida das variáveis de ambiente (ou do arquivo .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _bool(valor: str | None) -> bool:
    return (valor or "").strip().lower() in {"1", "true", "sim", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    api_url: str | None
    api_token: str | None
    competicao: str = "BSA"
    cache_ttl: int = 600
    limite_artilheiros: int = 30
    demo: bool = False

    @property
    def configurada(self) -> bool:
        return bool(self.api_url and self.api_token)


def get_settings() -> Settings:
    url = os.getenv("FOOTBALL_API_URL")
    if url and not url.endswith("/"):
        url += "/"
    return Settings(
        api_url=url,
        api_token=os.getenv("FOOTBALL_API_TOKEN"),
        competicao=os.getenv("FOOTBALL_COMPETITION", "BSA"),
        cache_ttl=int(os.getenv("CACHE_TTL_SECONDS", "600")),
        limite_artilheiros=int(os.getenv("SCORERS_LIMIT", "30")),
        demo=_bool(os.getenv("DEMO_MODE")),
    )
