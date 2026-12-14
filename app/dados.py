import unicodedata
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


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return texto.lower().strip()


def placar(match_id: int) -> str:
    ev = buscar_partida(match_id)
    times = ev["team"].dropna().unique().tolist()
    jogo = _sem_penaltis(ev)
    gols = jogo[(jogo["shot_outcome"] == "Goal") | (jogo["type"] == "Own Goal For")]
    contagem = gols["team"].value_counts()
    texto = f"{times[0]} {contagem.get(times[0], 0)} x {contagem.get(times[1], 0)} {times[1]}"

    penaltis = ev[(ev["period"] == 5) & (ev["shot_outcome"] == "Goal")]["team"].value_counts()
    if not penaltis.empty:
        texto += f" (pênaltis: {times[0]} {penaltis.get(times[0], 0)} x {penaltis.get(times[1], 0)} {times[1]})"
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


def _minutos_jogados(ev):
    fim = int(ev["minute"].max())
    entrada, saida = {}, {}

    for _, e in ev[ev["type"] == "Starting XI"].iterrows():
        for item in e["tactics"]["lineup"]:
            entrada[item["player"]["name"]] = 0

    for _, e in ev[ev["type"] == "Substitution"].iterrows():
        saida[e["player"]] = int(e["minute"])
        entrada[e["substitution_replacement"]] = int(e["minute"])

    expulsos = ev[ev["foul_committed_card"].isin(["Red Card", "Second Yellow"])
                  | ev["bad_behaviour_card"].isin(["Red Card", "Second Yellow"])]
    for _, e in expulsos.iterrows():
        saida[e["player"]] = int(e["minute"])

    return {nome: saida.get(nome, fim) - inicio for nome, inicio in entrada.items()}


def estatisticas_jogadores(match_id: int, tempo: int | None = None) -> pd.DataFrame:
    """Tabela com as estatísticas de todos os jogadores. tempo=1 ou 2 filtra o período."""
    ev = _sem_penaltis(buscar_partida(match_id))
    minutos = _minutos_jogados(ev)
    if tempo:
        ev = ev[ev["period"] == tempo]

    ev = ev[ev["player"].notna()].assign(
        passes=ev["type"] == "Pass",
        passes_certos=(ev["type"] == "Pass") & ev["pass_outcome"].isna(),
        finalizacoes=ev["type"] == "Shot",
        gols=ev["shot_outcome"] == "Goal",
        assistencias=ev["pass_goal_assist"] == True,
        desarmes=ev["duel_type"] == "Tackle",
    )
    colunas = ["passes", "passes_certos", "finalizacoes", "gols", "assistencias", "desarmes"]
    tabela = ev.groupby(["player", "team"])[colunas].sum().reset_index()
    tabela = tabela.rename(columns={"player": "jogador", "team": "time"})
    tabela.insert(2, "minutos_jogados", tabela["jogador"].map(minutos).fillna(0).astype(int))
    return tabela.sort_values("passes", ascending=False).reset_index(drop=True)


def encontrar_jogador(match_id: int, nome: str) -> str | None:
    """Acha o nome completo a partir de parte dele (ex: 'messi')."""
    busca = _normalizar(nome)
    for jogador in estatisticas_jogadores(match_id)["jogador"]:
        if busca and busca in _normalizar(jogador):
            return jogador
    return None


def perfil_jogador(match_id: int, nome: str) -> dict | None:
    jogador = encontrar_jogador(match_id, nome)
    if jogador is None:
        return None
    tabela = estatisticas_jogadores(match_id)
    linha = tabela[tabela["jogador"] == jogador].iloc[0]
    return {k: (v.item() if hasattr(v, "item") else v) for k, v in linha.to_dict().items()}
