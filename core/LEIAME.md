# Testes no CORE: guia passo a passo

Objetivo: repetir no CORE os testes da fase 2 (perdas reais, subscritor parado,
capturas) e recolher o que o relatório pede. Tudo o que está em `core/configs/` já
tem os endereços da topologia do enunciado.

## 1. Montar a topologia (uma vez)

No CORE (modo Edit), cria 4 nós `router` (r1 a r4), 5 `switch` (sw1 a sw5) e 11 nós `PC`
(pub1 a pub3, sub1 a sub6 e broker1 a broker3). Liga-os como na Figura 3 do enunciado e
define os endereços (duplo clique na ligação, separador de interface, ou no nó):

| Ligação | Extremidade a | Extremidade b | Rede |
|---|---|---|---|
| L1 | r1 `10.0.11.1` | r2 `10.0.11.2` | 10.0.11.0/24 |
| L2 | r2 `10.0.12.1` | r3 `10.0.12.2` | 10.0.12.0/24 |
| L3 | r3 `10.0.13.1` | r4 `10.0.13.2` | 10.0.13.0/24 |
| L4 | r4 `10.0.14.1` | r1 `10.0.14.2` | 10.0.14.0/24 |

LAN (máscara /24; o router fica sempre em `.1`): sw1 = 10.0.1.0 (r1 `.1`, pub1 a pub3 em
`.10` a `.12`); sw2 = 10.0.2.0 (r1 `.1`, sub1 a sub6 em `.31` a `.36`); sw3 = 10.0.3.0
(r2 `.1`, broker1 `.20`); sw4 = 10.0.4.0 (r3 `.1`, broker2 `.20`); sw5 = 10.0.5.0
(r4 `.1`, broker3 `.20`). Guarda em `core/topologia.imn`.

Não escrevas rotas: o OSPF dos routers trata disso. Arranca a sessão (Start) e **espera
10 a 20 s** pela convergência.

## 2. Verificar a rede

Num terminal do nó pub1 (duplo clique no nó, em modo Execute):

```
ping -c 2 10.0.3.20          # broker1
ping -c 2 10.0.2.31          # sub1
traceroute 10.0.3.20         # deve passar por r1 e r2
```

## 3. Preparar cada terminal

Abre um terminal em cada nó: **broker1, sub1, sub2, sub3, pub1**, e mais um em **r2**
(para a captura) e outro em **r1**. Em todos:

```
export P="/home/ana-sofia/Desktop/CC parte 2"   # a pasta do projeto (ajusta)
mkdir -p /tmp/tp2
ls /tmp/tp2          # confirma, num nó, que vês os ficheiros dos outros (diretoria partilhada)
```

**Antes de cada execução apaga os registos antigos** (o registo acrescenta no fim):
`rm -f /tmp/tp2/*.log`

## 4. Teste 1: sem perdas (com captura)

No terminal de r2, descobre a interface de L1 e começa a capturar:

```
IF=$(ip -o -4 addr show | awk '/10\.0\.11\./ {print $2}'); echo $IF
tcpdump -n -i $IF -w /tmp/tp2/T1-L1.pcap
```

Nos outros terminais, **por esta ordem e em poucos segundos** (o `start_after` do publicador
deixa tempo para as sessões):

```
# broker1
"$P/run.sh" broker --id broker1 --config "$P/core/configs/broker1.conf"
# sub1, sub2 e sub3 (um em cada terminal, com o ficheiro do mesmo nome)
"$P/run.sh" subscriber --id sub1 --config "$P/core/configs/sub1.conf"
# pub1
"$P/run.sh" publisher --id pub1 --config "$P/core/configs/pub1.conf"
```

Quando o publicador terminar (cerca de 25 s) espera que os subscritores acabem (50 s) e
pára a captura com Ctrl+C. Analisa os registos:

```
python3 "$P/core/analisar_logs.py" /tmp/tp2/pub1.log /tmp/tp2/sub1.log --filtro 'north/station7/*'
python3 "$P/core/analisar_logs.py" /tmp/tp2/pub1.log /tmp/tp2/sub2.log --filtro 'north/station7/*'
python3 "$P/core/analisar_logs.py" /tmp/tp2/pub1.log /tmp/tp2/sub3.log --filtro 'south/*'
```

Esperado: `RESULTADO: OK`, 500 publicadas e 500 entregues em sub1 e sub2, sem repetidas, e 0 em
sub3. No `broker1`, a última linha traz as contagens de datagramas.

### O que ver na captura (`tcpdump` ou Wireshark)

