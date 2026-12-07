"""Análises do campeonato como um todo."""

from __future__ import annotations

from typing import Any

import polars as pl

FINALIZADO = "FINISHED"


def zona(posicao: int, total_times: int = 20) -> dict[str, str]:
    """Faixa da tabela pelo regulamento atual (G4, pré-Liberta, Sula, Z4)."""
    if posicao <= 4:
        return {"chave": "liberta", "rotulo": "Libertadores"}
    if posicao <= 6:
        return {"chave": "pre", "rotulo": "Pré-Libertadores"}
    if posicao <= 12:
        return {"chave": "sula", "rotulo": "Sul-Americana"}
    if posicao > total_times - 4:
        return {"chave": "z4", "rotulo": "Rebaixamento"}
    return {"chave": "meio", "rotulo": "Meio de tabela"}


def jogos_por_time(partidas: pl.DataFrame) -> pl.DataFrame:
    """Formato longo: cada partida vira duas linhas, uma pela ótica de cada time."""
    base = ["id_partida", "rodada", "data", "status"]
    casa = partidas.select(
        *base,
        pl.col("id_casa").alias("id_time"),
        pl.col("id_fora").alias("id_adv"),
        pl.lit("casa").alias("mando"),
        pl.col("gols_casa").alias("gm"),
        pl.col("gols_fora").alias("gc"),
    )
    fora = partidas.select(
        *base,
        pl.col("id_fora").alias("id_time"),
        pl.col("id_casa").alias("id_adv"),
        pl.lit("fora").alias("mando"),
        pl.col("gols_fora").alias("gm"),
        pl.col("gols_casa").alias("gc"),
    )
    finalizado = (pl.col("status") == FINALIZADO) & pl.col("gm").is_not_null() & pl.col("gc").is_not_null()
    return (
        pl.concat([casa, fora])
        .with_columns(finalizado.alias("finalizado"))
        .with_columns(
            pl.when(~pl.col("finalizado")).then(None)
            .when(pl.col("gm") > pl.col("gc")).then(pl.lit("V"))
            .when(pl.col("gm") < pl.col("gc")).then(pl.lit("D"))
            .otherwise(pl.lit("E"))
            .alias("resultado"),
        )
        .with_columns(
            pl.col("resultado").replace_strict({"V": 3, "E": 1, "D": 0}, default=0, return_dtype=pl.Int64)
            .alias("pontos"),
        )
        .sort(["id_time", "rodada", "data"])
    )


def forma(jogos: pl.DataFrame, id_time: int, n: int = 5) -> list[str]:
    """Últimos ``n`` resultados (V/E/D), do mais antigo para o mais recente."""
    return (
        jogos.filter((pl.col("id_time") == id_time) & pl.col("finalizado"))
        .sort(["rodada", "data"])
        .tail(n)["resultado"]
        .to_list()
    )


def classificacao_enriquecida(classificacao: pl.DataFrame, jogos: pl.DataFrame) -> list[dict[str, Any]]:
    total = classificacao.height
    linhas = []
    for t in classificacao.sort("posicao").to_dicts():
        j = t["jogos"] or 0
        linhas.append({
            **t,
            "zona": zona(t["posicao"], total),
            "aproveitamento": round(100 * t["pontos"] / (3 * j), 1) if j else 0.0,
            "forma": forma(jogos, t["id_time"]),
        })
    return linhas


def evolucao_classificacao(jogos: pl.DataFrame, ids_times: list[int]) -> pl.DataFrame:
    """Pontos acumulados e posição de cada time ao fim de cada rodada."""
    fin = jogos.filter(pl.col("finalizado"))
    if fin.is_empty():
        return pl.DataFrame(schema={"id_time": pl.Int64, "rodada": pl.Int64, "pontos": pl.Int64, "posicao": pl.Int64})

    ultima = int(fin["rodada"].max())
    grade = pl.DataFrame({"id_time": ids_times}, schema={"id_time": pl.Int64}).join(
        pl.DataFrame({"rodada": list(range(1, ultima + 1))}, schema={"rodada": pl.Int64}), how="cross"
    )
    por_rodada = fin.group_by(["id_time", "rodada"]).agg(
        pl.col("pontos").sum().alias("p"),
        (pl.col("resultado") == "V").sum().cast(pl.Int64).alias("v"),
        (pl.col("gm") - pl.col("gc")).sum().alias("s"),
        pl.col("gm").sum().alias("g"),
    )
    acumulado = (
        grade.join(por_rodada, on=["id_time", "rodada"], how="left")
        .fill_null(0)
        .sort(["id_time", "rodada"])
        .with_columns(
            pl.col("p").cum_sum().over("id_time").alias("pontos"),
            pl.col("v").cum_sum().over("id_time").alias("vitorias"),
            pl.col("s").cum_sum().over("id_time").alias("sg"),
            pl.col("g").cum_sum().over("id_time").alias("gm"),
        )
    )
    # Critérios: pontos, vitórias, saldo, gols marcados (chave composta para ranquear)
    chave = (
        pl.col("pontos") * 1_000_000_000
        + pl.col("vitorias") * 1_000_000
        + (pl.col("sg") + 500) * 1_000
        + pl.col("gm")
    )
    return (
        acumulado.with_columns(
            chave.rank("ordinal", descending=True).over("rodada").cast(pl.Int64).alias("posicao")
        )
        .select("id_time", "rodada", "pontos", "posicao")
        .sort(["rodada", "posicao"])
    )


