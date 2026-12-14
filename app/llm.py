import os

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from app import dados


class ErroLLM(Exception):
    pass


def criar_llm(temperatura: float = 0.3) -> ChatOpenAI:
    chave = os.environ.get("GROQ_API_KEY")
    if not chave:
        raise ErroLLM("A variável de ambiente GROQ_API_KEY não foi configurada.")
    # comecei com o gpt-oss-20b, mas ele às vezes gastava todo o limite "pensando" e voltava vazio
    return ChatOpenAI(
        model="openai/gpt-oss-120b",
        api_key=chave,
        base_url="https://api.groq.com/openai/v1",
        temperature=temperatura,
        timeout=60,
        max_retries=2,
    )


FASES = {1: "1º tempo", 2: "2º tempo", 3: "prorrogação", 4: "prorrogação"}


def texto_da_partida(match_id: int, com_finalizacoes: bool = False) -> str:
    """Transforma os dados da partida em texto para mandar ao modelo."""
    eventos = dados.eventos_principais(match_id)
    times = dados.buscar_partida(match_id)["team"].dropna().unique().tolist()
    gols_time = dict.fromkeys(times, 0)

    linhas = ""
    for _, e in eventos.iterrows():
        quem = f"sai {e.jogador}, {e.detalhe}" if e.tipo == "Substituição" else f"{e.jogador} {e.detalhe}"
        if e.tipo in ("Gol", "Gol contra"):
            # placar parcial ajuda o modelo a não se perder na ordem dos gols
            marcou = e.time if e.tipo == "Gol" else next(t for t in times if t != e.time)
            gols_time[marcou] += 1
            quem += f" (placar: {times[0]} {gols_time[times[0]]} x {gols_time[times[1]]} {times[1]})"
        linhas += f"- {e.minuto}' ({FASES[e.tempo]}) {e.tipo} - {e.time}: {quem}\n"

    # o modelo confundia empate com vitória, então mando o resultado pronto
    maior, menor = max(gols_time.values()), min(gols_time.values())
    if maior == menor:
        resultado = f"empate por {maior} a {menor}"
    else:
        resultado = f"vitória de {max(gols_time, key=gols_time.get)} por {maior} a {menor}"

    texto = (f"Placar final: {dados.placar(match_id)}\nResultado com bola rolando: {resultado}\n\n"
             f"Eventos principais:\n{linhas}")

    # o modelo erra a contagem quando o jogador marca mais de um gol, então já mando somado
    gols = eventos[eventos["tipo"] == "Gol"]["jogador"].value_counts()
    texto += "\nGols por jogador: " + (", ".join(f"{j} ({n})" for j, n in gols.items()) or "nenhum") + "\n"

    if com_finalizacoes:
        texto += "\nFinalizações:\n"
        for _, f in dados.finalizacoes(match_id).iterrows():
            texto += f"- {f.minuto}' {f.jogador} ({f.time}): {f.resultado}, xG {f.xg}\n"
    return texto


def _gerar(prompt, entrada: dict, temperatura: float) -> str:
    cadeia = prompt | criar_llm(temperatura) | StrOutputParser()
    # às vezes o modelo volta vazio, então tento mais uma vez
    for _ in range(2):
        try:
            resposta = cadeia.invoke(entrada).strip()
        except Exception as erro:
            raise ErroLLM(f"Não foi possível gerar o texto agora ({erro}).")
        if resposta:
            return resposta
    raise ErroLLM("O modelo devolveu uma resposta vazia. Tente novamente.")


PROMPT_RESUMO = ChatPromptTemplate.from_messages([
    ("system",
     "Você é um jornalista esportivo. Escreva um resumo curto da partida, com no máximo 5 frases, "
     "usando SOMENTE os dados recebidos.\n"
     "Regras:\n"
     "- Comece pelo resultado: quem venceu e o placar. Se os dois times fizeram o mesmo número de gols, "
     "o jogo EMPATOU (nunca escreva \"venceu por 3 a 3\"); se houve pênaltis, diga quem venceu nos pênaltis.\n"
     "- Gol contra é feito pelo jogador indicado, mas conta para o time adversário.\n"
     "- Cite os autores dos gols (use a contagem de gols por jogador) e das assistências.\n"
     "- Use o nome mais conhecido do jogador (ex: Messi em vez do nome completo).\n"
     "- Mencione cartões vermelhos e a disputa de pênaltis, se houver.\n"
     "- Não invente lances, nomes ou números e não repita informações.\n"
     "- Português do Brasil, texto corrido, sem listas.\n\n"
     "Exemplos do formato esperado:\n"
     "\"O time A venceu o time B por 3 a 1. Os destaques foram os gols de João e Lucas, "
     "além de uma assistência de Ana.\"\n"
     "\"O time A e o time B empataram por 2 a 2, e o time B ficou com a vitória nos pênaltis por 4 a 3. "
     "Pedro marcou os dois gols do time A e Caio balançou a rede duas vezes pelo time B.\""),
    ("human", "{dados}"),
])


def sumarizar(match_id: int) -> str:
    return _gerar(PROMPT_RESUMO, {"dados": texto_da_partida(match_id)}, 0.3)


ESTILOS = {
    "formal": "Formal: técnico e objetivo, linguagem sóbria, como uma transmissão tradicional de rádio.",
    "humoristico": "Humorístico: descontraído e criativo, com piadas leves e trocadilhos, sem ofender ninguém.",
    "tecnico": "Técnico: análise detalhada dos lances, comentando a qualidade das chances (xG), "
               "as substituições e como elas mudaram o jogo.",
}

PROMPT_NARRACAO = ChatPromptTemplate.from_messages([
    ("system",
     "Você é um narrador de futebol. Conte a partida em ordem cronológica, em 3 a 5 parágrafos, "
     "em português do Brasil, usando apenas os eventos recebidos.\n"
     "Regras:\n"
     "- Não invente lances, jogadores ou números. Os dados não dizem como cada gol foi feito "
     "(cabeça, chute de fora, etc.), então não descreva isso.\n"
     "- Siga a ordem dos minutos e use o placar parcial informado em cada gol.\n"
     "- Dê destaque aos gols e cartões; cite as substituições de forma breve.\n"
     "- Use o nome mais conhecido dos jogadores (ex: Messi, Mbappé).\n"
     "- Texto corrido, sem títulos e sem listas.\n"
     "Estilo da narração: {estilo}"),
    ("human", "{dados}"),
])


def narrar(match_id: int, estilo: str = "formal") -> str:
    if estilo not in ESTILOS:
        raise ValueError(f"Estilo inválido. Use: {', '.join(ESTILOS)}")
    # o xG das finalizações só interessa para a análise técnica
    texto = texto_da_partida(match_id, com_finalizacoes=(estilo == "tecnico"))
    entrada = {"estilo": ESTILOS[estilo], "dados": texto}
    return _gerar(PROMPT_NARRACAO, entrada, 0.8 if estilo == "humoristico" else 0.4)
