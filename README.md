# Análise de Partidas de Futebol com LLM

Aplicação que usa os dados abertos da [StatsBomb](https://github.com/statsbomb/open-data) para:

- **Resumir uma partida** em texto, a partir dos eventos principais (gols, assistências, cartões e substituições);
- **Narrar a partida** em três estilos: formal, humorístico ou técnico;
- **Montar o perfil de um jogador** com minutos jogados, passes, finalizações, gols, assistências e desarmes;
- **Responder perguntas sobre a partida** com um agente ReAct (LangChain), como *"Quem deu mais passes?"*.

O projeto tem duas versões independentes que cobrem as mesmas funções: uma **API em FastAPI** e uma **interface em Streamlit**. As duas usam o mesmo código de dados e de LLM, que fica na pasta `app/`.

## Estrutura

```
app/
  dados.py          busca a partida na StatsBomb, eventos principais e estatísticas
  llm.py            resumo e narração com LLM (prompts ficam aqui)
  agente.py         agente ReAct e suas ferramentas
  api/
    main.py         cria a API e trata os erros
    rotas.py        endpoints
    schemas.py      modelos Pydantic de entrada e saída
streamlit_app.py    interface
requirements.txt
```

## Como configurar e executar

Precisa de Python 3.11 ou superior (testei no 3.13).

```powershell
python -m venv .venv
.venv\Scripts\activate          # no Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

O LLM usado é o `openai/gpt-oss-20b` pela API do [Groq](https://console.groq.com/keys) (tem plano gratuito). Crie uma chave e coloque na variável de ambiente:

```powershell
$env:GROQ_API_KEY="sua_chave"   # no Linux/Mac: export GROQ_API_KEY="sua_chave"
```

**API:**

```
uvicorn app.api.main:app --reload
```

A documentação interativa fica em http://127.0.0.1:8000/docs, onde dá para testar cada endpoint.

**Interface:**

```
streamlit run streamlit_app.py
```

## Endpoints

Todos recebem JSON via `POST`. As entradas e saídas são validadas com Pydantic.

| Rota | Entrada | Saída |
|---|---|---|
| `/match_summary` | `match_id` | placar e resumo em texto |
| `/player_profile` | `match_id`, `jogador` (nome ou parte dele) | estatísticas do jogador |
| `/narration` | `match_id`, `estilo` (`formal`, `humoristico` ou `tecnico`) | narração em texto |
| `/ask` | `match_id`, `pergunta` | resposta do agente |

Erros: partida ou jogador não encontrado retorna `404`, entrada inválida retorna `422` e falha no LLM (chave ausente, limite do Groq, etc.) retorna `503` com a mensagem do problema.

## Exemplos

Nos exemplos usei a partida `3869685` (final da Copa de 2022, Argentina x França). Outra opção é a `8658` (final da Copa de 2018).

**Dados brutos** (`app/dados.py`):

```python
from app.dados import buscar_partida
eventos = buscar_partida(3869685)   # DataFrame com 4407 eventos e 94 colunas
```

**Perfil do jogador**

```
curl -X POST http://127.0.0.1:8000/player_profile -H "Content-Type: application/json" -d "{\"match_id\": 3869685, \"jogador\": \"messi\"}"
```

```json
{
  "jogador": "Lionel Andrés Messi Cuccittini",
  "time": "Argentina",
  "minutos_jogados": 124,
  "passes": 60,
  "passes_certos": 49,
  "finalizacoes": 5,
  "gols": 2,
  "assistencias": 0,
  "desarmes": 2
}
```

**Partida inexistente**

```json
// entrada: {"match_id": 123}
{"detail": "Partida 123 não encontrada na StatsBomb."}
```

## Interface (Streamlit)

Na barra lateral escolho a partida pelo ID. A tela mostra o placar e tem as abas:

- **Resumo e narração**: gera o resumo e a narração no estilo escolhido;
- **Eventos**: tabela dos eventos principais com filtro por tipo (gols, cartões, etc.);
- **Jogador**: perfil do jogador escolhido, gráfico de barras com o top 10 de uma estatística e a tabela completa;
- **Comparar jogadores**: tabela e gráfico lado a lado de dois jogadores;
- **Perguntar ao agente**: chat com o agente ReAct.

## Como funciona

- **Sumarização**: os eventos principais viram um texto simples, que vai de uma vez só para o modelo (técnica *stuff*). O prompt define o papel (jornalista esportivo), as regras (começar pelo resultado, não inventar dados, até 5 frases) e traz um exemplo do formato esperado.
- **Narração**: mesmo texto de eventos, mais a lista de finalizações com o xG. Cada estilo troca a instrução no prompt e o humorístico usa uma temperatura mais alta.
- **Agente ReAct**: criado com `create_agent` do LangChain e três ferramentas:
  - `consultar_eventos`: gols, cartões, substituições, finalizações...
  - `ranking_jogadores`: top 5 de uma estatística, no jogo todo ou só em um tempo;
  - `comparar_jogadores`: estatísticas de dois jogadores lado a lado.

  O agente decide qual ferramenta chamar a partir da pergunta e responde só com o que as ferramentas retornam.
- **Erros**: o modelo tem timeout e novas tentativas; qualquer falha vira uma mensagem clara na API e na interface. As ferramentas do agente devolvem texto explicando o problema (jogador não encontrado, estatística inválida), assim o modelo consegue se corrigir.

Observações sobre os dados:

- A disputa de pênaltis não entra nas estatísticas, só no placar.
- Desarmes são os duelos do tipo *Tackle* da StatsBomb.
- Minutos jogados são calculados pela escalação inicial, substituições e expulsões.
