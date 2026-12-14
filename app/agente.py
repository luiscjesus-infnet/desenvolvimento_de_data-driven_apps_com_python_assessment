from langchain.agents import create_agent
from langchain_core.tools import tool

from app import dados
from app.llm import ErroLLM, criar_llm

TIPOS = {
    "gols": ["Gol", "Gol contra"],
    "assistencias": ["Assistência"],
    "cartoes": ["Cartão amarelo", "Cartão vermelho"],
    "substituicoes": ["Substituição"],
}
ESTATISTICAS = ["passes", "passes_certos", "finalizacoes", "gols", "assistencias", "desarmes", "minutos_jogados"]


@tool
def consultar_eventos(match_id: int, tipo: str = "todos") -> str:
    """Lista eventos da partida com minuto, tempo, time e jogador.
    tipo pode ser: gols, assistencias, cartoes, substituicoes, finalizacoes ou todos."""
    try:
        if tipo == "finalizacoes":
            return dados.finalizacoes(match_id).to_string(index=False)
        tabela = dados.eventos_principais(match_id)
        if tipo in TIPOS:
            tabela = tabela[tabela["tipo"].isin(TIPOS[tipo])]
        return tabela.to_string(index=False) if not tabela.empty else "Nenhum evento desse tipo na partida."
    except dados.PartidaNaoEncontrada as erro:
        return str(erro)


@tool
def ranking_jogadores(match_id: int, estatistica: str, tempo: int = 0) -> str:
    """Mostra os 5 jogadores com o maior valor de uma estatística na partida.
    estatistica: passes, passes_certos, finalizacoes, gols, assistencias, desarmes ou minutos_jogados.
    tempo: 0 = jogo todo, 1 = primeiro tempo, 2 = segundo tempo, 3 e 4 = prorrogação."""
    if estatistica not in ESTATISTICAS:
        return f"Estatística inválida. Opções: {', '.join(ESTATISTICAS)}"
    try:
        tabela = dados.estatisticas_jogadores(match_id, tempo or None)
    except dados.PartidaNaoEncontrada as erro:
        return str(erro)
    top = tabela.sort_values(estatistica, ascending=False).head(5)
    return top[["jogador", "time", estatistica]].to_string(index=False)


@tool
def comparar_jogadores(match_id: int, jogador1: str, jogador2: str) -> str:
    """Compara as estatísticas de dois jogadores da partida.
    Aceita parte do nome, por exemplo 'messi' ou 'mbappe'."""
    try:
        perfis = [dados.perfil_jogador(match_id, nome) for nome in (jogador1, jogador2)]
    except dados.PartidaNaoEncontrada as erro:
        return str(erro)
    for nome, perfil in zip((jogador1, jogador2), perfis):
        if perfil is None:
            return f"Jogador '{nome}' não encontrado nesta partida."

    a, b = perfis
    linhas = [f"{a['jogador']} ({a['time']}) x {b['jogador']} ({b['time']})"]
    for k in ESTATISTICAS:
        maior = a["jogador"] if a[k] > b[k] else b["jogador"] if b[k] > a[k] else "empate"
        linhas.append(f"{k}: {a[k]} x {b[k]} (maior: {maior})")
    return "\n".join(linhas)


PROMPT_AGENTE = """Você é um analista de futebol que responde perguntas sobre uma partida da StatsBomb.
Siga estes passos:
1. Entenda o que foi perguntado e escolha a ferramenta certa:
   - "quem teve mais/menos..." -> ranking_jogadores
   - gols, cartões, substituições, chutes, lances -> consultar_eventos
   - comparação entre dois jogadores -> comparar_jogadores
2. Use sempre o match_id informado. "Primeiro tempo" é tempo=1 e "segundo tempo" é tempo=2.
3. Se precisar, chame mais de uma ferramenta antes de responder.
4. Responda em português, de forma curta, citando os números que as ferramentas trouxeram.
   Se houver empate no topo do ranking, cite todos os empatados.
Nunca invente dados. Se a ferramenta não trouxer a informação, diga que não encontrou."""


def perguntar(match_id: int, pergunta: str) -> str:
    agente = create_agent(
        model=criar_llm(0),
        tools=[consultar_eventos, ranking_jogadores, comparar_jogadores],
        system_prompt=PROMPT_AGENTE,
    )
    try:
        resultado = agente.invoke(
            {"messages": [{"role": "user", "content": f"match_id={match_id}. {pergunta}"}]},
            config={"recursion_limit": 20},
        )
    except Exception as erro:
        raise ErroLLM(f"O agente não conseguiu responder agora ({erro}).")
    return resultado["messages"][-1].content
