// Relatório TP2 — CC 2026/2027 — ficheiro único (tudo incluído).
// Compilar com:  typst compile relatorio-completo.typ
// Layout aproximado do LNCS; confirmar contra as instruções da Springer.

// ===== funções auxiliares =====
// Funções auxiliares partilhadas por todas as secções.

#let tabela(columns, ..cells) = table(
  columns: columns,
  inset: 3.5pt,
  stroke: 0.4pt + luma(120),
  fill: (_, y) => if y == 0 { luma(230) } else { none },
  align: left + horizon,
  ..cells,
)

// Marcador de conteúdo por completar (aparece destacado no PDF).
#let todo(body) = block(
  width: 100%, fill: rgb("#fff4cc"), stroke: 0.5pt + rgb("#d9a400"),
  inset: 5pt, radius: 2pt, breakable: false,
)[#text(size: 9pt)[*A completar:* #body]]

// ---- desenho nativo -------------------------------------------------------
#let ponta(x, y, dir, color: black) = place(top + left,
  polygon(fill: color, stroke: none,
    (x, y), (x - dir * 4.5pt, y - 2.2pt), (x - dir * 4.5pt, y + 2.2pt)))

#let linha(x1, y1, x2, y2, dash: none, thick: 1pt, color: luma(90)) = place(
  top + left,
  line(start: (x1, y1), end: (x2, y2),
    stroke: if dash == none { (paint: color, thickness: thick) }
            else { (paint: color, thickness: thick, dash: dash) }))

#let caixa(x, y, w, h, body, fill: luma(240)) = place(top + left, dx: x, dy: y,
  rect(width: w, height: h, fill: fill, stroke: 0.6pt, radius: 2pt, inset: 2pt,
    align(center + horizon, text(size: 7pt, body))))

#let rotulo(x, y, w, body, size: 6.5pt, al: center) = place(top + left,
  dx: x, dy: y, box(width: w, align(al, text(size: size, body))))

// Diagrama de sequência. actors: lista de nomes; msgs: lista de dicionários
// (a: origem, b: destino, label: conteúdo, udp: bool, lost: bool).
// Linha contínua = TCP (SubControl); tracejada = UDP (EventCast); × = perdido.
#let seqdiag(actors, msgs, width: 12.2cm, row: 21pt) = {
  let n = actors.len()
  let gap = width / n
  let xs = range(n).map(i => gap * (i + 0.5))
  let y0 = 22pt
  let h = y0 + row * (msgs.len() + 0.8)
  let azul = rgb("#1f5fa8")
  let verm = rgb("#c0392b")
  block(width: width, height: h, breakable: false, {
    for (i, a) in actors.enumerate() {
      place(top + left, dx: xs.at(i) - 1.7cm, dy: 0pt,
        box(width: 3.4cm, height: 16pt, fill: luma(235), stroke: 0.5pt,
          radius: 2pt, align(center + horizon,
            text(size: 7.5pt, weight: "bold", a))))
      place(top + left, line(start: (xs.at(i), 16pt), end: (xs.at(i), h),
        stroke: (paint: luma(150), thickness: 0.5pt, dash: "dotted")))
    }
    for (j, m) in msgs.enumerate() {
      let y = y0 + row * (j + 1)
      let x1 = xs.at(m.a)
      let x2 = xs.at(m.b)
      let dir = if x2 > x1 { 1 } else { -1 }
      let udp = m.at("udp", default: false)
      let lost = m.at("lost", default: false)
      let cor = if lost { verm } else if udp { azul } else { black }
      let xe = if lost { x1 + (x2 - x1) * 0.6 } else { x2 }
      let st = if udp { (paint: cor, thickness: 0.7pt, dash: "dashed") }
               else { (paint: cor, thickness: 0.7pt) }
      place(top + left, line(start: (x1, y), end: (xe, y), stroke: st))
      if lost {
        place(top + left, dx: xe - 2.5pt, dy: y - 6pt,
          text(size: 10pt, fill: verm, weight: "bold")[×])
      } else {
        ponta(x2, y, dir, color: cor)
      }
      place(top + left, dx: calc.min(x1, x2), dy: y - 19pt,
        box(width: calc.abs(x2 - x1), height: 17pt,
          align(center + bottom, {
            show raw: set text(size: 6.3pt)
            text(size: 6.3pt, fill: cor, m.label)
          })))
    }
  })
}