```
# a sessão TCP vem antes do primeiro datagrama UDP
tcpdump -nr /tmp/tp2/T1-L1.pcap -tt 'tcp port 7310 or udp port 7311' | head -40

# DATA enviados pelo broker a cada subscritor (type = 1): sub1 e sub2 devem ter o MESMO
# número (cópia única com filtros sobrepostos) e sub3 deve ter 0
for h in 10.0.2.31 10.0.2.32 10.0.2.33; do
  echo -n "$h: "; tcpdump -nr /tmp/tp2/T1-L1.pcap "udp and src port 7311 and dst host $h and udp[8] == 1" 2>/dev/null | wc -l
done

# retransmissões (bit 2 dos flags); sem perdas deve ser 0
tcpdump -nr /tmp/tp2/T1-L1.pcap 'udp and udp[8] == 1 and udp[9] & 4 != 0' 2>/dev/null | wc -l
```

No Wireshark: filtro `tcp.port == 7310 || udp.port == 7311`, e abre os bytes do payload
UDP ao lado da tabela do cabeçalho do relatório (type, flags, session_id, seq, message_id).

## 5. Teste 2 e 3: perdas de 10 % e 20 % em L1

Pelo CORE: botão direito na ligação L1, *Configure*, campo **Loss (%)**, ou, em alternativa,
em **r1 e r2** (para as duas direções), com a interface de L1 de cada um (`IF` como acima):

```
tc qdisc add dev $IF root netem loss 10%      # 20% para o teste seguinte (tc qdisc change ...)
tc qdisc del dev $IF root                     # remover no fim
```

Repete o Teste 1 (apaga os registos e muda o nome da captura, por exemplo `T2-L1.pcap`).
Esperado: continua `RESULTADO: OK` (chega tudo), mas agora com **repetidas > 0** em G1, o
tempo até à entrega completa sobe, e na captura aparecem retransmissões (o comando do bit 2
dos flags deixa de dar 0). Confirma que só se retransmite o `seq` perdido.

## 6. Teste 4: stop-and-wait contra janela

Repete o Teste 2 com a janela 1 **nos três tipos de processo** (broker, subscritores e
publicador), acrescentando a variável antes do comando:

```
EVENTCAST_WINDOW=1 "$P/run.sh" broker --id broker1 --config "$P/core/configs/broker1.conf"
```

Compara o `Tempo até à entrega completa` com o da janela 16 (por omissão).

## 7. Testes 5 e 6: subscritor que deixa de responder

Sem perdas. Lança tudo como no Teste 1. Cerca de 8 s depois de lançares o publicador, abre
**outro terminal no nó sub1** e corre:

```
PID=$(pgrep -f 'subscriber --id sub1'); PGID=$(ps -o pgid= -p $PID | tr -d ' ')
kill -STOP -$PGID ; sleep 3 ; kill -CONT -$PGID       # 3 s < evict_after (5 s)
```

Esperado: sub1 recebe tudo (`RESULTADO: OK`) e o broker não imprime `expulsa`. Repete com
`sleep 12` (mais do que `evict_after`): o broker imprime `sessão ... expulsa: 5.0x s sem
confirmar` (entre 5,0 e 5,5 s), **sub2 continua completo e sem atraso**, e sub1 fica
incompleto (não recebe o que foi publicado depois da expulsão).

## 8. Teste 7: seletividade; Teste 8: rajada

Seletividade: é o resultado do `for` acima (0 datagramas para sub3). Rajada: usa
`pub1-rajada.conf` (1000 publicações a 500 por segundo), com 10 % de perda em L1, e confirma
`RESULTADO: OK` em sub1.

## 9. O que guardar para o relatório

- `T1-L1.pcap`, `T2-L1.pcap`, ... e as capturas de ecrã do Wireshark.
- A saída do `analisar_logs.py` de cada teste (copiem para um ficheiro `resultados/Tn.txt`).
- Os números: publicadas, entregues, repetidas, tempo, retransmissões na captura.
- Para cada teste: as condições da rede (perda, janela), a carga e o que se observou.

## Problemas habituais

- **`Connection refused`:** o broker não estava a escutar; lança-o primeiro e verifica o `bind`.
- **Registos com linhas de execuções anteriores:** esqueceste o `rm -f /tmp/tp2/*.log`.
- **Nada chega:** espera mais tempo pelo OSPF e repete o `ping` entre LAN.
- **Não vês os ficheiros dos outros nós em `/tmp/tp2`:** usa uma diretoria do projeto em vez de
  `/tmp` e atualiza a chave `log` nas configurações (caminho absoluto).
