#import "../lib.typ": *

= Arquitetura <sec-arq>

== Entidades e protocolos

O sistema tem três tipos de entidade, cada uma um processo sem interface de utilizador (@fig-arq): o publicador, que gera publicações com conteúdo sintético; o _broker_, que mantém as sessões e faz a correspondência entre publicações e subscrições; e o subscritor, que declara filtros e regista o que recebe. Os três arrancam pelo `run.sh`, fazem o que a configuração lhes diz e terminam sozinhos, por esgotamento de `duration` (_broker_ e subscritor) ou de `drain` (publicador).

#figure(
  block(width: 12.2cm, height: 3.1cm, {
    caixa(0cm, 0.5cm, 2.6cm, 1.9cm, [*Publicador* \ regista fluxos \ publica])
    caixa(4.8cm, 0.5cm, 2.6cm, 1.9cm, [*Broker* \ sessões \ tabela de subscrições \ estado por subscritor])
    caixa(9.6cm, 0.5cm, 2.6cm, 1.9cm, [*Subscritor* \ filtros \ registo de entregas])
    // SubControl (TCP): contínua, sem pontas
    linha(2.6cm, 0.95cm, 4.8cm, 0.95cm, thick: 1pt)
    linha(7.4cm, 0.95cm, 9.6cm, 0.95cm, thick: 1pt)
    rotulo(2.6cm, 0.55cm, 2.2cm, [SubControl (TCP)])
    rotulo(7.4cm, 0.55cm, 2.2cm, [SubControl (TCP)])
    // EventCast (UDP): tracejada, com pontas
    linha(2.6cm, 1.85cm, 4.8cm, 1.85cm, dash: "dashed", color: rgb("#1f5fa8"))
    linha(7.4cm, 1.85cm, 9.6cm, 1.85cm, dash: "dashed", color: rgb("#1f5fa8"))
    ponta(4.8cm, 1.85cm, 1, color: rgb("#1f5fa8"))
    ponta(9.6cm, 1.85cm, 1, color: rgb("#1f5fa8"))
    rotulo(2.6cm, 1.45cm, 2.2cm, [EventCast (UDP)])
    rotulo(7.4cm, 1.45cm, 2.2cm, [EventCast (UDP)])
  }),
  kind: image, supplement: [Figura],
  caption: [As três entidades e os dois protocolos. A sessão SubControl precede o primeiro datagrama EventCast.],
) <fig-arq>

== Estado mantido por cada processo

A @tab-estado-proc indica o que cada processo guarda. Todo o estado de entrega é *por subscritor*: nada é partilhado entre subscritores, para que um que deixou de confirmar não atrase os restantes.

#figure(
  tabela((auto, 1fr, auto),
    [*Processo*], [*Estado*], [*Fase*],
    [Broker], [Sessões ativas: `session_id` → papel, `id`, IP, porta UDP anunciada, socket TCP, tópicos registados (publicador) e contador de `seq` para esse cliente], [1],
    [], [Tabela de subscrições: filtro → {`session_id`: qos}], [1],
    [], [Por subscritor: janela, mapa `seq` → (datagrama, instante, tentativas), RTO estimado, instante do último `ACK`, fila limitada], [2],
    [], [Tabela de duplicados por tópico (eliminação de repetições de publicadores em qos=2)], [3],
    [Publicador], [Sockets TCP e UDP, `session_id`, porta de dados do _broker_, contador de `seq` do salto, contador de `message_id` por fluxo], [1],
    [], [Janela de envio e temporizadores de retransmissão até `drain`], [2],
    [Subscritor], [Sockets TCP e UDP, `session_id`, endereço do _broker_ (só aceita datagramas dele)], [1],
    [], [Tabela de duplicados por tópico (qos=2), números de sequência esperados para o `ACK`], [2--3],
  ),
  caption: [Estado de cada processo e fase em que passa a existir.],
) <tab-estado-proc>

== Modelo de execução

Optámos por _threads_ com estado partilhado protegido por _locks_, por serem simples de raciocinar. O _broker_ tem a _thread_ principal a aceitar ligações TCP, uma _thread_ por cliente SubControl e uma _thread_ para o ciclo de receção UDP; a tabela de subscrições e o dicionário de sessões têm cada um o seu _lock_. O publicador tem uma _thread_ por fluxo `publish`, cada uma ao seu ritmo, a partilhar o socket UDP e um contador de `seq` seguro entre _threads_. O subscritor tem um único ciclo de receção com temporizador de 0,2 s, que serve também para verificar o fim de `duration`.

== Organização do código

