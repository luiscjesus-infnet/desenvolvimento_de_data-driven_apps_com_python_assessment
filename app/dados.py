import warnings
from functools import lru_cache

import pandas as pd
from requests.exceptions import HTTPError
from statsbombpy import sb

# a statsbombpy avisa que estou usando só os dados abertos
warnings.filterwarnings("ignore", module="statsbombpy")

COLUNAS = [
    "shot_outcome", "shot_statsbomb_xg", "pass_outcome", "pass_goal_assist", "pass_recipient",
    "duel_type", "foul_committed_card", "bad_behaviour_card", "substitution_replacement",
]


class PartidaNaoEncontrada(Exception):
    pass


@lru_cache(maxsize=10)
def buscar_partida(match_id: int) -> pd.DataFrame:
    """Retorna os eventos brutos da partida direto da StatsBomb."""
    try:
        eventos = sb.events(match_id=match_id)
    except HTTPError:
        raise PartidaNaoEncontrada(f"Partida {match_id} não encontrada na StatsBomb.")
    # nem toda partida tem todas as colunas (ex: sem cartão vermelho)
    return eventos.reindex(columns=eventos.columns.union(COLUNAS))


def _sem_penaltis(ev):
    # período 5 é a disputa de pênaltis, não conta como jogo normal
    return ev[ev["period"] <= 4]


def placar(match_id: int) -> str:
    ev = buscar_partida(match_id)
    times = ev["team"].dropna().unique().tolist()
    jogo = _sem_penaltis(ev)
    gols = jogo[(jogo["shot_outcome"] == "Goal") | (jogo["type"] == "Own Goal For")]
    contagem = gols["team"].value_counts()
    texto = f"{times[0]} {contagem.get(times[0], 0)} x {contagem.get(times[1], 0)} {times[1]}"

    penaltis = ev[(ev["period"] == 5) & (ev["shot_outcome"] == "Goal")]["team"].value_counts()
    if not penaltis.empty:
        texto += f" (pênaltis: {penaltis.get(times[0], 0)} x {penaltis.get(times[1], 0)})"
    return texto


def eventos_principais(match_id: int) -> pd.DataFrame:
    """Gols, assistências, cartões e substituições em ordem de tempo."""
    ev = _sem_penaltis(buscar_partida(match_id))
    linhas = []

    for _, e in ev.iterrows():
        tipo, detalhe = None, ""
        cartao = e["foul_committed_card"] if pd.notna(e["foul_committed_card"]) else e["bad_behaviour_card"]

        if e["shot_outcome"] == "Goal":
            tipo = "Gol"
        elif e["type"] == "Own Goal Against":
            tipo = "Gol contra"
        elif e["pass_goal_assist"] == True:
            tipo, detalhe = "Assistência", f"para {e['pass_recipient']}"
        elif pd.notna(cartao):
            tipo = "Cartão vermelho" if cartao in ("Red Card", "Second Yellow") else "Cartão amarelo"
        elif e["type"] == "Substitution":
            tipo, detalhe = "Substituição", f"entra {e['substitution_replacement']}"

        if tipo:
            linhas.append({"minuto": int(e["minute"]), "tempo": int(e["period"]), "tipo": tipo,
                           "time": e["team"], "jogador": e["player"], "detalhe": detalhe})

    tabela = pd.DataFrame(linhas, columns=["minuto", "tempo", "tipo", "time", "jogador", "detalhe"])
    return tabela.sort_values(["tempo", "minuto"]).reset_index(drop=True)


def finalizacoes(match_id: int) -> pd.DataFrame:
    ev = _sem_penaltis(buscar_partida(match_id))
    chutes = ev[ev["type"] == "Shot"][["minute", "period", "team", "player", "shot_outcome", "shot_statsbomb_xg"]]
    chutes.columns = ["minuto", "tempo", "time", "jogador", "resultado", "xg"]
    return chutes.round({"xg": 2}).sort_values("minuto")
