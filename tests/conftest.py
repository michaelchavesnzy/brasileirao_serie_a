"""Fixtures dos testes. Nenhum teste chama a API real.

As respostas simuladas vêm do gerador de temporada fictícia (app/demo.py),
que produz JSON no mesmo formato dos endpoints da football-data.org.
"""

import asyncio

import pytest

from app.config import Settings
from app.data import DataService, montar_dataset
from app.demo import gerar_temporada


@pytest.fixture
def raw():
    """Temporada com 10 rodadas jogadas de 38."""
    return gerar_temporada(seed=3, rodadas_jogadas=10)


@pytest.fixture
def dataset(raw):
    return montar_dataset(raw)


@pytest.fixture
def settings():
    return Settings(api_url="https://api.example.test/v4/", api_token="token-de-teste")


@pytest.fixture
def servico(settings):
    """Fábrica de DataService com um fetcher que conta as chamadas."""
    def fabrica(raw_data, chamadas=None):
        async def fetcher():
            if chamadas is not None:
                chamadas.append(1)
            return raw_data
        return DataService(settings, fetcher=fetcher)
    return fabrica


def carregar(servico):
    return asyncio.run(servico.get())
