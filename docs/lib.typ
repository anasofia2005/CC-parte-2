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
