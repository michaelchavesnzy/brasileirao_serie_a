"""Cliente assíncrono da API football-data.org v4."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.config import Settings


class FootballApiError(Exception):
    """Erro ao consultar a API, com mensagem pronta para exibir ao usuário."""


class FootballApi:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None):
        if not settings.configurada:
            raise FootballApiError(
                "Variáveis FOOTBALL_API_URL e FOOTBALL_API_TOKEN não configuradas."
            )
        self.settings = settings
        self._client = client or httpx.AsyncClient(timeout=20)
        self._headers = {"X-Auth-Token": settings.api_token or ""}

    async def _get(self, endpoint: str, params: dict | None = None) -> dict[str, Any]:
        url = f"{self.settings.api_url}{endpoint}"
        try:
            resp = await self._client.get(url, headers=self._headers, params=params)
        except httpx.HTTPError as exc:
            raise FootballApiError(f"Falha ao conectar na API ({endpoint}): {exc}") from exc

        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 429:
            try:
                detalhe = resp.json().get("message", "")
            except ValueError:
                detalhe = ""
            raise FootballApiError(f"Limite de requisições da API atingido. {detalhe}".strip())
        raise FootballApiError(f"Erro na API ({endpoint}): {resp.status_code} - {resp.text[:200]}")

    async def fetch_all(self) -> dict[str, dict[str, Any]]:
        """Busca os 4 recursos em paralelo e devolve os JSONs brutos."""
        comp = f"competitions/{self.settings.competicao}"
        competicao, classificacao, partidas, artilheiros = await asyncio.gather(
            self._get(comp),
            self._get(f"{comp}/standings"),
            self._get(f"{comp}/matches"),
            self._get(f"{comp}/scorers", {"limit": self.settings.limite_artilheiros}),
        )
        return {
            "competition": competicao,
            "standings": classificacao,
            "matches": partidas,
            "scorers": artilheiros,
        }