// ===== configuração e título =====
// Relatório TP2 — CC 2026/2027. Compilar com:  typst compile docs/relatorio.typ
// Layout aproximado do LNCS (bloco de texto 12,2 x 19,3 cm). Para a entrega
// final, confirmar contra as instruções para autores da Springer.

#set document(title: "Sistema de Vigilância e Alerta Ambiental")
#set page(width: 15.5cm, height: 23.5cm, margin: (x: 1.65cm, y: 2.1cm),
  numbering: "1")
#set text(font: ("New Computer Modern", "Libertinus Serif"), size: 10pt, lang: "pt")
#set par(justify: true, leading: 0.58em, spacing: 0.9em)
#set heading(numbering: "1.1", supplement: [Secção])
#show heading: set block(above: 1.3em, below: 0.7em)
#show heading.where(level: 1): set text(size: 12pt, weight: "bold")
#show heading.where(level: 2): set text(size: 10pt, weight: "bold")
#show heading.where(level: 3): set text(size: 10pt, weight: "regular", style: "italic")
#show figure: set block(breakable: true)
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.where(kind: table): set text(size: 8.5pt)
#show figure.caption: set text(size: 8.5pt)
#show figure.caption: set block(sticky: true)
#show raw: set text(size: 8.5pt)
#show table: set par(justify: false)
#show link: set text(fill: rgb("#1f5fa8"))

#align(center)[
  #text(size: 14pt, weight: "bold")[Um Sistema de Publicação/Subscrição para \
  Vigilância e Alerta Ambiental: os Protocolos SubControl e EventCast]
  #v(0.9em)
  Nome 1 (a00000), Nome 2 (a00000), Nome 3 (a00000) \
  #text(size: 9pt)[Grupo PLx-Gy · Licenciatura em Engenharia Informática \
  Universidade do Minho · Comunicações por Computador · 2026/2027]
]
#v(0.6em)

#pad(x: 1cm)[
  #set text(size: 9pt)
  #set par(leading: 0.5em)
  *Resumo.* Descrevemos o desenho e a implementação, de raiz, de um sistema de
  publicação/subscrição para monitorização ambiental. O sistema assenta em dois
  protocolos aplicacionais com cabeçalhos binários: o SubControl, sobre TCP, trata
  da sessão e das subscrições; o EventCast, sobre UDP, transporta as publicações e
  implementa ao nível aplicacional a fiabilidade de que o UDP não dispõe. Distinguimos
  duas garantias de entrega, _at-least-once_ e _exactly-once_ no registo do recetor,
  que partilham o mesmo mecanismo de retransmissão e diferem numa única decisão do
  recetor. Apresentamos a arquitetura, as decisões de desenho, a especificação dos
  protocolos, uma execução simulada e os testes realizados.

  *Palavras-chave:* publicação/subscrição · UDP · fiabilidade aplicacional ·
  _selective repeat_ · _exactly-once_
]

// ===== introducao =====
= Introdução

A monitorização ambiental em larga escala (deteção de incêndios, qualidade do ar, meteorologia) assenta em sensores dispersos por território, com conectividade irregular, e em vários consumidores da mesma informação, cada um interessado num subconjunto diferente dos dados. O padrão de publicação/subscrição responde a este cenário: os produtores não conhecem os consumidores, os consumidores declaram interesses e um intermediário, o _broker_, faz corresponder uns aos outros [1].

Neste trabalho desenvolvemos de raiz um sistema deste tipo e os dois protocolos aplicacionais que o suportam. O *SubControl*, sobre TCP, é o plano de controlo: sessão, registo de publicadores, subscrição e terminação. O *EventCast*, sobre UDP, é o plano de dados: transporta as publicações do sensor para o _broker_ e deste para cada subscritor interessado. Como o UDP não garante entrega, ordem nem ausência de duplicados, a numeração de sequência, as confirmações, a retransmissão, os temporizadores e a deteção de duplicados são implementados por nós ao nível aplicacional. Usámos apenas a biblioteca padrão de Python 3 e sockets TCP e UDP diretamente; todos os cabeçalhos são construídos e interpretados byte a byte com o módulo `struct`.

