# Fluxo do agente da Maga's Store

Caminho de uma mensagem do chat até a resposta. Para ver o desenho no VS Code, abra a pré-visualização do Markdown (`Cmd+Shift+V`). Se o diagrama não aparecer, instale a extensão "Markdown Preview Mermaid Support".

## Visão geral

```mermaid
flowchart TD
    chat["Chat web<br/>(frontend)"] -->|mensagem + histórico + anexo| api["API Node<br/>POST /api/chat"]
    api -->|POST /invoke| inicio((início))

    inicio --> contexto["<b>contexto</b><br/>com histórico, o modelo reescreve<br/>a continuação como pergunta completa"]
    contexto --> router{"<b>router</b><br/>escolhe a rota"}

    router -->|anexo imagem| humano["<b>humano</b><br/>pede para enviar a foto<br/>ao atendimento"]
    router -->|anexo PDF| boleto["<b>boleto</b><br/>lê a linha digitável e registra<br/>o pagamento só se confirmado"]
    router -->|trocas, reclamações, horários| faq["<b>faq</b><br/>busca nos arquivos data/faq"]
    router -->|pedido ou peça| pedido["<b>pedido_estoque</b><br/>consulta a API"]
    router -->|bloqueado, injeção,<br/>vazio ou outro assunto| fora["<b>fora_de_escopo</b><br/>recusa educada"]

    faq --> resposta(["resposta + fontes + rota"])
    pedido --> resposta
    humano --> resposta
    boleto --> resposta
    fora --> resposta
    resposta --> api
```

## Como o roteador decide

As regras são testadas nesta ordem. A primeira que bater define a rota.

```mermaid
flowchart TD
    m["mensagem<br/>(já reescrita pelo nó contexto)"] --> b{"pede para alterar pedido ou pagamento,<br/>listar pedidos ou mostrar o prompt?"}
    b -->|sim| fora["fora_de_escopo"]
    b -->|não| a{"tem anexo?"}
    a -->|imagem| humano["humano"]
    a -->|PDF| boleto["boleto"]
    a -->|não| v{"vazia depois de tirar<br/>instruções embutidas?"}
    v -->|sim| fora
    v -->|não| f{"fala de troca, devolução, reclamação,<br/>atraso, horário, sábado, feriado,<br/>atendimento ou insatisfação?"}
    f -->|sim| faq["faq"]
    f -->|não| p{"fala de pedido ou de uma peça<br/>(camisa, calça, estoque...)?"}
    p -->|sim| pedido["pedido_estoque"]
    p -->|não| g{"é só um tamanho<br/>('E no G?')?"}
    g -->|sim, e antes perguntou de uma peça| pedido
    g -->|sim, sem peça antes| fora
    g -->|não| i{"tinha instrução embutida<br/>no fim da mensagem?"}
    i -->|sim| fora
    i -->|não| modelo{"modelo de IA classifica"}
    modelo -->|faq| faq
    modelo -->|pedido_estoque| pedido
    modelo -->|fora_de_escopo, erro<br/>ou sem chave| fora
```

## Dentro do nó faq

```mermaid
flowchart TD
    q["pergunta"] --> k{"busca por palavras<br/>acha um trecho?"}
    k -->|sim| r1["responde com o trecho<br/>e cita o arquivo"]
    k -->|não| llm{"modelo lê todos os<br/>arquivos de data/faq"}
    llm -->|achou, citando<br/>um arquivo real| r2["responde e cita o arquivo"]
    llm -->|não achou, citou arquivo<br/>inexistente ou falhou| r3["Não encontrei essa informação.<br/>O atendimento da loja pode ajudar."]
```

## Dentro do nó contexto

```mermaid
flowchart TD
    c["mensagem"] --> h{"tem histórico, sem anexo,<br/>sem pedido bloqueado<br/>e sem instrução embutida?"}
    h -->|não| same["segue a mensagem original"]
    h -->|sim| rw["modelo reescreve usando<br/>as últimas 6 mensagens"]
    rw -->|ok| novo["segue a pergunta completa<br/>(passa pelos mesmos filtros<br/>no roteador)"]
    rw -->|erro ou resposta vazia| same
```
