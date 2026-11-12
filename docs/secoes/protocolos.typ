#import "../lib.typ": *

= Especificação dos protocolos <sec-prot>

O sistema usa dois protocolos aplicacionais sobre transportes distintos, TCP [5] e UDP [4], com os planos de controlo e de dados separados (@tab-planos). Toda a informação de controlo viaja em cabeçalhos binários, em _network byte order_ (_big-endian_); o conteúdo transportado é opaco para o protocolo. Não foram usadas bibliotecas de serialização.

#figure(
  tabela((auto, 1fr, 1fr),
    [*Aspeto*], [*SubControl*], [*EventCast*],
    [Transporte], [TCP], [UDP],
    [Plano], [Controlo], [Dados],
    [Serve para], [Sessão, registo, subscrição, terminação, expulsão], [Publicações e entregas, e respetivas confirmações],
    [Fiabilidade], [Do TCP, mais delimitação de mensagens], [Implementada ao nível aplicacional: sequência, `ACK`, retransmissão, duplicados],
    [Regra], [A sessão existe antes do primeiro datagrama], [Só usa o que o SubControl combinou],
  ),
  caption: [Os dois protocolos e a separação entre planos.],
) <tab-planos>

== SubControl (plano de controlo, TCP)

=== Delimitação de mensagens

O TCP entrega uma sequência de bytes e não de mensagens. Cada mensagem SubControl começa por um cabeçalho fixo de 4 bytes (@tab-sc-hdr), seguido de um corpo de `length` bytes. O recetor lê exatamente 4 bytes, interpreta o cabeçalho, lê exatamente `length` bytes e repete. Cada leitura é feita em ciclo até completar o número de bytes pedido, porque um só `recv` pode devolver menos (ou juntar várias mensagens). Um cabeçalho com `type` desconhecido, ou com `length` acima de 1024 bytes, é uma violação do protocolo: o recetor fecha a ligação.

#figure(
  tabela((auto, auto, auto, 1fr),
    [*Campo*], [*Offset*], [*Bytes*], [*Significado*],
    [`type`], [0], [1], [Tipo da mensagem (@tab-sc-msg)],
    [`flags`], [1], [1], [Reservado; 0],
    [`length`], [2], [2], [Tamanho do corpo em bytes],
  ),
  caption: [Cabeçalho do SubControl (4 bytes).],
) <tab-sc-hdr>

=== Mensagens

#figure(
  tabela((auto, auto, auto, 1fr),
    [*Tipo*], [*Cód.*], [*Sentido*], [*Corpo (campo: bytes)*],
    [`HELLO`], [1], [cliente → broker], [`role`: 1 (1 = pub, 2 = sub, 3 = broker); `udp_port`: 2; `id_len`: 1; `id`: `id_len`],
    [`HELLO_ACK`], [2], [broker → cliente], [`status`: 1; `session_id`: 4; `data_port`: 2],
    [`REGISTER`], [3], [pub → broker], [`req_id`: 2; `qos`: 1; `topic_len`: 1; `topic`],
    [`SUBSCRIBE`], [4], [sub → broker], [`req_id`: 2; `qos`: 1; `filter_len`: 1; `filter`],
    [`UNSUBSCRIBE`], [5], [sub → broker], [`req_id`: 2; `filter_len`: 1; `filter`],
    [`REQ_ACK`], [6], [broker → cliente], [`req_id`: 2; `status`: 1 (0 = ok, 1 = recusado)],
    [`BYE`], [7], [ambos], [`reason`: 1 (0 = normal, 1 = expulso)],
    [`BYE_ACK`], [8], [ambos], [vazio],
    [`ROUTE_ADD`], [9], [broker ↔ broker], [Fase 4 (proposta): `filter_len`: 1; `filter`],
    [`ROUTE_DEL`], [10], [broker ↔ broker], [Fase 4 (proposta): `filter_len`: 1; `filter`],
  ),
  caption: [Mensagens do SubControl. Os corpos são validados: um corpo truncado, ou cujo texto não tem o tamanho anunciado, é erro de protocolo.],
) <tab-sc-msg>

=== Sessão, terminação e expulsão

O cliente liga-se por TCP à `broker_control` (com tentativas durante 3 s, porque todos os processos arrancam ao mesmo tempo) e envia `HELLO` com o seu papel, a porta UDP onde recebe datagramas e o seu `id`. O _broker_ responde com `HELLO_ACK`, que traz o `session_id` (32 bits, aleatório e não nulo) e a `data_port` do plano de dados. O cliente só envia o primeiro datagrama EventCast depois de receber o `HELLO_ACK`. O endereço IP do cliente é o da ligação TCP; só a porta UDP viaja no `HELLO`. O _broker_ espera até 5 s pelo `HELLO` e fecha a ligação se a primeira mensagem for outra.

