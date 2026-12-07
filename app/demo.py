"""Gera uma temporada fictícia no formato da API football-data.org.

Usado com ``DEMO_MODE=1`` para rodar o app sem token, e pelos testes.
Clubes, jogadores e resultados são inventados; o gerador é determinístico
para a mesma semente.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any

CLUBES = [
    ("Atlético Serrano", "Serrano", "ATS"),
    ("Porto Velho FC", "Porto Velho", "PVH"),
    ("União do Vale", "União", "UNV"),
    ("Real Cerrado", "Cerrado", "RCE"),
    ("Esporte Clube Litoral", "Litoral", "LIT"),
    ("Ferroviário Paulista", "Ferroviário", "FEP"),
    ("Sociedade Ipê", "Ipê", "IPE"),
    ("Grêmio Araucária", "Araucária", "ARA"),
    ("América do Norte", "América NT", "AMN"),
    ("Operário Central", "Operário", "OPC"),
    ("Náutico Sul", "Náutico Sul", "NAS"),
    ("Clube Atlântico", "Atlântico", "ATL"),
    ("Independente RJ", "Independente", "IND"),
    ("Tupi Esporte", "Tupi", "TUP"),
    ("Juventude Mineira", "Juventude MG", "JUM"),
    ("Paraná Azul", "Paraná Azul", "PAZ"),
    ("Associação Jequitibá", "Jequitibá", "JEQ"),
    ("Bandeirantes EC", "Bandeirantes", "BAN"),
    ("Sertão FC", "Sertão", "SER"),
    ("Ilha Grande", "Ilha Grande", "ILG"),
]

NOMES = ["Lucas", "Gabriel", "Pedro", "Matheus", "Rafael", "Thiago", "Bruno", "Diego",
         "Vitor", "Caio", "André", "Igor", "Felipe", "Renan", "Hugo", "Davi"]
SOBRENOMES = ["Moraes", "Teixeira", "Barros", "Cardoso", "Nogueira", "Pires", "Rocha",
              "Campos", "Freitas", "Lima", "Duarte", "Vieira", "Antunes", "Brito"]


def _poisson(rng: random.Random, lam: float) -> int:
    limite, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limite:
            return k
        k += 1


def _rodadas(n: int) -> list[list[tuple[int, int]]]:
    """Turno e returno pelo método do círculo."""
    ids = list(range(n))
    turno = []
    for r in range(n - 1):
        jogos = []
        for i in range(n // 2):
            a, b = ids[i], ids[-1 - i]
            mandante_a = r % 2 == 0 if i == 0 else i % 2 == 0
            jogos.append((a, b) if mandante_a else (b, a))
        turno.append(jogos)
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    returno = [[(b, a) for a, b in jogos] for jogos in turno]
    return turno + returno


def gerar_temporada(seed: int = 7, rodadas_jogadas: int = 32) -> dict[str, dict[str, Any]]:
    rng = random.Random(seed)
    times = [
        {"id": 1000 + i, "name": nome, "shortName": curto, "tla": tla, "crest": None}
        for i, (nome, curto, tla) in enumerate(CLUBES)
    ]
    forca = {t["id"]: rng.uniform(0.75, 1.35) for t in times}
    inicio = datetime(2026, 3, 28, 19, 0, tzinfo=timezone.utc)

    matches, gols_por_time = [], {t["id"]: 0 for t in times}
    match_id = 600000
    for rodada, jogos in enumerate(_rodadas(len(times)), start=1):
        data = inicio + timedelta(days=7 * (rodada - 1))
        for k, (ci, fi) in enumerate(jogos):
            casa, fora = times[ci], times[fi]
            match_id += 1
            jogada = rodada <= rodadas_jogadas
            gc = gf = None
            vencedor = None
            if jogada:
                gc = _poisson(rng, 1.45 * forca[casa["id"]] / forca[fora["id"]] ** 0.8)
                gf = _poisson(rng, 1.05 * forca[fora["id"]] / forca[casa["id"]] ** 0.8)
                gols_por_time[casa["id"]] += gc
                gols_por_time[fora["id"]] += gf
                vencedor = "HOME_TEAM" if gc > gf else "AWAY_TEAM" if gf > gc else "DRAW"
            matches.append({
                "id": match_id,
                "utcDate": (data + timedelta(hours=k % 4)).isoformat().replace("+00:00", "Z"),
                "status": "FINISHED" if jogada else "TIMED",
                "matchday": rodada,
                "homeTeam": casa,
                "awayTeam": fora,
                "score": {"winner": vencedor, "fullTime": {"home": gc, "away": gf}},
            })

    standings = _classificacao(times, matches)
    scorers = _artilheiros(rng, times, gols_por_time, rodadas_jogadas)
    competition = {
        "id": 2013,
        "name": "Campeonato Brasileiro Série A",
        "code": "BSA",
        "emblem": None,
        "currentSeason": {
            "id": 2600,
            "startDate": inicio.date().isoformat(),
            "endDate": (inicio + timedelta(days=7 * 37)).date().isoformat(),
            "currentMatchday": min(rodadas_jogadas + 1, 38),
            "winner": None,
        },
    }
    return {
        "competition": competition,
        "standings": standings,
        "matches": {"matches": matches},
        "scorers": {"scorers": scorers},
    }


def _classificacao(times, matches) -> dict[str, Any]:
    s = {t["id"]: dict(j=0, v=0, e=0, d=0, gm=0, gc=0) for t in times}
    for m in matches:
        if m["status"] != "FINISHED":
            continue
        h, a = m["homeTeam"]["id"], m["awayTeam"]["id"]
        gh, ga = m["score"]["fullTime"]["home"], m["score"]["fullTime"]["away"]
        for tid, pro, contra in ((h, gh, ga), (a, ga, gh)):
            s[tid]["j"] += 1
            s[tid]["gm"] += pro
            s[tid]["gc"] += contra
            s[tid]["v" if pro > contra else "d" if pro < contra else "e"] += 1
    pts = {t: 3 * x["v"] + x["e"] for t, x in s.items()}
    ordem = sorted(s, key=lambda t: (pts[t], s[t]["v"], s[t]["gm"] - s[t]["gc"], s[t]["gm"]),
                   reverse=True)
    por_id = {t["id"]: t for t in times}
    tabela = [{
        "position": pos,
        "team": por_id[tid],
        "playedGames": s[tid]["j"],
        "won": s[tid]["v"],
        "draw": s[tid]["e"],
        "lost": s[tid]["d"],
        "points": pts[tid],
        "goalsFor": s[tid]["gm"],
        "goalsAgainst": s[tid]["gc"],
        "goalDifference": s[tid]["gm"] - s[tid]["gc"],
    } for pos, tid in enumerate(ordem, start=1)]
    return {"standings": [{"stage": "REGULAR_SEASON", "type": "TOTAL", "table": tabela}]}


def _artilheiros(rng, times, gols_por_time, jogos) -> list[dict[str, Any]]:
    jogadores = []
    pid = 90000
    for t in times:
        restante = gols_por_time[t["id"]]
        for fatia in (0.34, 0.2, 0.12):
            pid += 1
            gols = round(restante * fatia * rng.uniform(0.8, 1.15))
            jogadores.append({
                "player": {
                    "id": pid,
                    "name": f"{rng.choice(NOMES)} {rng.choice(SOBRENOMES)}",
                    "nationality": "Brazil",
                    "section": rng.choice(["Offence", "Offence", "Midfield"]),
                },
                "team": t,
                "playedMatches": jogos - rng.randint(0, 6),
                "goals": gols,
                "assists": rng.randint(0, 8) or None,
                "penalties": rng.randint(0, 3) or None,
            })
    jogadores.sort(key=lambda j: j["goals"], reverse=True)
    return jogadores[:30]
