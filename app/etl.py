"""Transforma os JSONs da API em DataFrames Polars com nomes em português.

Cada função monta as linhas explicitamente (com ``.get``) e aplica um schema
fixo, para que campos nulos ou ausentes na API não quebrem os tipos.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import polars as pl

SCHEMA_CLASSIFICACAO = {
    "id_time": pl.Int64,
    "posicao": pl.Int64,
    "nome": pl.Utf8,
    "nome_completo": pl.Utf8,
    "sigla": pl.Utf8,
    "escudo": pl.Utf8,
    "pontos": pl.Int64,
    "jogos": pl.Int64,
    "vitorias": pl.Int64,
    "empates": pl.Int64,
    "derrotas": pl.Int64,
    "gm": pl.Int64,
    "gc": pl.Int64,
    "sg": pl.Int64,
}

SCHEMA_PARTIDAS = {
    "id_partida": pl.Int64,
    "status": pl.Utf8,
    "rodada": pl.Int64,
    "data": pl.Datetime("us", "UTC"),
    "id_casa": pl.Int64,
    "id_fora": pl.Int64,
    "gols_casa": pl.Int64,
    "gols_fora": pl.Int64,
    "vencedor": pl.Utf8,
}

SCHEMA_ARTILHEIROS = {
    "id_jogador": pl.Int64,
    "jogador": pl.Utf8,
    "nacionalidade": pl.Utf8,
    "posicao_jogador": pl.Utf8,
    "id_time": pl.Int64,
    "jogos": pl.Int64,
    "gols": pl.Int64,
    "assistencias": pl.Int64,
    "penaltis": pl.Int64,
}


def _data(valor: str | None) -> datetime | None:
    if not valor:
        return None
    return datetime.fromisoformat(valor.replace("Z", "+00:00"))


def transform_competition(raw: dict[str, Any]) -> dict[str, Any]:
    temporada = raw.get("currentSeason") or {}
    return {
        "nome": raw.get("name", "Campeonato Brasileiro Série A"),
        "codigo": raw.get("code", "BSA"),
        "emblema": raw.get("emblem"),
        "inicio": temporada.get("startDate"),
        "fim": temporada.get("endDate"),
        "rodada_atual": temporada.get("currentMatchday"),
        "campeao": (temporada.get("winner") or {}).get("shortName"),
    }


def transform_standings(raw: dict[str, Any]) -> pl.DataFrame:
    tabelas = raw.get("standings") or []
    total = next((t for t in tabelas if t.get("type") == "TOTAL"), tabelas[0] if tabelas else {})
    linhas = []
    for item in total.get("table", []):
        time = item.get("team") or {}
        linhas.append({
            "id_time": time.get("id"),
            "posicao": item.get("position"),
            "nome": time.get("shortName") or time.get("name"),
            "nome_completo": time.get("name"),
            "sigla": time.get("tla") or (time.get("shortName") or "???")[:3].upper(),
            "escudo": time.get("crest"),
            "pontos": item.get("points", 0),
            "jogos": item.get("playedGames", 0),
            "vitorias": item.get("won", 0),
            "empates": item.get("draw", 0),
            "derrotas": item.get("lost", 0),
            "gm": item.get("goalsFor", 0),
            "gc": item.get("goalsAgainst", 0),
            "sg": item.get("goalDifference", 0),
        })
    return pl.DataFrame(linhas, schema=SCHEMA_CLASSIFICACAO).sort("posicao")


def transform_matches(raw: dict[str, Any]) -> pl.DataFrame:
    linhas = []
    for m in raw.get("matches", []):
        placar = (m.get("score") or {}).get("fullTime") or {}
        linhas.append({
            "id_partida": m.get("id"),
            "status": m.get("status"),
            "rodada": m.get("matchday"),
            "data": _data(m.get("utcDate")),
            "id_casa": (m.get("homeTeam") or {}).get("id"),
            "id_fora": (m.get("awayTeam") or {}).get("id"),
            "gols_casa": placar.get("home"),
            "gols_fora": placar.get("away"),
            "vencedor": (m.get("score") or {}).get("winner"),
        })
    return pl.DataFrame(linhas, schema=SCHEMA_PARTIDAS).sort(["rodada", "data", "id_partida"])


def transform_scorers(raw: dict[str, Any]) -> pl.DataFrame:
    linhas = []
    for s in raw.get("scorers", []):
        jogador = s.get("player") or {}
        linhas.append({
            "id_jogador": jogador.get("id"),
            "jogador": jogador.get("name"),
            "nacionalidade": jogador.get("nationality"),
            "posicao_jogador": jogador.get("section") or jogador.get("position"),
            "id_time": (s.get("team") or {}).get("id"),
            "jogos": s.get("playedMatches") or 0,
            "gols": s.get("goals") or 0,
            # A API devolve null quando não há assistências/pênaltis
            "assistencias": s.get("assists") or 0,
            "penaltis": s.get("penalties") or 0,
        })
    return pl.DataFrame(linhas, schema=SCHEMA_ARTILHEIROS).sort(
        ["gols", "assistencias"], descending=True
    )