O cerne do trabalho é que nem toda a informação tem o mesmo valor. Uma leitura de temperatura registada duas vezes é o mesmo valor repetido; um alerta de ignição entregue em duplicado pode desencadear dois despachos de meios para o mesmo local. O sistema oferece por isso duas garantias, _at-least-once_ (G1) e _exactly-once_ no registo do recetor (G2), sobre a mesma infraestrutura de retransmissão (@sec-garantias).

*Estado do trabalho.* O trabalho está organizado em quatro fases. A @tab-estado resume o que está implementado e testado e o que está apenas especificado; ao longo do documento, cada mecanismo indica em que estado se encontra.

#figure(
  tabela((auto, 1fr, 1fr),
    [*Fase*], [*Objetivo*], [*Estado*],
    [1. Contrato e primeira publicação], [Arranque pelo `run.sh`, SubControl, entrega ponta a ponta, registos], [Concluída e testada (@sec-testes)],
    [2. Protocolos e fiabilidade sob perda], [`ACK`, retransmissão, temporizadores, expulsão], [Implementada e testada em _loopback_ com perdas simuladas (@sec-testes); faltam o CORE com `tc netem` e as capturas],
    [3. Vários subscritores e G2], [Fan-out, filtros, cópia única, eliminação de duplicados], [Parcial: fan-out, seletividade e cópia única implementados; G2 por implementar],
    [4. Vários brokers], [Subscrições temporizadas, entrega a dois saltos], [Especificada como proposta (@sec-brokers)],
  ),
  caption: [Estado de cada fase no momento deste relatório.],
) <tab-estado>

O restante documento organiza-se assim: a @sec-arq descreve a arquitetura; a @sec-desenho justifica as decisões de desenho; a @sec-prot especifica os dois protocolos; a @sec-sim apresenta execuções simuladas; a @sec-testes descreve os testes; a @sec-conc conclui e indica o trabalho em falta.


// ===== arquitetura =====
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


// ===== desenho =====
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


// ===== protocolos =====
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


// ===== simulacao =====
= Execuções simuladas (_dry run_) <sec-sim>

== Sessão e primeira entrega (implementado)

A @fig-seq1 mostra, com o valor dos campos, o que acontece desde o arranque até à primeira entrega, com um subscritor, um _broker_ e um publicador. O subscritor e o publicador estabelecem sessão em paralelo; cada um recebe o seu `session_id` e a mesma `data_port` do _broker_. Só depois de o publicador registar o fluxo segue o primeiro datagrama `DATA`. O _broker_ entrega ao subscritor um datagrama com o `session_id` do subscritor e um `seq` novo, mas com o mesmo `message_id` (`mid`): é a diferença entre os dois identificadores.

#figure(
  seqdiag(
    ([Subscritor sub1], [Broker], [Publicador pub1]),
    (
      (a: 0, b: 1, label: [`HELLO` role=2 udp=9001 \ id=sub1]),
      (a: 1, b: 0, label: [`HELLO_ACK` status=0 \ sid=0000BEEF dport=7311]),
      (a: 0, b: 1, label: [`SUBSCRIBE` req=1 qos=2 \ north/station7/humidity]),
      (a: 1, b: 0, label: [`REQ_ACK` req=1 \ status=0]),
      (a: 2, b: 1, label: [`HELLO` role=1 udp=9002 \ id=pub1]),
      (a: 1, b: 2, label: [`HELLO_ACK` status=0 \ sid=A1B2C3D4 dport=7311]),
      (a: 2, b: 1, label: [`REGISTER` req=1 qos=2 \ north/station7/humidity]),
      (a: 1, b: 2, label: [`REQ_ACK` req=1 \ status=0]),
      (a: 2, b: 1, udp: true, label: [`DATA` sid=A1B2C3D4 \ seq=1 mid=1 qos=2]),
      (a: 1, b: 0, udp: true, label: [`DATA` sid=0000BEEF \ seq=1 mid=1 qos=2]),
    ),
  ),
  kind: image, supplement: [Figura],
  caption: [Sessão SubControl (linha contínua, TCP) e primeira entrega EventCast (tracejada, UDP).],
) <fig-seq1>