#figure(
  tabela((auto, 1fr),
    [*Módulo*], [*Responsabilidade*],
    [`run.sh`, `main.py`], [Arranque: papel, `--id` e `--config`; resolve os próprios caminhos],
    [`config.py`], [Leitura do ficheiro de configuração (chaves das Tabelas 4 e 5 do enunciado), com validação],
    [`eventlog.py`], [Registo `<timestamp_ms> <id> <tópico> <message_id>`, com relógio Unix e _flush_ por linha],
    [`subcontrol/header.py`], [Cabeçalho de 4 bytes e corpo de cada mensagem SubControl],
    [`subcontrol/framing.py`], [Delimitação sobre a _stream_ TCP: leitura exata de N bytes],
    [`subcontrol/client.py`], [Lado cliente da sessão: ligação com tentativas, `HELLO`, pedidos, `BYE`],
    [`eventcast/header.py`], [Cabeçalhos `DATA` e `ACK`, validação, aritmética de `seq` com volta],
    [`broker/subscriptions.py`], [Validação de tópicos e filtros; tabela de subscrições e correspondência],
    [`broker/broker.py`], [Sessões, plano de controlo e entrega aos subscritores],
    [`publisher/`, `subscriber/`], [Os dois papéis de cliente],
  ),
  caption: [Módulos do código em `src/` e respetivas responsabilidades.],
) <tab-codigo>

== Contrato de execução e ambiente de teste

O sistema é lançado, configurado e observado apenas através da linha de comandos (`./run.sh <papel> --id <id> --config <ficheiro>`), do ficheiro de configuração e do registo de entregas. A configuração é lida no arranque e não há valores por omissão: as portas do _broker_ vêm sempre de fora, e os clientes só recebem o plano de controlo, obtendo a porta de dados pelo SubControl. Cada subscritor e cada publicador escreve uma linha por publicação entregue ou publicada; o `message_id` é a mesma cadeia nos dois registos, o que permite conferir um com o outro.

O ambiente de teste é a topologia da @fig-topo: quatro _routers_ em anel (OSPF) e cinco LAN, uma por papel, construída no CORE. O sistema não depende dela: recebe endereços e portas pela configuração, e a topologia serve para testar sob perda (`tc netem` nas ligações L1 a L4) e para medir por ligação na quarta fase.

#figure(
  block(width: 12.2cm, height: 5.5cm, {
    // routers
    caixa(3.6cm, 0.9cm, 1.3cm, 0.8cm, [*r1*], fill: luma(220))
    caixa(7.3cm, 0.9cm, 1.3cm, 0.8cm, [*r2*], fill: luma(220))
    caixa(7.3cm, 3.9cm, 1.3cm, 0.8cm, [*r3*], fill: luma(220))
    caixa(3.6cm, 3.9cm, 1.3cm, 0.8cm, [*r4*], fill: luma(220))
    // ligações do anel
    linha(4.9cm, 1.3cm, 7.3cm, 1.3cm, thick: 1.6pt)
    linha(7.95cm, 1.7cm, 7.95cm, 3.9cm, thick: 1.6pt)
    linha(7.3cm, 4.3cm, 4.9cm, 4.3cm, thick: 1.6pt)
    linha(4.25cm, 3.9cm, 4.25cm, 1.7cm, thick: 1.6pt)
    rotulo(4.9cm, 0.9cm, 2.4cm, [L1 · 10.0.11.0/24])
    rotulo(8.05cm, 2.6cm, 2.2cm, [L2 · 10.0.12.0/24], al: left)
    rotulo(4.9cm, 4.4cm, 2.4cm, [L3 · 10.0.13.0/24])
    rotulo(2.1cm, 2.6cm, 2.05cm, [L4 · 10.0.14.0/24], al: right)
    rotulo(5.0cm, 2.55cm, 2.3cm, [anel OSPF], size: 7pt)
    // LAN
    caixa(0cm, 0.1cm, 2.3cm, 0.85cm, [*sw1* · pub1–3 \ 10.0.1.0/24], fill: rgb("#d8eef0"))
    caixa(0cm, 1.25cm, 2.3cm, 0.85cm, [*sw2* · sub1–6 \ 10.0.2.0/24], fill: rgb("#d8eef0"))
    caixa(9.8cm, 0.9cm, 2.3cm, 0.8cm, [*sw3* · broker1 \ 10.0.3.0/24], fill: rgb("#e6dff2"))
    caixa(9.8cm, 3.9cm, 2.3cm, 0.8cm, [*sw4* · broker2 \ 10.0.4.0/24], fill: rgb("#e6dff2"))
    caixa(0cm, 3.9cm, 2.3cm, 0.8cm, [*sw5* · broker3 \ 10.0.5.0/24], fill: rgb("#e6dff2"))
    linha(2.3cm, 0.55cm, 3.6cm, 1.1cm, dash: "dashed", thick: 0.7pt)
    linha(2.3cm, 1.7cm, 3.6cm, 1.5cm, dash: "dashed", thick: 0.7pt)
    linha(8.6cm, 1.3cm, 9.8cm, 1.3cm, dash: "dashed", thick: 0.7pt)
    linha(8.6cm, 4.3cm, 9.8cm, 4.3cm, dash: "dashed", thick: 0.7pt)
    linha(2.3cm, 4.3cm, 3.6cm, 4.3cm, dash: "dashed", thick: 0.7pt)
  }),
  kind: image, supplement: [Figura],
  caption: [Topologia de teste: quatro _routers_ em anel e cinco LAN. Nas três primeiras fases corre só o _broker1_.],
) <fig-topo>
