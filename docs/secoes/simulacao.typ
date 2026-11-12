#import "../lib.typ": *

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
