// 公用的数据、字体和小工具。全文的实验数字都从 experiments/results.json 里直接读，不手抄。
#let R = json("../../experiments/results.json")
#let E1 = R.e1
#let EX = R.example
#let nm = R.names

#let song = ("Times New Roman", "Noto Serif SC")
#let hei = ("Times New Roman", "SimHei")
#let kai = ("Times New Roman", "KaiTi")
#let mono = ("Consolas", "SimHei")

#let blue = rgb("#4e79a7")
#let red = rgb("#c0392b")

// 固定小数位：f(0.5, d: 3) = "0.500"
#let f(x, d: 3) = {
  let s = str(calc.round(x, digits: d))
  if d > 0 {
    if not s.contains(".") { s += "." }
    let k = d - (s.len() - s.position(".") - 1)
    if k > 0 { s += "0" * k }
  }
  s
}
#let pc(x, d: 1) = f(x * 100, d: d) + "%"
#let pn(x, d: 1) = f(x * 100, d: d)
// 去掉多余的零：g(12.0) = "12"，g(1.286) = "1.29"
#let g(x) = {
  if x == none { return "—" }
  let r = calc.round(x, digits: 2)
  if r == calc.round(r) { str(int(r)) } else { str(r) }
}

// 三线表
#let hd(h) = if type(h) == content and h.func() == table.cell { h } else { strong(h) }
#let T(cols, head, ..rows, align: center, size: 9pt, inset: (x: 4pt, y: 4pt)) = {
  set text(size: size)
  set par(first-line-indent: 0em, leading: 0.5em, justify: false)
  table(
    columns: cols,
    align: align,
    stroke: none,
    inset: inset,
    table.hline(stroke: 0.9pt),
    table.header(..head.map(hd)),
    table.hline(stroke: 0.45pt),
    ..rows.pos().flatten(),
    table.hline(stroke: 0.9pt),
  )
}

// 带色条的段落框：定义、定理、纸面做法、例子
#let env(title, body, fill: rgb("#f2f5f9"), bar: blue, breakable: true) = block(
  width: 100%,
  fill: fill,
  inset: (x: 10pt, y: 8pt),
  stroke: (left: 2.5pt + bar),
  breakable: breakable,
  above: 1.1em,
  below: 1.1em,
  {
    set par(first-line-indent: 0em)
    strong(title)
    h(0.8em)
    body
  },
)
// 定义和定理都短，不跨页；纸面做法和例子可能很长，默认允许跨页
#let defn(title, body) = env("定义（" + title + "）", body, breakable: false)
#let thm(title, body) = env(title, body, fill: rgb("#fbf3ee"), bar: red, breakable: false)
#let paper(body, breakable: true) = env("纸面做法", body, fill: rgb("#f1f7ef"), bar: rgb("#59a14f"), breakable: breakable)
#let eg(title, body) = env(title, body, fill: rgb("#faf7ec"), bar: rgb("#c8961e"))
#let proof(body) = block(
  width: 100%,
  inset: (x: 10pt),
  above: 0.9em,
  below: 1.1em,
  {
    set par(first-line-indent: 0em)
    set text(size: 0.96em)
    emph[证　]
    body
    h(1fr)
    [∎]
  },
)

// 让里面的图表整块不跨页（短表被页尾切成一两行时用）
#let whole(body) = {
  show figure: set block(breakable: false)
  body
}

// 流程图里的一个方框
#let node(title, sub, fill: rgb("#eef3f8"), edge: blue) = box(
  width: 100%,
  fill: fill,
  stroke: 0.6pt + edge,
  radius: 3pt,
  inset: (x: 4pt, y: 6pt),
  align(center, {
    set par(first-line-indent: 0em, leading: 0.5em, justify: false)
    text(font: hei, size: 9.5pt, title)
    linebreak()
    text(size: 8pt, sub)
  }),
)

// 小林一周里各件事的短名、所属目标和目标颜色
#let short = (a1: "查文献", a2: "写初稿", a3: "修改提交", b: "六级真题", c: "竞赛调研", d: "跑步", e: "实验报告", f: "高数作业", g: "社团海报", h: "报销单", i: "打电话", j: "整理宿舍", k: "小组讨论")
#let goal-of = (a1: "学业", a2: "学业", a3: "学业", b: "成长", c: "成长", d: "健康", e: "学业", f: "学业", g: "杂务", h: "杂务", i: "关系", j: "杂务", k: "学业")
#let goal-color = ("学业": rgb("#d6e3f1"), "成长": rgb("#fbe0c3"), "健康": rgb("#d5ead0"), "关系": rgb("#f6cfcf"), "杂务": rgb("#e6d7e6"))