== Perda de um datagrama (simulado, fase 2)

A @fig-seq2 mostra o comportamento especificado para um fluxo com `qos = 2` e uma perda: o segundo datagrama do publicador perde-se (×). O _broker_ continua a receber os seguintes e o seu `ACK` passa a trazer o bitmap `sack`, a indicar que o `seq` 3 já chegou apesar de faltar o 2. Quando o RTO expira, o publicador retransmite *só* o `seq` 2, marcado com o bit de retransmissão; o `ACK` seguinte, cumulativo, cobre já o 3. Esta é a execução simulada que os testes sob perda da fase 2 devem reproduzir e confirmar em captura.

#figure(
  seqdiag(
    ([Publicador], [Broker], [Subscritor]),
    (
      (a: 0, b: 1, udp: true, label: [`DATA` sid=A1B2C3D4 \ seq=1 mid=1 qos=2]),
      (a: 1, b: 0, udp: true, label: [`ACK` ack=2 \ sack=0b0]),
      (a: 1, b: 2, udp: true, label: [`DATA` sid=0000BEEF \ seq=1 mid=1 qos=2]),
      (a: 0, b: 1, udp: true, lost: true, label: [`DATA` seq=2 mid=2 \ (perdido)]),
      (a: 0, b: 1, udp: true, label: [`DATA` seq=3 mid=3]),
      (a: 1, b: 0, udp: true, label: [`ACK` ack=2 \ sack=0b1 (recebeu o 3)]),
      (a: 1, b: 2, udp: true, label: [`DATA` seq=2 mid=3]),
      (a: 2, b: 1, udp: true, label: [`ACK` ack=3 \ sack=0b0]),
      (a: 0, b: 1, udp: true, label: [`DATA` seq=2 mid=2 \ RETX (RTO expirou)]),
      (a: 1, b: 0, udp: true, label: [`ACK` ack=4 \ sack=0b0]),
      (a: 1, b: 2, udp: true, label: [`DATA` seq=3 mid=2]),
      (a: 2, b: 1, udp: true, label: [`ACK` ack=4 \ sack=0b0]),
    ),
  ),
  kind: image, supplement: [Figura],
  caption: [Execução simulada com perda do segundo datagrama (× = perdido; _fan-out_ para um subscritor).],
) <fig-seq2>

Repare-se em como o `seq` é numerado por salto: a publicação com `mid` 3 chega ao subscritor com `seq` 2 e a de `mid` 2, que se atrasou, com `seq` 3. A ordem de chegada não é a da publicação, e não tentamos preservá-la: nem G1 nem G2 dizem nada sobre ordem.


// ===== testes =====
= Testes e resultados <sec-testes>

== Testes automáticos implementados

Todos os testes correm a partir de qualquer diretoria e não dependem do CORE. Os que envolvem processos lançam o _broker_ e os clientes pelo mesmo ponto de entrada do `run.sh`, com configurações geradas em diretorias temporárias e portas livres, e conferem os registos como o faria o banco de testes (@tab-testes). A rede é a interface de _loopback_; nos testes da fase 2 as perdas são simuladas por um gancho (`EVENTCAST_LOSS`) que faz cada processo descartar uma fração dos datagramas que envia, `DATA` e `ACK`, e que fica desligado por omissão. O subscritor que deixa de responder é simulado com `SIGSTOP` e `SIGCONT`.