Os pedidos `REGISTER`, `SUBSCRIBE` e `UNSUBSCRIBE` são confirmados por `REQ_ACK` com o mesmo `req_id`. Um pedido inválido (qos fora de 1 e 2, tópico que não tem três níveis, filtro com o carácter universal fora do fim) recebe `status = 1` e a sessão continua; uma mensagem que o papel não pode enviar (por exemplo, um publicador a subscrever) fecha a ligação. A terminação ordenada usa `BYE` e `BYE_ACK`. A expulsão de um subscritor que deixou de confirmar (@sec-fiabilidade) é feita com `BYE` (`reason = 1`), seguido do fecho do socket TCP e do descarte da fila desse subscritor. O mesmo mecanismo de sessão serve entre _brokers_, com `role = 3`.

== EventCast (plano de dados, UDP)

=== Cabeçalhos

O datagrama `DATA` tem um cabeçalho fixo de 17 bytes (@tab-ec-hdr), seguido de `topic` (`topic_len` bytes) e de `payload` (`payload_len` bytes, até 1200 para evitar fragmentação IP).

#figure(
  tabela((auto, auto, auto, 1fr),
    [*Campo*], [*Offset*], [*Bytes*], [*Significado*],
    [`type`], [0], [1], [1 = `DATA`, 2 = `ACK`],
    [`flags`], [1], [1], [Bits 0–1: qos (1 ou 2); bit 2: retransmissão; bit 3: encaminhado entre _brokers_],
    [`session_id`], [2], [4], [Sessão SubControl do cliente a que o fluxo pertence],
    [`seq`], [6], [4], [Número de sequência do salto: só tem significado entre dois vizinhos],
    [`message_id`], [10], [4], [Identificador da publicação, inalterado de ponta a ponta],
    [`topic_len`], [14], [1], [Tamanho do tópico],
    [`payload_len`], [15], [2], [Tamanho do conteúdo],
  ),
  caption: [Cabeçalho do `DATA` do EventCast (17 bytes).],
) <tab-ec-hdr>

#figure(
  tabela((auto, auto, auto, 1fr),
    [*Campo*], [*Offset*], [*Bytes*], [*Significado*],
    [`type`], [0], [1], [2 = `ACK`],
    [`flags`], [1], [1], [Reservado; 0],
    [`session_id`], [2], [4], [Sessão do cliente],
    [`ack_seq`], [6], [4], [Próximo `seq` esperado (confirmação cumulativa)],
    [`sack`], [10], [4], [Bitmap: o bit _i_ indica que `ack_seq` + 1 + _i_ já foi recebido],
  ),
  caption: [Mensagem `ACK` do EventCast (14 bytes). O recetor confirma cada `DATA` recebido, incluindo duplicados.],
) <tab-ec-ack>

=== Validação, truncagem e _wrap-around_

Um datagrama é descartado em silêncio, e contado, se: for mais curto que o cabeçalho; o seu tamanho for diferente de 17 + `topic_len` + `payload_len` (ou de 14, num `ACK`); o `type` for desconhecido; os bits de qos forem 0 ou 3; ou o tópico não for UTF-8 válido. Além disso, o _broker_ descarta um `DATA` cujo `session_id` não seja o de uma sessão ativa de publicador, cujo endereço de origem não seja o anunciado no `HELLO`, ou cujo tópico o publicador não tenha registado; o subscritor só aceita datagramas vindos do endereço do _broker_ e com o seu próprio `session_id`.

O `seq` tem 32 bits e dá a volta: o contador começa em 1 e, depois de $2^32 - 1$, passa a 0 (aritmética módulo $2^32$, como no TCP). A comparação usa aritmética modular, $a < b$ se $(b - a) mod 2^32 < 2^31$, e como a janela é muito inferior a $2^31$ não há ambiguidade.

== Fiabilidade sobre UDP <sec-fiabilidade>

O mecanismo escolhido é _sliding window_ com _selective repeat_, de janela $W$ (valor inicial: 16). O emissor mantém, por destinatário, um mapa `seq` → (datagrama, instante de envio, tentativas). O recetor confirma com `ACK` cumulativo (`ack_seq`) mais o bitmap `sack` [3], pelo que o emissor retransmite apenas o que se perdeu e não tudo o que vinha a seguir. A mesma implementação serve de _stop-and-wait_ com $W = 1$; a janela altera-se com a variável de ambiente `EVENTCAST_WINDOW`, para comparar os dois modos. O bitmap `sack` descreve 32 números de sequência, pelo que $W ≤ 32$, e um `DATA` mais de 32 à frente do esperado é ignorado. O recetor envia sempre `ACK`, mesmo para um duplicado: um duplicado só existe se o `ACK` anterior se perdeu, e sem novo `ACK` o emissor retransmitiria indefinidamente.

