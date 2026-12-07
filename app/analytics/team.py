"""Análises de um time: desempenho, tendências, calendário e próximo adversário."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import polars as pl

from app.analytics.league import evolucao_classificacao, forma, zona

if TYPE_CHECKING:
    from app.data import Dataset

# Indicadores comparados com a liga: (chave, rótulo, maior_é_melhor, formato)
INDICADORES = [
    ("gm_j", "Ataque", True, "{:.2f} gols/j"),
    ("gc_j", "Defesa", False, "{:.2f} sofridos/j"),
    ("aprov_casa", "Mandante", True, "{:.0f}% aprov."),
    ("aprov_fora", "Visitante", True, "{:.0f}% aprov."),
    ("ult5", "Momento", True, "{:.0f} pts em 5j"),
    ("cs_pct", "Solidez", True, "{:.0f}% sem sofrer"),
]



def _faixas_adversario(total: int) -> list[tuple[str, int, int]]:
    """Faixas da tabela para agrupar adversários pela posição atual."""
    z4 = total - 3
    return [
        ("Top 6", 1, 6),
        (f"7º ao {z4 - 5}º", 7, z4 - 5),
        (f"{z4 - 4}º ao {z4 - 1}º", z4 - 4, z4 - 1),
        ("Z4", z4, total),
    ]


def _div(a: pl.Expr, b: pl.Expr, escala: float = 1.0) -> pl.Expr:
    return pl.when(b > 0).then(a * escala / b).otherwise(0.0)


def metricas_todos(jogos: pl.DataFrame, classificacao: pl.DataFrame) -> pl.DataFrame:
    """Uma linha por time com indicadores de desempenho e o ranking de cada um."""
    fin = jogos.filter(pl.col("finalizado")).sort(["id_time", "rodada", "data"])
    casa = pl.col("mando") == "casa"
    fora = pl.col("mando") == "fora"
    agg = fin.group_by("id_time").agg(
        pl.len().alias("j"),
        pl.col("pontos").sum().alias("pts"),
        pl.col("gm").sum().alias("gm"),
        pl.col("gc").sum().alias("gc"),
        (pl.col("gc") == 0).sum().cast(pl.Int64).alias("cs"),
        (pl.col("gm") == 0).sum().cast(pl.Int64).alias("sem_marcar"),
        casa.sum().cast(pl.Int64).alias("j_casa"),
        fora.sum().cast(pl.Int64).alias("j_fora"),
        pl.col("pontos").filter(casa).sum().alias("pts_casa"),
        pl.col("pontos").filter(fora).sum().alias("pts_fora"),
        pl.col("pontos").tail(5).sum().alias("ult5"),
        pl.col("pontos").tail(10).sum().alias("ult10"),
        pl.len().clip(upper_bound=10).alias("j_ult10"),
    )
    df = (
        classificacao.select("id_time", "nome", "sigla", "posicao")
        .join(agg, on="id_time", how="left")
        .fill_null(0)
        .with_columns(
            _div(pl.col("gm"), pl.col("j")).alias("gm_j"),
            _div(pl.col("gc"), pl.col("j")).alias("gc_j"),
            _div(pl.col("pts"), pl.col("j")).alias("ppj"),
            _div(pl.col("pts"), 3 * pl.col("j"), 100).alias("aprov"),
            _div(pl.col("pts_casa"), 3 * pl.col("j_casa"), 100).alias("aprov_casa"),
            _div(pl.col("pts_fora"), 3 * pl.col("j_fora"), 100).alias("aprov_fora"),
            _div(pl.col("cs"), pl.col("j"), 100).alias("cs_pct"),
            _div(pl.col("ult10"), pl.col("j_ult10")).alias("ppj_ult10"),
        )
    )
    ranks = [
        pl.col(chave).rank("min", descending=maior_melhor).cast(pl.Int64).alias(f"rank_{chave}")
        for chave, _, maior_melhor, _ in INDICADORES
    ]
    return df.with_columns(ranks)


def _sequencias(resultados: list[str]) -> dict[str, Any]:
    def maior(cond) -> int:
        melhor = atual = 0
        for r in resultados:
            atual = atual + 1 if cond(r) else 0
            melhor = max(melhor, atual)
        return melhor

    atual_tipo, atual_qtd = None, 0
    for r in reversed(resultados):
        if atual_tipo is None:
            atual_tipo, atual_qtd = r, 1
        elif r == atual_tipo:
            atual_qtd += 1
        else:
            break
    nomes = {"V": ("vitória", "vitórias"), "E": ("empate", "empates"), "D": ("derrota", "derrotas")}
    return {
        "atual": f"{atual_qtd} {nomes[atual_tipo][atual_qtd > 1]}" if atual_tipo else "—",
        "atual_qtd": atual_qtd,
        "atual_tipo": atual_tipo,
        "vitorias": maior(lambda r: r == "V"),
        "invicta": maior(lambda r: r != "D"),
        "sem_vencer": maior(lambda r: r != "V"),
        "derrotas": maior(lambda r: r == "D"),
    }


def _escalar(valor: float, minimo: float, maximo: float, maior_melhor: bool) -> float:
    if maximo == minimo:
        return 50.0
    x = (valor - minimo) / (maximo - minimo)
    return round(100 * (x if maior_melhor else 1 - x), 1)


def _radar(metricas: pl.DataFrame, id_time: int) -> dict[str, Any]:
    linha = metricas.filter(pl.col("id_time") == id_time).to_dicts()[0]
    eixos, time, media, detalhes = [], [], [], []
    n = metricas.height
    for chave, rotulo, maior_melhor, fmt in INDICADORES:
        col = metricas[chave]
        mn, mx = float(col.min()), float(col.max())
        eixos.append({"name": rotulo, "max": 100})
        time.append(_escalar(linha[chave], mn, mx, maior_melhor))
        media.append(_escalar(float(col.mean()), mn, mx, maior_melhor))
        rank = linha[f"rank_{chave}"]
        detalhes.append({
            "rotulo": rotulo,
            "valor": fmt.format(linha[chave]),
            "media": fmt.format(float(col.mean())),
            "rank": rank,
            "nivel": "forte" if rank <= n * 0.25 else "fraco" if rank > n * 0.75 else "medio",
        })
    return {"eixos": eixos, "time": time, "media": media, "detalhes": detalhes}


def _insights(det: list[dict[str, Any]], perfil: dict[str, Any], seq: dict[str, Any],
              casa_fora: dict[str, Any], calendario: dict[str, Any]) -> list[dict[str, str]]:
    textos = []
    for d in det:
        if d["rank"] <= 3:
            textos.append({"tipo": "pos", "texto": f"{d['rotulo']}: {d['rank']}º melhor da liga ({d['valor']})."})
        elif d["nivel"] == "fraco":
            textos.append({"tipo": "neg", "texto": f"{d['rotulo']}: {d['rank']}º da liga ({d['valor']}), ponto a melhorar."})
    c, f = casa_fora["casa"]["aprov"], casa_fora["fora"]["aprov"]
    if c - f >= 25:
        textos.append({"tipo": "neu", "texto": f"Muito mais forte em casa: {c:.0f}% de aproveitamento contra {f:.0f}% fora."})
    elif f - c >= 10:
        textos.append({"tipo": "neu", "texto": f"Rende mais como visitante ({f:.0f}%) do que em casa ({c:.0f}%)."})
    if seq["atual_tipo"] == "V" and seq["atual_qtd"] > 1:
        textos.append({"tipo": "pos", "texto": f"Vem de {seq['atual']} seguidas."})
    if seq["atual_tipo"] == "D" and seq["atual_qtd"] > 1:
        textos.append({"tipo": "neg", "texto": f"Vem de {seq['atual']} seguidas."})
    if calendario["rank_dificuldade"] and calendario["rank_dificuldade"] <= 5:
        textos.append({"tipo": "neg", "texto": f"Tem o {calendario['rank_dificuldade']}º calendário restante mais difícil."})
    elif calendario["rank_dificuldade"] and calendario["rank_dificuldade"] >= calendario["total_times"] - 4:
        textos.append({"tipo": "pos", "texto": "Tem um dos calendários restantes mais fáceis da liga."})
    if perfil["zona"]["chave"] == "z4":
        textos.append({"tipo": "neg", "texto": f"Está {abs(perfil['folga_z4'])} ponto(s) atrás do primeiro time fora do Z4."})
    if not textos:
        melhor = min(det, key=lambda d: d["rank"])
        pior = max(det, key=lambda d: d["rank"])
        textos.append({"tipo": "pos", "texto": f"Ponto mais forte: {melhor['rotulo'].lower()} ({melhor['rank']}º da liga, {melhor['valor']})."})
        textos.append({"tipo": "neg", "texto": f"Ponto mais fraco: {pior['rotulo'].lower()} ({pior['rank']}º da liga, {pior['valor']})."})
    return textos[:6]


def _resumo_jogos(df: pl.DataFrame) -> dict[str, Any]:
    j = df.height
    pts = int(df["pontos"].sum()) if j else 0
    return {
        "j": j,
        "v": int((df["resultado"] == "V").sum()) if j else 0,
        "e": int((df["resultado"] == "E").sum()) if j else 0,
        "d": int((df["resultado"] == "D").sum()) if j else 0,
        "gm": int(df["gm"].sum()) if j else 0,
        "gc": int(df["gc"].sum()) if j else 0,
        "pts": pts,
        "aprov": round(100 * pts / (3 * j), 1) if j else 0.0,
    }


def _dificuldade(posicao: int, total: int) -> int:
    """1 (fácil) a 5 (muito difícil), pela posição atual do adversário."""
    return max(1, min(5, 5 - int((posicao - 1) * 5 / total)))


def _calendario(ds: Dataset, jt: pl.DataFrame, id_time: int) -> dict[str, Any]:
    total = ds.classificacao.height
    pos = ds.classificacao.select("id_time", "posicao")
    restantes = ds.jogos.filter(~pl.col("finalizado")).join(
        pos.rename({"id_time": "id_adv", "posicao": "pos_adv"}), on="id_adv"
    )
    media_por_time = restantes.group_by("id_time").agg(pl.col("pos_adv").mean().alias("media"))
    # Média de posição menor = adversários mais fortes = calendário mais difícil
    media_por_time = media_por_time.with_columns(
        pl.col("media").rank("min").cast(pl.Int64).alias("rank")
    )
    linha = media_por_time.filter(pl.col("id_time") == id_time).to_dicts()
    prox = jt.filter(~pl.col("finalizado")).sort(["rodada", "data"])
    jogos = []
    for p in prox.to_dicts():
        jogos.append({**p, "dificuldade": _dificuldade(p["adv_posicao"], total)})
    fin = jt.filter(pl.col("finalizado"))
    return {
        "jogos": jogos,
        "restantes": len(jogos),
        "media_pos_restante": round(linha[0]["media"], 1) if linha else None,
        "media_pos_jogados": round(float(fin["adv_posicao"].mean()), 1) if fin.height else None,
        "rank_dificuldade": linha[0]["rank"] if linha else None,
        "total_times": total,
        "pontos_em_disputa": 3 * len(jogos),
        "casa_restantes": sum(1 for j in jogos if j["mando"] == "casa"),
    }


def _projecao(metricas: pl.DataFrame, perfil: dict[str, Any], restantes: int, total_rodadas: int) -> dict[str, Any]:
    linha = metricas.filter(pl.col("id_time") == perfil["id_time"]).to_dicts()[0]
    ordenado = metricas.sort("posicao")

    def projetar(ppj: float, pts: int, j: int) -> int:
        return round(pts + ppj * (total_rodadas - j))

    proj_temporada = projetar(linha["ppj"], linha["pts"], linha["j"])
    proj_momento = projetar(linha["ppj_ult10"], linha["pts"], linha["j"])
    total = ordenado.height

    def linha_corte(posicao: int) -> int:
        r = ordenado.filter(pl.col("posicao") == posicao).to_dicts()
        return projetar(r[0]["ppj"], r[0]["pts"], r[0]["j"]) if r else 0

    return {
        "ritmo_temporada": proj_temporada,
        "ritmo_recente": proj_momento,
        "maximo": perfil["pontos"] + 3 * restantes,
        "corte_g4": linha_corte(4),
        "corte_g6": linha_corte(6),
        "corte_z4": linha_corte(total - 4),  # último time fora do Z4
        "lider": linha_corte(1),
        "total_rodadas": total_rodadas,
    }


def _proximo_adversario(ds: Dataset, metricas: pl.DataFrame, jt: pl.DataFrame,
                        id_time: int, calendario: dict[str, Any]) -> dict[str, Any] | None:
    if not calendario["jogos"]:
        return None
    jogo = calendario["jogos"][0]
    id_adv = jogo["id_adv"]
    m = {r["id_time"]: r for r in metricas.filter(pl.col("id_time").is_in([id_time, id_adv])).to_dicts()}
    if id_adv not in m:
        return None
    eu, ele = m[id_time], m[id_adv]
    linhas = [
        ("Posição", eu["posicao"], ele["posicao"], "{}º", False),
        ("Pontos", eu["pts"], ele["pts"], "{}", True),
        ("Aproveitamento", eu["aprov"], ele["aprov"], "{:.0f}%", True),
        ("Gols marcados / jogo", eu["gm_j"], ele["gm_j"], "{:.2f}", True),
        ("Gols sofridos / jogo", eu["gc_j"], ele["gc_j"], "{:.2f}", False),
        ("Pontos nos últimos 5", eu["ult5"], ele["ult5"], "{}", True),
        ("Jogos sem sofrer gol", eu["cs"], ele["cs"], "{}", True),
    ]
    # Compara o mando de cada um neste jogo: se jogo em casa, eu em casa x ele fora
    em_casa = jogo["mando"] == "casa"
    linhas.append((
        "Aproveitamento no mando do jogo",
        eu["aprov_casa"] if em_casa else eu["aprov_fora"],
        ele["aprov_fora"] if em_casa else ele["aprov_casa"],
        "{:.0f}%", True,
    ))
    comparativo = []
    vantagens = 0
    for rotulo, a, b, fmt, maior_melhor in linhas:
        lado = None if a == b else ("time" if (a > b) == maior_melhor else "adv")
        vantagens += lado == "time"
        comparativo.append({
            "rotulo": rotulo, "time": fmt.format(a), "adv": fmt.format(b), "vantagem": lado,
            # Barras proporcionais a "quanto melhor": em critérios onde menor é melhor, inverte
            "barra_time": float(a if maior_melhor else b),
            "barra_adv": float(b if maior_melhor else a),
        })
    confronto = jt.filter(pl.col("finalizado") & (pl.col("id_adv") == id_adv)).to_dicts()
    adv = ds.time(id_adv)
    return {
        "jogo": jogo,
        "adversario": {**adv, "zona": zona(adv["posicao"], ds.classificacao.height),
                       "forma": forma(ds.jogos, id_adv)},
        "comparativo": comparativo,
        "vantagens": vantagens,
        "total_criterios": len(comparativo),
        "confronto_turno": confronto[0] if confronto else None,
    }


def relatorio_time(ds: Dataset, id_time: int) -> dict[str, Any] | None:
    time = ds.time(id_time)
    if time is None:
        return None
    total = ds.classificacao.height
    total_rodadas = 2 * (total - 1)

    adv_info = ds.classificacao.select(
        pl.col("id_time").alias("id_adv"),
        pl.col("nome").alias("adv_nome"),
        pl.col("sigla").alias("adv_sigla"),
        pl.col("escudo").alias("adv_escudo"),
        pl.col("posicao").alias("adv_posicao"),
    )
    jt = (
        ds.jogos.filter(pl.col("id_time") == id_time)
        .join(adv_info, on="id_adv", how="left")
        .sort(["rodada", "data"])
    )
    fin = jt.filter(pl.col("finalizado"))
    metricas = metricas_todos(ds.jogos, ds.classificacao)

    # Perfil e distâncias para as linhas de corte da tabela
    pts_pos = dict(zip(ds.classificacao["posicao"].to_list(), ds.classificacao["pontos"].to_list()))
    perfil = {
        **time,
        "zona": zona(time["posicao"], total),
        "aproveitamento": round(100 * time["pontos"] / (3 * time["jogos"]), 1) if time["jogos"] else 0.0,
        "forma": forma(ds.jogos, id_time),
        "atras_lider": pts_pos.get(1, 0) - time["pontos"],
        "dist_g4": time["pontos"] - pts_pos.get(4, 0),
        "dist_g6": time["pontos"] - pts_pos.get(6, 0),
        "folga_z4": time["pontos"] - pts_pos.get(total - 3, 0),
    }

    casa_fora = {
        "casa": _resumo_jogos(fin.filter(pl.col("mando") == "casa")),
        "fora": _resumo_jogos(fin.filter(pl.col("mando") == "fora")),
    }

    # Evolução rodada a rodada, com linhas de referência
    evol = evolucao_classificacao(ds.jogos, ds.classificacao["id_time"].to_list())
    rodadas = sorted(set(evol["rodada"].to_list())) if evol.height else []
    meu = evol.filter(pl.col("id_time") == id_time).sort("rodada")

    def corte(posicao: int) -> list[int]:
        return evol.filter(pl.col("posicao") == posicao).sort("rodada")["pontos"].to_list()

    evolucao = {
        "rodadas": rodadas,
        "posicao": meu["posicao"].to_list(),
        "pontos": meu["pontos"].to_list(),
        "lider": corte(1),
        "g4": corte(4),
        "z4": corte(total - 3),
        "total_times": total,
    }

    por_rodada = fin.select("rodada", "adv_sigla", "mando", "gm", "gc", "resultado").to_dicts()

    faixas = []
    for rotulo, ini, fim in _faixas_adversario(total):
        r = _resumo_jogos(fin.filter(pl.col("adv_posicao").is_between(ini, fim)))
        faixas.append({"rotulo": rotulo, **r})

    placares = (
        fin.with_columns((pl.col("gm").cast(pl.Utf8) + " x " + pl.col("gc").cast(pl.Utf8)).alias("placar"))
        .group_by("placar", "resultado").len("qtd")
        .sort(["qtd", "placar"], descending=[True, False])
        .head(6).to_dicts()
        if fin.height else []
    )

    gols_dist = {
        "marcados": [int((fin["gm"] == k).sum()) for k in range(3)] + [int((fin["gm"] >= 3).sum())],
        "sofridos": [int((fin["gc"] == k).sum()) for k in range(3)] + [int((fin["gc"] >= 3).sum())],
    } if fin.height else {"marcados": [0] * 4, "sofridos": [0] * 4}

    seq = _sequencias(fin["resultado"].to_list())
    calendario = _calendario(ds, jt, id_time)
    radar = _radar(metricas, id_time)
    projecao = _projecao(metricas, perfil, calendario["restantes"], total_rodadas)

    artilheiros = (
        ds.artilheiros.filter(pl.col("id_time") == id_time)
        .with_columns(
            (pl.when(pl.lit(time["gm"]) > 0).then(100 * pl.col("gols") / time["gm"]).otherwise(0.0))
            .round(0).alias("participacao")
        )
        .to_dicts()
    )

    return {
        "perfil": perfil,
        "kpis": metricas.filter(pl.col("id_time") == id_time).to_dicts()[0],
        "total_times": total,
        "casa_fora": casa_fora,
        "evolucao": evolucao,
        "por_rodada": por_rodada,
        "faixas": faixas,
        "placares": placares,
        "gols_dist": gols_dist,
        "sequencias": seq,
        "calendario": calendario,
        "radar": radar,
        "projecao": projecao,
        "proximo": _proximo_adversario(ds, metricas, jt, id_time, calendario),
        "artilheiros": artilheiros,
        "ultimos": list(reversed(fin.tail(5).to_dicts())),
        "insights": _insights(radar["detalhes"], perfil, seq, casa_fora, calendario),
    }