#figure(
  tabela((auto, 1fr, auto, auto),
    [*Ficheiro*], [*O que verifica*], [*Casos*], [*Resultado*],
    [`test_subcontrol`], [Cabeçalho e corpos (ida e volta, bytes exatos, corpo truncado, tipo desconhecido, `length` excessivo); delimitação com uma mensagem entregue byte a byte, duas mensagens num só envio e fim da ligação a meio de uma mensagem], [14], [OK],
    [`test_eventcast`], [`DATA` e `ACK` (ida e volta, bytes exatos); truncagem em vários pontos, tamanho incoerente, qos inválido, tipo desconhecido; comparação de `seq` com volta], [12], [OK],
    [`test_filtros`], [Validação de tópicos e filtros; as 3 chaves possíveis; seletividade; cópia única com filtros sobrepostos; qos mais forte; remoção], [7], [OK],
    [`test_sessao`], [_Broker_ real: `HELLO` devolve a `data_port`; sessões distintas; `REGISTER`, `SUBSCRIBE`, `UNSUBSCRIBE`; qos inválido recusado; papel errado e primeira mensagem que não é `HELLO` fecham a ligação; `BYE` ordenado; publicador e subscritor pelo ponto de entrada], [9], [OK],
    [`test_entrega`], [Entrega ponta a ponta com vários subscritores (@tab-entrega)], [1], [OK],
    [`test_fiabilidade`], [Com relógio simulado: _stop-and-wait_ e janela; retransmissão só do que se perdeu, marcada como tal; _backoff_ até ao teto; RTO adaptativo e regra de Karn; critério de expulsão; recetor com `sack`, duplicados, fora da janela e volta do `seq`; emissor e recetor sobre um canal com 30 e 50 % de perda], [23], [OK],
    [`test_perdas`], [Processos reais com perdas simuladas, em janela 16 e em _stop-and-wait_; subscritor parado menos e mais do que `evict_after`; independência entre subscritores], [4], [OK],
  ),
  caption: [Testes automáticos (70 casos no total) e resultados.],
) <tab-testes>

== Entrega ponta a ponta

O teste de entrega lança um _broker_, três subscritores e um publicador, com um fluxo de temperatura (`qos = 1`, 20 publicações a 20 por segundo) e um de humidade (`qos = 2`, 10 publicações a 10 por segundo), e confere os registos (@tab-entrega). Verifica também o formato das linhas (`<timestamp_ms> <id> <tópico> <message_id>`) e que o relógio é o Unix em milissegundos.

#figure(
  tabela((auto, 1fr, auto, auto),
    [*Processo*], [*Filtros*], [*Esperado*], [*Obtido*],
    [pub1], [(publica os dois fluxos)], [30 linhas], [30],
    [sub1], [`north/station7/*` e `north/station7/temperature` (sobrepostos)], [30, cada uma uma só vez], [30, sem repetições],
    [sub2], [`north/station7/humidity`], [10, só humidade], [10],
    [sub3], [`south/*`], [0], [0],
  ),
  caption: [Entrega com _fan-out_: seletividade e cópia única. Os pares (tópico, `message_id`) de sub1 coincidem com os do publicador.],
) <tab-entrega>

Numa rede sem perdas este teste mostra que o caminho existe e que os filtros se comportam; não põe à prova nenhum mecanismo de fiabilidade, por isso não é evidência de G1 nem de G2.

== Fiabilidade sob perda (_loopback_ com perdas simuladas) <sec-perdas>

Com um publicador (100 publicações a 50 por segundo, `qos = 1`), um _broker_ e um subscritor, medimos o tempo até todas as publicações distintas estarem no registo do subscritor, com e sem perda e com janela 1 (_stop-and-wait_) e 16 (@tab-medicao). Sem perdas os dois modos demoram o mesmo, porque o que limita é o ritmo de publicação. Com 15 % de perda em cada sentido, o _stop-and-wait_ demora cerca de oito vezes mais: cada perda custa pelo menos um RTO, com um só datagrama em trânsito, e isto acontece nos dois saltos. A janela de 16 com `ACK` cumulativo e `sack` quase não é afetada, e regista bastantes menos repetições, porque um `ACK` perdido é coberto pelo seguinte.

#figure(
  tabela((auto, auto, auto, auto, auto, auto, auto, auto),
    [*Janela*], [*Perda*], [*Distintas*], [*Registos*], [*Repetidas*], [*Tempo (s)*], [*Retx pub.*], [*Retx _broker_*],
    [1], [0 %], [100], [100], [0], [1,98], [0], [0],
    [16], [0 %], [100], [100], [0], [1,98], [0], [0],
    [1], [15 %], [100], [148], [48], [16,55], [41], [48],
    [16], [15 %], [100], [102], [2], [2,11], [18], [12],
  ),
  caption: [Entrega de 100 publicações com `qos = 1`: _stop-and-wait_ contra janela 16. Uma execução por linha, com semente fixa; os valores são indicativos e devem ser repetidos no CORE com `tc netem`.],
) <tab-medicao>