#figure(
  tabela((auto, auto, 1fr, auto),
    [*Temporizador*], [*Valor*], [*Quando expira*], [*Estado*],
    [RTO], [200 ms inicial; depois adaptativo [2]], [Retransmite só esse `seq`, com o bit de retransmissão; RTO duplica até ao teto de 2 s], [Feito],
    [`evict_after`], [da configuração], [O _broker_ expulsa o subscritor: `BYE`, fecha o TCP, descarta a fila], [Feito],
    [_Tick_ do _broker_], [50 ms (inicial)], [Verifica RTOs e prazos de expulsão], [Feito],
    [Ligação TCP do cliente], [3 s], [O cliente desiste do `connect`], [Feito],
    [Resposta a um pedido], [3 s], [O cliente desiste do pedido SubControl], [Feito],
    [`HELLO` no _broker_], [5 s], [O _broker_ fecha a ligação sem `HELLO`], [Feito],
  ),
  caption: [Temporizadores e comportamento à expiração. O RTO inicial, o teto e o _tick_ são valores iniciais, por confirmar com `tc netem`.],
) <tab-timers>

O RTO adaptativo segue a estimativa de RTT suavizado e variância usada no TCP [2], sem medir o RTT em retransmissões. Para a expulsão, o _broker_ guarda por subscritor o instante do último `ACK` e o instante em que passou a haver algo pendente, e expulsa quando o intervalo desde o maior dos dois atinge `evict_after`: nem antes (perder-se-ia um subscritor vivo) nem muito depois (acumular-se-iam filas para subscritores que já não existem). A verificação corre no ciclo de 50 ms do _broker_; nos testes, com `evict_after = 2`, a expulsão ocorreu entre 2,0 e 2,5 s depois do último `ACK`.

== Garantias de entrega: G1 e G2 <sec-garantias>

A retransmissão é a mesma nos dois níveis; a diferença está na decisão do recetor ao receber um `DATA` (@alg-recetor). Em G1 uma publicação retransmitida fica registada tantas vezes quantas chegar; em G2 o registo nunca tem a mesma publicação duas vezes. Numa rede que perde pacotes não é possível garantir que uma mensagem seja _transmitida_ exatamente uma vez; o que se garante é que o subscritor nunca a _registe_ repetida.

#figure(
  align(left)[
    ```
    ao receber DATA:
        enviar ACK                         # sempre, mesmo para duplicados
        se qos == 2 e (topic, message_id) já visto:
            descartar
        senão:
            se qos == 2: marcar como visto
            escrever linha no registo
    ```
  ],
  caption: [Decisão do recetor: a única diferença entre G1 e G2.],
  kind: "algoritmo",
  supplement: [Algoritmo],
) <alg-recetor>

A chave de duplicados é `(topic, message_id)`, única porque dois publicadores nunca partilham um tópico. Como o `message_id` é um contador por tópico, guarda-se por tópico um piso (todos os identificadores até esse valor foram vistos) e o conjunto dos que o ultrapassam, o que limita a memória. Em G2 o _broker_ também eliminará as retransmissões do publicador antes do _fan-out_, para poupar rede (por implementar: hoje reencaminha tudo o que chega, o que em G1 é admissível); o subscritor mantém a sua própria tabela, porque as retransmissões do _broker_ geram duplicados. A garantia de uma entrega é a mais fraca entre a do fluxo e a da subscrição: quem publica decide quanto vale o que publica.

== Fan-out e correspondência de filtros

Um tópico de publicação tem sempre três níveis, `regiao/estacao/metrica`, sem carácter universal; um filtro é um tópico completo ou um prefixo terminado em `/*`. Com profundidade fixa, um tópico `a/b/c` só pode corresponder às chaves `a/b/c`, `a/b/*` e `a/*`. O _broker_ guarda um dicionário filtro → {sessão: qos} e faz três consultas por publicação; a união dos resultados dá uma entrada por subscritor, com o qos mais forte dos filtros sobrepostos, o que implementa a cópia única. O qos da entrega é o mínimo entre o do fluxo e esse valor, e viaja nos `flags` do `DATA`.

Por subscritor, o _broker_ mantém estado independente (janela, mapa de pendentes, RTO, último `ACK`) com fila limitada. Um subscritor parado só enche a sua fila e acaba expulso, sem atrasar os restantes.

== Brokers vizinhos (quarta fase) <sec-brokers>

#todo[Secção por rever depois de decidir entre _flooding_ e propagação de subscrições. O que se segue é a proposta de partida.]

Dois _brokers_ vizinhos estabelecem sessão SubControl (`HELLO` com `role = 3`) e trocam a porta de dados. As publicações seguem em `DATA` com o bit de encaminhamento e o `message_id` inalterado, com um `seq` novo por salto. Com _flooding_, cada _broker_ reenvia a todos os vizinhos exceto aquele de onde veio (_split horizon_); sem esta exceção, dois vizinhos devolver-se-iam cada publicação indefinidamente. Com propagação de subscrições, os _brokers_ trocam `ROUTE_ADD` e `ROUTE_DEL`, mantêm uma tabela prefixo → vizinho e, quando uma sessão se estabelece, cada lado envia os filtros que já tem, para apanhar subscrições feitas antes ou depois do arranque. O flooding desloca custo para o plano de dados (uma publicação que ninguém subscreve atravessa a linha inteira); a propagação desloca-o para o plano de controlo. O custo de cada abordagem mede-se em datagramas por publicação e em pacotes de controlo em cada ligação entre _brokers_.