def resumo_liga(partidas: pl.DataFrame) -> dict[str, Any]:
    fin = partidas.filter(pl.col("status") == FINALIZADO)
    n = fin.height
    if n == 0:
        return {"jogos": 0, "gols": 0, "media_gols": 0.0, "mandante": 0.0, "empate": 0.0,
                "visitante": 0.0, "sem_gols": 0.0, "over25": 0.0}
    gols = fin["gols_casa"] + fin["gols_fora"]

    def pct(mask: pl.Series) -> float:
        return round(100 * mask.sum() / n, 1)

    return {
        "jogos": n,
        "gols": int(gols.sum()),
        "media_gols": round(gols.sum() / n, 2),
        "mandante": pct(fin["vencedor"] == "HOME_TEAM"),
        "empate": pct(fin["vencedor"] == "DRAW"),
        "visitante": pct(fin["vencedor"] == "AWAY_TEAM"),
        "sem_gols": pct(gols == 0),
        "over25": pct(gols > 2),
    }


def placares_frequentes(partidas: pl.DataFrame, n: int = 6) -> list[dict[str, Any]]:
    fin = partidas.filter(pl.col("status") == FINALIZADO)
    if fin.is_empty():
        return []
    return (
        fin.with_columns(
            (pl.col("gols_casa").cast(pl.Utf8) + " x " + pl.col("gols_fora").cast(pl.Utf8)).alias("placar")
        )
        .group_by("placar").len("qtd")
        .sort(["qtd", "placar"], descending=[True, False])
        .head(n)
        .to_dicts()
    )


def gols_por_rodada(partidas: pl.DataFrame) -> list[dict[str, Any]]:
    fin = partidas.filter(pl.col("status") == FINALIZADO)
    if fin.is_empty():
        return []
    return (
        fin.group_by("rodada")
        .agg(
            ((pl.col("gols_casa") + pl.col("gols_fora")).sum()).alias("gols"),
            pl.len().alias("jogos"),
        )
        .with_columns((pl.col("gols") / pl.col("jogos")).round(2).alias("media"))
        .sort("rodada")
        .to_dicts()
    )


def ataque_defesa(classificacao: pl.DataFrame) -> list[dict[str, Any]]:
    """Gols marcados e sofridos por jogo de cada time (para o gráfico de quadrantes)."""
    return (
        classificacao.filter(pl.col("jogos") > 0)
        .select(
            "id_time", "nome", "sigla", "posicao",
            (pl.col("gm") / pl.col("jogos")).round(2).alias("gm_j"),
            (pl.col("gc") / pl.col("jogos")).round(2).alias("gc_j"),
        )
        .to_dicts()
    )


def tabela_mando(classificacao: pl.DataFrame, jogos: pl.DataFrame, mando: str) -> list[dict[str, Any]]:
    """Classificação considerando apenas jogos em casa ou fora."""
    fin = jogos.filter(pl.col("finalizado") & (pl.col("mando") == mando))
    if fin.is_empty():
        return []
    agg = fin.group_by("id_time").agg(
        pl.len().alias("j"),
        pl.col("pontos").sum().alias("pts"),
        (pl.col("resultado") == "V").sum().cast(pl.Int64).alias("v"),
        (pl.col("resultado") == "E").sum().cast(pl.Int64).alias("e"),
        (pl.col("resultado") == "D").sum().cast(pl.Int64).alias("d"),
        pl.col("gm").sum().alias("gm"),
        pl.col("gc").sum().alias("gc"),
    )
    return (
        agg.join(classificacao.select("id_time", "nome", "sigla", "escudo"), on="id_time")
        .with_columns(
            (pl.col("gm") - pl.col("gc")).alias("sg"),
            (100 * pl.col("pts") / (3 * pl.col("j"))).round(1).alias("aproveitamento"),
        )
        .sort(["pts", "v", "sg", "gm"], descending=True)
        .with_row_index("pos", offset=1)
        .to_dicts()
    )
