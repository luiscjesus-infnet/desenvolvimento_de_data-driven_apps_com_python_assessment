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
