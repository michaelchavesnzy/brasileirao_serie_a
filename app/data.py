"""Camada de dados: busca, transforma e mantém o campeonato em cache."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import polars as pl

from app import etl
from app.analytics.league import jogos_por_time
from app.config import Settings
from app.demo import gerar_temporada
from app.football_api import FootballApi

Fetcher = Callable[[], Awaitable[dict[str, dict[str, Any]]]]


@dataclass
class Dataset:
    competicao: dict[str, Any]
    classificacao: pl.DataFrame
    partidas: pl.DataFrame
    artilheiros: pl.DataFrame
    jogos: pl.DataFrame  # formato longo: uma linha por time por partida
    atualizado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    demo: bool = False

    @property
    def times(self) -> list[dict[str, Any]]:
        return self.classificacao.select("id_time", "nome", "sigla", "escudo").sort("nome").to_dicts()

    def time(self, id_time: int) -> dict[str, Any] | None:
        linha = self.classificacao.filter(pl.col("id_time") == id_time)
        return linha.to_dicts()[0] if linha.height else None


def montar_dataset(raw: dict[str, dict[str, Any]], demo: bool = False) -> Dataset:
    classificacao = etl.transform_standings(raw["standings"])
    partidas = etl.transform_matches(raw["matches"])
    return Dataset(
        competicao=etl.transform_competition(raw["competition"]),
        classificacao=classificacao,
        partidas=partidas,
        artilheiros=etl.transform_scorers(raw["scorers"]),
        jogos=jogos_por_time(partidas),
        demo=demo,
    )


class DataService:
    """Cache em memória com TTL. Requisições simultâneas compartilham uma carga."""

    def __init__(self, settings: Settings, fetcher: Fetcher | None = None):
        self.settings = settings
        self._fetcher = fetcher
        self._dataset: Dataset | None = None
        self._carregado_em = 0.0
        self._lock = asyncio.Lock()

    def _fetcher_padrao(self) -> Fetcher:
        if self.settings.demo:
            async def demo():
                return gerar_temporada()
            return demo
        return FootballApi(self.settings).fetch_all

    async def get(self) -> Dataset:
        if self._valido():
            return self._dataset  # type: ignore[return-value]
        async with self._lock:
            if self._valido():
                return self._dataset  # type: ignore[return-value]
            fetcher = self._fetcher or self._fetcher_padrao()
            raw = await fetcher()
            self._dataset = montar_dataset(raw, demo=self.settings.demo)
            self._carregado_em = time.monotonic()
            return self._dataset

    def _valido(self) -> bool:
        return (
            self._dataset is not None
            and time.monotonic() - self._carregado_em < self.settings.cache_ttl
        )

    def limpar(self) -> None:
        self._dataset = None
