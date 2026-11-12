#import "../lib.typ": *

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
