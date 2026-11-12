#import "../lib.typ": *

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
