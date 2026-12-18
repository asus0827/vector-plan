// 理论 PDF 的入口。在项目根目录下编译：
//   typst compile --root . docs/paper/main.typ 五问一线_计划管理理论.pdf
#import "lib.typ": *

#set document(title: "五问一线：计划管理的升维—投影理论与实验")
#set page(
  paper: "a4",
  margin: (top: 2.5cm, bottom: 2.3cm, left: 2.4cm, right: 2.4cm),
  header: context {
    if counter(page).get().first() > 1 {
      set text(size: 8.5pt, fill: luma(100), font: kai)
      [五问一线：计划管理的升维—投影理论与实验]
      v(-0.75em)
      line(length: 100%, stroke: 0.4pt + luma(160))
    }
  },
  footer: context if counter(page).get().first() > 1 { align(center, text(size: 9pt, fill: luma(80))[— #counter(page).display() —]) },
)
#set text(font: song, size: 10.5pt, lang: "zh", region: "cn")
#set par(justify: true, leading: 0.82em, spacing: 0.95em, first-line-indent: (amount: 2em, all: true))
#show strong: set text(font: hei)
#show emph: set text(font: kai)

#set heading(numbering: "1.1")
#show heading: set text(font: hei, weight: "regular")
#show heading.where(level: 1): set text(size: 15pt)
#show heading.where(level: 1): set block(above: 1.9em, below: 1.1em)
#show heading.where(level: 2): set text(size: 12pt)
#show heading.where(level: 2): set block(above: 1.5em, below: 0.9em)
#show heading.where(level: 3): set text(size: 10.5pt)
#show heading.where(level: 3): set block(above: 1.2em, below: 0.8em)

#set math.equation(numbering: "(1)", supplement: [式])
#show math.equation: set text(font: ("New Computer Modern Math", "Noto Serif SC"))
#set figure.caption(separator: [　])
#show figure.caption: set text(size: 9pt)
#show figure.caption: set par(first-line-indent: 0em, justify: false)
#show figure.where(kind: table): set figure.caption(position: top)
#show figure: set block(breakable: true)
#show figure.where(kind: image): set block(breakable: false)
#show figure.where(kind: table): it => {
  show figure.caption: set block(sticky: true) // 表题跟着表走，不单独留在页底
  it
}
#show raw: set text(font: mono, size: 8.8pt)
#show raw.where(block: true): it => block(width: 100%, fill: luma(246), inset: 8pt, radius: 2pt, breakable: it.lines.len() > 30, it) // 短代码不跨页
#set list(indent: 1em, marker: ([•], [–]))
#set enum(indent: 1em)

// ---------- 标题、摘要、目录 ----------
#{
  set par(first-line-indent: 0em)
  align(center)[
    #v(2.4cm)
    #text(font: hei, size: 30pt)[五问一线]
    #v(0.2em)
    #text(font: hei, size: 17pt)[计划管理的升维—投影理论与实验]
    #v(0.2em)
    #text(font: kai, size: 12pt)[从“清单上的一行字”到“今天每一格做什么”：一套纸笔可用的数学工具]
    #v(1.3cm)
  ]
}

#block(inset: (x: 1.4em))[
  #set text(size: 10pt)
  #set par(leading: 0.88em)
  *摘要*　人人都在做计划，却很少有人能说清一份计划到底在“算”什么。本文从七个生活现象出发，归纳出描述计划管理的四个向量——事务向量（五问：为了啥、何时止、要多久、费多大劲、靠啥）、主体向量（我在乎什么、我有什么、我是怎样的）、方法向量和结果向量，并把各种管理方法统一成“升维—运算—投影”三步：把清单上的一行字问成向量，在高维里筛、排、放，再投影回一条时间线，得到今天每一格做什么。在这个框架里，我们给出七件只用加减乘除（外加一张开方速查表）就能在纸上使用的数学工具：五问、密度、余量账、倒排、注意力、精力配位、校准与对齐，并证明六条定理。其中“余量守恒律”回答了最要紧的问题——核心任务怎样保证按时完成：硬期限守得住，当且仅当余量账上没有负数；余量不会自己变多，做没有期限的事，花的就是它。由这些工具演绎出一种新方法“五问一线法”（先保底、再择优、后省心），并证明它在估计准确时守住全部硬期限。配套的 Python 程序采用“内核 + 扩展”结构（像浏览器那样）：内核只有七个扩展点，四象限、GTD、关键路径、看板等 #R.names.len() 种方法、四种认知机制（注意力、切换损耗、精力效率、计划谬误）和 11 个视图全部是扩展。在四类共 1200 个随机场景上，五问一线法的保底率与截止优先持平（学生周、项目型 #pc(E1.student.wuwen.hard, d: 0)，职场周 #pc(E1.office.wuwen.hard)），价值提前度则高出 #f((E1.office.wuwen.early / E1.office.edf.early - 1) * 100, d: 0)%～#f((E1.project.wuwen.early / E1.project.edf.early - 1) * 100, d: 0)%；在本来就做不完的超载周，它靠止损保住按重要度加权 #pc(E1.overload.wuwen.hard) 的硬期限，其余方法最高 #pc(E1.overload.edf.hard)。我们也如实报告它的代价和局限：有噪声时保底不是百分之百；单看某一周，它未必是让值钱的事最早完成的排法；几个人协作而期限很紧时，缓冲的成本买不回多少。全文的每一步都可以只用纸笔完成，附录给出全部纸面模板。

  *关键词*　计划管理；事务向量；余量守恒律；倒排；汇集缓冲；注意力机制；内核与扩展
]

#v(1fr)
#block(width: 100%, stroke: (top: 0.5pt + luma(150)), inset: (top: 9pt, x: 1.4em))[
  #set text(size: 9pt, fill: luma(70))
  #set par(first-line-indent: 0em, leading: 0.75em, justify: false)
  *配套材料*（和本文在同一个文件夹里）\
  程序：双击 `启动.bat`（或运行 `python -m wuwen`）。只需要 Python 3；内核在 `wuwen/`，扩展在 `extensions/`。\
  实验：`python experiments/run_all.py`。全文图表里的数都来自它算出的 `experiments/results.json`。\
  检验：`python -m pytest tests`。定理、手算的例子和界面各有对应的自动检验。
]
#pagebreak()

#align(center, text(font: hei, size: 14pt)[目　录])
#v(0.5em)
#{
  show outline.entry.where(level: 1): set text(font: hei)
  set text(size: 9.3pt)
  set par(leading: 0.62em, first-line-indent: 0em)
  block(height: 18.2cm, columns(2, gutter: 1.6em, outline(title: none, depth: 2, indent: 1.2em))) // 定高是为了让两栏一样长
}

#include "c0.typ"
#include "c1.typ"
#include "c2.typ"
#include "c3.typ"
#include "c4.typ"
#include "c5.typ"
#include "c6.typ"
#include "c7.typ"
#include "c8.typ"
#include "c9.typ"
#include "c10.typ"
#include "c11.typ"
#include "refs.typ"
#include "app.typ"
