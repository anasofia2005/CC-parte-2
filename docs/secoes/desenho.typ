#import "../lib.typ": *

= Decisões de desenho <sec-desenho>

A @tab-decisoes reúne as decisões principais, as alternativas que considerámos e a justificação. As mais importantes são desenvolvidas a seguir.

#figure(
  tabela((auto, auto, 1fr),
    [*Decisão*], [*Alternativa*], [*Justificação*],
    [Delimitação no TCP], [Delimitador de texto], [Cabeçalho fixo de 4 bytes com `length`: admite corpos binários e a leitura exata em ciclo não deixa ambiguidade.],
    [Cabeçalhos], [Campos de tamanho variável], [Campos fixos em _big-endian_: validação trivial e cabeçalho EventCast de tamanho constante (17 bytes).],
    [Ligação UDP à sessão], [Só o endereço de origem], [`session_id` aleatório de 32 bits e verificação do endereço anunciado: um datagrama de origem estranha é descartado.],
    [Porta UDP do cliente], [Descobri-la pelo 1.º datagrama], [Vai no `HELLO`: o _broker_ conhece o destino antes de haver dados, e a sessão precede o primeiro datagrama.],
    [Identificadores], [Um só campo], [`seq` por salto, `message_id` ponta a ponta: o `ACK` responde a uma transmissão; os duplicados identificam-se pela publicação.],
    [`message_id`], [Contador global], [Contador por tópico (1, 2, 3, ...): a chave `(topic, message_id)` fica contígua e o recetor guarda só um piso e um conjunto pequeno.],
    [Tópico no cabeçalho], [Identificador negociado], [_String_ no datagrama (até 255 bytes): auto-descritivo e sem estado de negociação; custa bytes por datagrama.],
    [Correspondência], [_Trie_ ou varrer subscritores], [Dicionário filtro → {sessão: qos}: com profundidade fixa um tópico só tem 3 chaves possíveis, logo 3 consultas por publicação.],
    [Cópia única], [Decidir no recetor], [No _broker_: segue um datagrama por subscritor; no recetor descartar-se-iam excedentes depois de atravessarem a rede.],
    [Fiabilidade], [_Stop-and-wait_, _go-back-N_], [_Selective repeat_ com `ACK` cumulativo e bitmap: retransmite só o que se perdeu. _Stop-and-wait_ é o primeiro passo.],
    [Datagramas inválidos], [Responder com erro], [Descartar em silêncio e contar: o UDP não tem canal de erro e responder amplificaria tráfego forjado.],
    [Concorrência], [Ciclo de eventos], [_Threads_ com _locks_: mais simples de raciocinar e de depurar.],
  ),
  caption: [Decisões de desenho, alternativas e justificação.],
) <tab-decisoes>

*Dois identificadores, dois âmbitos.* Uma publicação que atravessa vários _brokers_ é transmitida por emissores diferentes. O `seq` diz "este `ACK` responde a que transmissão" e só faz sentido entre dois vizinhos; o `message_id` diz "esta é a publicação tal" e viaja inalterado do publicador ao subscritor. Separá-los desde a primeira fase evita alterar o cabeçalho na quarta.

*Onde se decide a cópia única.* Um subscritor com os filtros `north/station7/temperature` e `north/station7/*` deve receber cada publicação uma vez. Se o recetor decidisse, chegaria um datagrama por filtro correspondido e os excedentes seriam descartados depois de ocuparem a rede. Decidimos no _broker_: a tabela devolve, para um tópico, um conjunto de subscritores (e não de filtros), pelo que segue um só datagrama por subscritor. Esta diferença vê-se numa captura (@sec-testes).

*A diferença entre G1 e G2 está numa linha.* A retransmissão é igual nos dois níveis; só o recetor decide, ao receber um `DATA`, se consulta a tabela de duplicados (@alg-recetor). Um sistema que eliminasse duplicados também em G1 teria um único mecanismo com dois nomes e a distinção deixaria de existir.
