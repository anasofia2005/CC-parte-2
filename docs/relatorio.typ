// Relatório TP2 — CC 2026/2027. Compilar com:  typst compile docs/relatorio.typ
// Layout aproximado do LNCS (bloco de texto 12,2 x 19,3 cm). Para a entrega
// final, confirmar contra as instruções para autores da Springer.
#import "lib.typ": *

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

#include "secoes/introducao.typ"
#include "secoes/arquitetura.typ"
#include "secoes/desenho.typ"
#include "secoes/protocolos.typ"
#include "secoes/simulacao.typ"
#include "secoes/testes.typ"
#include "secoes/conclusao.typ"