Em todas as execuções com perda os subscritores G1 registaram repetições, como se espera: uma publicação retransmitida fica registada tantas vezes quantas chegar. Parte das repetições vem do _broker_, que nesta fase reencaminha também as retransmissões do publicador (@sec-garantias).

*Subscritor que deixa de responder.* Com `SIGSTOP` durante 2 s e `evict_after = 5`, o subscritor mantém a sessão e acaba por receber todas as publicações. Com `SIGSTOP` durante 7 s e `evict_after = 2`, o _broker_ expulsa-o ao fim de 2,0 a 2,5 s sem confirmações, e nenhuma publicação posterior lhe é entregue; um segundo subscritor, em paralelo, recebe as 150 publicações com atraso inferior a 1 s, o que mostra a independência das entregas.

== Testes no CORE: procedimento <sec-core>

Os testes seguintes correm na topologia da @fig-topo, construída no CORE, com o encaminhamento OSPF dos _routers_. Cada processo é lançado num terminal do nó respetivo, com as configurações de `core/configs/` (@tab-core-nos) e o registo em `/tmp/tp2/`. As perdas aplicam-se na ligação L1, por onde passam todas as publicações nas três primeiras fases, com a opção _Loss_ da ligação no CORE ou com `tc netem` nas duas extremidades; as capturas fazem-se com `tcpdump` na interface de L1 do _router_ r2. Os passos detalhados estão em `core/LEIAME.md`.

#figure(
  tabela((auto, auto, auto, 1fr),
    [*Nó*], [*Endereço*], [*Papel*], [*Configuração*],
    [broker1], [10.0.3.20], [_broker_], [`bind = 10.0.3.20`, portas 7310 e 7311, `evict_after = 5`],
    [pub1], [10.0.1.10], [publicador], [400 publicações de temperatura a 20 por segundo e 100 de humidade a 10 por segundo, `qos = 1`; `start_after = 3`, `drain = 20`],
    [sub1], [10.0.2.31], [subscritor], [`north/station7/*`],
    [sub2], [10.0.2.32], [subscritor], [`north/station7/*` e `north/station7/temperature` (filtros sobrepostos)],
    [sub3], [10.0.2.33], [subscritor], [`south/*` (nada é publicado neste prefixo)],
  ),
  caption: [Nós e configurações usados nos testes no CORE.],
) <tab-core-nos>

*O que se mede.* Para cada subscritor, a ferramenta `core/analisar_logs.py` compara o seu registo com o do publicador, dentro dos filtros pedidos, e devolve as publicações _publicadas_, as _entregues_ (distintas), as _em falta_, as _repetidas_ (registos a mais), a latência até à primeira entrega e o tempo até à entrega completa. Na captura contam-se os datagramas com filtros de `tcpdump` sobre o cabeçalho: `udp[8] == 1` seleciona os `DATA`, `udp[9] & 4 != 0` os que têm o bit de retransmissão, e `src port 7311 and dst host <subscritor>` os que o _broker_ envia a cada subscritor.

#figure(
  tabela((1.8cm, 3.6cm, 3.2cm, 1fr),
    [*Teste*], [*Condições e carga*], [*Como se mede*], [*Observação esperada*],
    [T1. Sem perdas], [Carga da @tab-core-nos, sem `netem`], [`analisar_logs.py` por subscritor; captura em L1], [Entrega completa e sem repetidas; o _handshake_ TCP e o `HELLO_ACK` precedem o 1.º datagrama UDP; mesmo número de `DATA` para sub1 e sub2 (cópia única); nenhum para sub3],
    [T2. G1 com 10 % de perda], [Como T1, com 10 % de perda em L1], [`analisar_logs.py`; `DATA` com o bit de retransmissão na captura], [Entrega completa, com repetidas; só se retransmitem os `seq` perdidos],
    [T3. G1 com 20 % de perda], [Como T2, com 20 %], [Idem], [Entrega completa; o tempo até à entrega completa aumenta],
    [T4. _Stop-and-wait_], [T2 com `EVENTCAST_WINDOW=1` nos três tipos de processo], [Tempo até à entrega completa, contra a janela de 16], [Mais lento do que a janela de 16 sob a mesma perda],
    [T5. Parado menos de `evict_after`], [`SIGSTOP` ao grupo de processos de sub1 durante 3 s, depois `SIGCONT`], [`analisar_logs.py` de sub1; saída do _broker_], [sub1 recebe tudo; o _broker_ não expulsa],
    [T6. Parado mais de `evict_after`], [Como T5, durante 12 s], [Linha `expulsa` do _broker_; `analisar_logs.py` de sub1 e sub2], [Expulsão entre 5,0 e 5,5 s sem confirmar; sub2 completo e sem atraso; sub1 sem o que foi publicado depois],
    [T7. Seletividade], [T1], [`tcpdump` com `dst host 10.0.2.33`], [Nenhum datagrama para sub3],
    [T8. Rajada], [1000 publicações a 500 por segundo, com 10 % de perda], [`analisar_logs.py`], [Chegam todas],
  ),
  caption: [Procedimento dos testes no CORE: condições, medição e observação esperada.],
) <tab-plano>

