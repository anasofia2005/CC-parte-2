#import "../lib.typ": *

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