#todo[Executar T1 a T8 no CORE e preencher a @tab-resultados com os valores medidos, acrescentando por teste a captura relevante (por exemplo, a sessão TCP antes dos dados em T1 e a retransmissão seletiva em T2) e a análise do que se observou. Os resultados que já temos, em _loopback_ com perdas simuladas, estão na @sec-perdas.]

#figure(
  tabela((auto, auto, auto, auto, auto, auto),
    [*Teste*], [*Publicadas*], [*Entregues*], [*Repetidas*], [*Tempo (s)*], [*Retransmissões (captura)*],
    [T1], [por medir], [], [], [], [],
    [T2], [por medir], [], [], [], [],
    [T3], [por medir], [], [], [], [],
    [T4], [por medir], [], [], [], [],
    [T5], [por medir], [], [], [], [],
    [T6], [por medir], [], [], [], [],
    [T8], [por medir], [], [], [], [],
  ),
  caption: [Resultados dos testes no CORE, por preencher.],
) <tab-resultados>


// ===== conclusao =====
= Conclusões e trabalho futuro <sec-conc>

Fechámos as duas primeiras fases em _loopback_: o sistema arranca pelo `run.sh` a partir de qualquer diretoria, estabelece a sessão SubControl antes de usar o EventCast, entrega publicações a vários subscritores com seletividade e cópia única, e escreve registos no formato e no relógio pedidos. A fiabilidade sobre UDP está implementada (`ACK` cumulativo com `sack`, retransmissão seletiva, RTO adaptativo, `drain` e expulsão), e os testes com perdas simuladas mostram a diferença entre _stop-and-wait_ e janela deslizante. Os 70 testes automáticos passam. Os cabeçalhos já reservam o que as fases seguintes pedem (dois identificadores, qos e bits de retransmissão e de encaminhamento nos `flags`).

O que falta, por ordem:

+ *Fase 2, no CORE:* repetir os testes com `tc netem` nas ligações do anel, seguir o procedimento da @sec-core e fazer as capturas pedidas e confirmar os valores dos temporizadores.
+ *Fase 3:* tabela de duplicados no subscritor e no _broker_, que é a diferença entre G1 e G2, com os testes que a mostram.
+ *Fase 4:* ações `at` no subscritor, sessão entre _brokers_ vizinhos e a escolha entre _flooding_ e propagação de subscrições, com a medição por ligação.
+ Relatório: substituir as marcas "a completar" pelos resultados e rever os autores e o formato LNCS.

#heading(numbering: none)[Referências]
#set text(size: 9pt)
#set par(hanging-indent: 1.4em)

[1] OASIS: _MQTT Version 5.0_. OASIS Standard, 2019.

[2] Paxson, V., Allman, M., Chu, J., Sargent, M.: _Computing TCP's Retransmission Timer_. RFC 6298, IETF, 2011.

[3] Mathis, M., Mahdavi, J., Floyd, S., Romanow, A.: _TCP Selective Acknowledgment Options_. RFC 2018, IETF, 1996.

[4] Postel, J.: _User Datagram Protocol_. RFC 768, IETF, 1980.

[5] Eddy, W.: _Transmission Control Protocol (TCP)_. RFC 9293, IETF, 2022.
