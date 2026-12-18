#import "lib.typ": *

#let kn = R.kinds
#let E1b = R.e1b
#let E1c = R.e1c
#let E2a = R.e2a
#let E2b = R.e2b
#let E3a = R.e3a
#let E4 = R.e4
#let E5 = R.e5
#let N(c) = str(int(calc.round(c * R.scale)))
#let three = ("student", "office", "project")
#let up(k) = E1.at(k).wuwen.early / E1.at(k).edf.early - 1
// 正文里的几句关键断言，先用数据核对；数据变了而断言不成立时，编译会报错
#assert(not E1.keys().any(k => E1.at(k).keys().any(m => m != "wuwen" and E1.at(k).at(m).hard >= E1.at(k).wuwen.hard and E1.at(k).at(m).early >= E1.at(k).wuwen.early)), message: "E1 里有方法在保底率和提前度上同时不输五问一线")
#assert(three.all(k => up(k) > 0.1), message: "五问一线的提前度不再明显高于截止优先")
#assert(E3a.values().all(x => x.wuwen.values().all(r => r.hard > 0.995)), message: "走神时五问一线的保底率低于 99.5%")
#assert(E1.overload.keys().all(m => m == "wuwen" or E1.overload.at(m).hard <= E1.overload.edf.hard), message: "超载周里，其余方法保底率最高的不再是截止优先")
#let miss = int(calc.round((1 - E1.office.wuwen.kept) * 300 * R.scale))
#let Mix = R.e1d.kinds
#let X1 = R.e1d.xiaolin
#let over(k) = E1.at(k).wuwen.early / Mix.at(k).at("密 + 4 急").early - 1
// 整周全守率：差一点不到 100% 时多留一位小数，免得四舍五入成 100
#let kp(x) = if x < 1 and x >= 0.995 { pn(x, d: 1) } else { pn(x, d: 0) }
#assert(E1.values().all(x => x.juggle.hard < x.wspt.hard and x.juggle.early < x.wspt.early), message: "多线并进不再全面差于密度优先")
#assert(Mix.keys().all(k => Mix.at(k).values().all(r => r.hard < E1.at(k).wuwen.hard or r.early < E1.at(k).wuwen.early)), message: "E1d 里有线性混合在保底率和提前度上同时不输五问一线")
#assert(three.all(k => Mix.at(k).at("密 + 4 急").kept >= E1.at(k).wuwen.kept and Mix.at(k).at("密 + 2 急").kept < E1.at(k).wuwen.kept), message: "线性混合全守住所需的 w 不再是 4")
#assert(Mix.student.at("密 + 1 急").kept < 0.5 and X1.at("密 + 1 急").late == 0 and X1.at("密 + 1 急").early > EX.plans.wuwen.r.early, message: "小林一周上 w = 1 的例外不成立了")
#assert(X1.at("五问一线（z = 0，不配位）").early > X1.at("密 + 1 急").early, message: "关掉配位和缓冲后，五问一线在小林一周上的提前度不再高于 w = 1")

= 实验：这套办法到底管不管用

定理只保证了“估计准确、没有新事、照着做”时的底线。现实里这三条常常都不成立。这一章用程序把各种方法放进同样的场景里去执行，逐个回答@tab-exp 里的问题。所有实验可以用一条命令重跑（附录 D），本文的图和表里的每一个数都由程序直接生成。

#figure(
  T((auto, 1.25fr, 1fr),
    ([实验], [问题], [对应的工具或定理]),
    [E1], [十三种方法放在同样的场景里，谁守得住期限，谁让值钱的事更早完成？], [全部],
    [E1b], [倒排排出的顺序，离真正的最优解有多远？], [工具四、定理 4],
    [E1c], [把五问一线法的零件逐个拆掉，各损失多少？], [止损、倒排、配位、缓冲],
    [E1d], [不记账、不倒排，只把“急”和“密”加权相加，行不行？], [方法向量（第 2 章）],
    [E2], [缓冲该留多少、留在哪儿？多一分保险要付多少代价？], [工具三、定理 2],
    [E3], [人会走神、会同时开几件事的时候，哪些方法还守得住？], [工具五、定理 6],
    [E4], [估计总是偏乐观时，校准能挽回多少？要记多少笔才够？], [工具七],
    [E5], [精力影响效率时，配位能省多少时间？], [工具六],
    align: (center, left, left),
  ),
  caption: [各个实验要回答的问题（E3 里“同时开几件事”的部分见第 7 章，多条时间线的 E6 见第 6 章）],
  kind: table,
) <tab-exp>

== 实验怎么做

*场景。* 随机生成四类场景（@tab-kinds）。除超载周外，只保留“纸面上确实守得住全部硬期限”的场景，这样方法误期就只能怪方法自己。事务的值、量、力按接近日常的分布随机抽取，清单上的先后随机打乱。

#figure(
  T((auto, 1fr, 1.6fr),
    ([场景], [时间线], [事务]),
    [学生周], [7 天，每天上午、下午、晚上各 2 格，精力 3、2、1，共 42 格], [一个三步的项目；三四件带硬期限的事；两件带软期限的事；三四件没有期限的事。负荷 80%～95%],
    [职场周], [5 天，每天上午、下午各 6 格，共 60 格], [两个定时的会；一个三步的项目；三件硬期限、两件软期限、四件没有期限的事；另有三到五件*临时冒出来*的事，一半带着硬期限。负荷 80%～95%],
    [项目型], [10 天，每天 8 格，共 80 格], [两个项目，各是四层的依赖网络；两件带硬期限的散事；五件没有期限的事。负荷 75%～90%],
    [超载周], [同学生周], [带硬期限的事有六到八件，负荷 100%～120%，而且*无论怎么排都做不完*],
    align: (center, left, left),
  ),
  caption: [四类随机场景],
  kind: table,
) <tab-kinds>

*执行。* 程序沿时间线一格一格往前走。每到决定点，问方法“现在做哪件”；其余时候接着做手上的事。“纸面世界”里估计准确、人照着做；打开认知机制之后，实际用时、选中的事、每格的进度都会偏离计划（第 7 章）。

*指标。* 除第 2 章的结果向量外，再加一个更严格的*整周全守率*：一个硬期限都没误的场景所占的比例。

== E1　方法擂台

每类 #N(300) 个场景，十三种方法各排一遍，纸面世界（@tab-e1、@fig-arena）。

#{
  let order = R.names.keys().sorted(key: m => -(three.map(k => E1.at(k).at(m).hard).sum()) * 1000 - E1.student.at(m).early)
  let row(m) = {
    let c = (nm.at(m),)
    for k in three {
      let r = E1.at(k).at(m)
      c += (pn(r.hard), kp(r.kept), f(r.early))
    }
    let r = E1.overload.at(m)
    c += (pn(r.hard), f(r.early))
    if m == "wuwen" { c.map(strong) } else { c }
  }
  [#figure(
    T((1fr,) + (auto,) * 11,
      (
        table.cell(rowspan: 2, align: left + horizon)[*方法*],
        table.cell(colspan: 3)[*学生周*], table.cell(colspan: 3)[*职场周*], table.cell(colspan: 3)[*项目型*], table.cell(colspan: 2)[*超载周*],
        [保底], [全守], [提前], [保底], [全守], [提前], [保底], [全守], [提前], [保底], [提前],
      ),
      ..order.map(row),
      align: (left,) + (center,) * 11,
      size: 8.3pt,
      inset: (x: 3.2pt, y: 3.6pt),
    ),
    caption: [实验 E1：十三种方法在四类场景上的平均结果。保底 = 保底率（%），全守 = 整周全守率（%），提前 = 价值提前度。超载周按定义没有“全守”],
    kind: table,
  ) <tab-e1>]
}

#figure(
  placement: auto,
  image("../fig/arena.svg", width: 100%),
  caption: [实验 E1：每个点是一种方法。越靠上越守得住期限，越靠右值钱的事完成得越早。右上角只有五问一线法],
) <fig-arena>

#let top = R.names.keys().filter(m => three.all(k => E1.at(k).at(m).hard >= 0.995))
#let ms = E1.values().map(x => x.wuwen.ms)

从中读出五件事。

+ *守得住期限的方法不多。* 在不超载的三类场景里，保底率都不低于 99.5% 的只有 #top.len() 种：#top.map(m => nm.at(m)).join("、")。其余方法或多或少都在丢期限，原因就是@tab-all-spec 里“升”那一列：没读“限”，或者读了不算。
+ *同样守得住，五问一线让值钱的事早得多。* 它的价值提前度比截止优先高 #f(up("office") * 100, d: 0)%（职场周）、#f(up("student") * 100, d: 0)%（学生周）、#f(up("project") * 100, d: 0)%（项目型）。项目型高得最多，因为项目的期限远，倒排有更大的腾挪空间。
+ *提前度最高的是密度优先，但它保不住底。* 它的整周全守率只有 #pc(E1.student.wspt.kept, d: 0)（学生周）、#pc(E1.office.wspt.kept, d: 0)（职场周）、#pc(E1.project.wspt.kept, d: 0)（项目型）。按字典序准则，它排在所有守得住的方法后面。
+ *超载时，差别来自止损。* 做不完已成定局，五问一线保住了按重要度加权 #pc(E1.overload.wuwen.hard) 的硬期限，其余方法最高是截止优先的 #pc(E1.overload.edf.hard)。截止优先在超载时会把时间花在最早到期、但未必值得的事上，然后一路误下去；止损先放弃每格价值最低的那件，剩下的全部守住。
+ *五问一线并非滴水不漏。* 职场周 #N(300) 个场景里它有 #miss 周误了期（整周全守率 #pc(E1.office.wuwen.kept)，截止优先是 #pc(E1.office.edf.kept, d: 0)）：临时来了一件带硬期限的急事，而之前的余量已经被花在没有期限的事上，缓冲没能接住。这是“择优”要担的风险，下面的 E1c 和 E2 会量它的大小。

多线并进和密度优先用的是同一个方法向量，只多了“每格轮换”。四类场景里，它的保底率和价值提前度全都更低（学生周的保底率 #pc(E1.student.juggle.hard, d: 0) 对 #pc(E1.student.wspt.hard, d: 0)，价值提前度 #f(E1.student.juggle.early, d: 2) 对 #f(E1.student.wspt.early, d: 2)），印证了定理 6。计算开销可以忽略：排一遍整周的计划，五问一线法平均用 #f(calc.min(..ms), d: 1)～#f(calc.max(..ms), d: 1) 毫秒。

== E1b　倒排离最优有多远

守住期限的前提下让加权等待最小，是 NP 难问题，但事情不多时可以穷举。#N(2000) 个随机小例子（6～10 件事，四成带依赖链，一半带硬期限，都守得住），把倒排、截止优先、密度优先排出的顺序和穷举得到的最优解比较（@tab-e1b）。

#figure(
  T((auto, auto, auto, auto, auto),
    ([排法], [守住全部期限], [恰好就是最优解], [比最优解平均差], [最坏的一例差]),
    ..("倒排", "截止优先", "密度优先").map(k => {
      let r = E1b.at(k)
      let c = (k, pc(r.feasible), pc(r.exact), pc(r.gap, d: 2), pc(r.worst))
      if k == "倒排" { c.map(strong) } else { c }
    }),
    align: (left, center, center, center, center),
  ),
  caption: [实验 E1b：三种排法与穷举最优解的差距（加权等待多出的比例；密度优先的差距只在它守得住期限的例子上统计）],
  kind: table,
) <tab-e1b>

倒排在全部例子上都守住了期限，#pc(E1b.at("倒排").exact) 的例子里恰好就是最优解，平均只差 #pc(E1b.at("倒排").gap, d: 2)。截止优先同样守得住，但加权等待平均多出 #pc(E1b.at("截止优先").gap, d: 0)。密度优先不看期限，只有 #pc(E1b.at("密度优先").feasible, d: 0) 的例子守得住。倒排是“纸上四步就能做完”的算法里，离最优很近的一个。

== E1c　拆掉一个零件，损失多少

把五问一线法的四个零件逐个关掉（@tab-e1c）。

#{
  let arms = E1c.student.keys()
  let row(a) = {
    let s = E1c.student.at(a)
    let o = E1c.office.at(a)
    let v = E1c.overload.at(a)
    let c = (a, pn(s.kept, d: 1), f(s.early), pn(s.fit, d: 0), pn(o.kept, d: 1), f(o.early), pn(o.fit, d: 0), pn(v.hard, d: 1), pn(v.soft, d: 1), f(v.early))
    if a == "完整" { c.map(strong) } else { c }
  }
  [#figure(
    T((1fr,) + (auto,) * 9,
      (
        table.cell(rowspan: 2, align: left + horizon)[*做法*],
        table.cell(colspan: 3)[*学生周*], table.cell(colspan: 3)[*职场周*], table.cell(colspan: 3)[*超载周*],
        [全守], [提前], [匹配], [全守], [提前], [匹配], [保底], [软期限], [提前],
      ),
      ..arms.map(row),
      align: (left,) + (center,) * 9,
    ),
    caption: [实验 E1c：消融。全守 = 整周全守率（%），匹配 = 精力匹配率（%），保底 = 保底率（%），软期限 = 软期限按时率（%）],
    kind: table,
  ) <tab-e1c>]
}

- *倒排是“择优”的来源。* 去掉它（退回“按保守期限从早到晚”），学生周的价值提前度从 #f(E1c.student.at("完整").early) 掉到 #f(E1c.student.at("去掉倒排").early)，职场周从 #f(E1c.office.at("完整").early) 掉到 #f(E1c.office.at("去掉倒排").early)，回到截止优先的水平。
- *止损平时不起作用，超载时最关键。* 去掉它，超载周的保底率从 #pc(E1c.overload.at("完整").hard) 掉到 #pc(E1c.overload.at("去掉止损").hard)，软期限按时率从 #pc(E1c.overload.at("完整").soft) 掉到 #pc(E1c.overload.at("去掉止损").soft)。
- *缓冲在纸面世界里是成本，遇到意外才是保险。* 没有意外的学生周，去掉缓冲反而让提前度略升；有临时来事的职场周，去掉缓冲后整周全守率从 #pc(E1c.office.at("完整").kept) 掉到 #pc(E1c.office.at("去掉缓冲").kept)。
- *配位换来精力匹配，代价是一点提前度。* 去掉配位，学生周的精力匹配率从 #pc(E1c.student.at("完整").fit, d: 0) 掉到 #pc(E1c.student.at("去掉配位").fit, d: 0)，提前度却略高——纸面世界里精力不影响进度，配位只有成本。它的收益要到精力真的影响效率时才显出来（E5）。

== E1d　把“急”和“密”加权相加，行不行

五问一线法要记账、要倒排。有没有更省事的办法：给每件事打一个分，分高的先做？最自然的打分是把“值不值”和“急不急”加起来，方法向量取“密 $+ w dot.c$ 急”。$w$ 是一个旋钮：$w = 0$ 就是密度优先，$w$ 很大就是截止优先。在 E1 的同一批场景上，把 $w$ 从 0 调到 8（@tab-e1d、@fig-mix）。

#{
  let line(label, get, bold: false) = {
    let c = (label,)
    for k in three {
      let r = get(k)
      c += (kp(r.kept), f(r.early))
    }
    let r = get("overload")
    c += (pn(r.hard), f(r.early))
    if bold { c.map(strong) } else { c }
  }
  [#figure(
    T((1fr,) + (auto,) * 8,
      (
        table.cell(rowspan: 2, align: left + horizon)[*方法向量*],
        table.cell(colspan: 2)[*学生周*], table.cell(colspan: 2)[*职场周*], table.cell(colspan: 2)[*项目型*], table.cell(colspan: 2)[*超载周*],
        [全守], [提前], [全守], [提前], [全守], [提前], [保底], [提前],
      ),
      line([密（密度优先，$w = 0$）], k => E1.at(k).wspt),
      ..Mix.student.keys().map(a => line(a, k => Mix.at(k).at(a))),
      line([急（截止优先，$w -> oo$）], k => E1.at(k).edf),
      line([五问一线法], k => E1.at(k).wuwen, bold: true),
      align: (left,) + (center,) * 8,
    ),
    caption: [实验 E1d：线性方法“密 $+ w dot.c$ 急”与五问一线法。全守 = 整周全守率（%），保底 = 保底率（%），提前 = 价值提前度],
    kind: table,
  ) <tab-e1d>]
}

#figure(
  placement: auto,
  image("../fig/mix.svg", width: 100%),
  caption: [实验 E1d：$w$ 从 0 调到无穷大，线性方法画出一条从右下到左上的折中曲线；五问一线法（红点）在曲线的外侧],
) <fig-mix>

+ *$w$ 这个旋钮，拧不出两头都好的点。* $w$ 小，值钱的事做得早，期限却守不住：$w = 1$ 时，学生周只有 #pc(Mix.student.at("密 + 1 急").kept, d: 0) 的周全守住。$w$ 调到 4 才全守住，这时价值提前度已经从 #f(E1.student.wspt.early, d: 2) 掉到 #f(Mix.student.at("密 + 4 急").early, d: 2)。
+ *同样守得住时，五问一线法在曲线的外侧。* 和 $w = 4$ 比，它的价值提前度高 #f(over("student") * 100, d: 0)%（学生周）、#f(over("office") * 100, d: 0)%（职场周）、#f(over("project") * 100, d: 0)%（项目型）；超载周的保底率是 #pc(E1.overload.wuwen.hard) 对 #pc(Mix.overload.at("密 + 4 急").hard)。线性方法只能把“急”折算成分数，急到什么程度该让路，全看 $w$ 取多少；余量账直接回答“还能拿出几格”，不用折算。
+ *合适的 $w$ 事先不知道。* 在第 5 章小林的一周上，$w = 1$ 守住了全部期限，价值提前度 #f(X1.at("密 + 1 急").early)，比五问一线法的 #f(EX.plans.wuwen.r.early) 还高。差出来的部分，是五问一线法为配位和缓冲付的成本：关掉配位，它是 #f(X1.at("五问一线（不配位）").early)；再把缓冲也关掉，是 #f(X1.at("五问一线（z = 0，不配位）").early)。可是同一个 $w = 1$ 放到 #N(300) 个学生周上，过半的周要误期。只看一个例子，总能找到一个更好的 $w$；要事先定下一个对各种周都稳妥的 $w$，就得取 4 以上，那已经接近截止优先了。

这个实验本身也是第 2 章“把方法写成向量”的一个用处：换一个方法只是换一组权重，“调一调会怎样”就成了可以直接跑的实验。

== E2　缓冲：留多少，留在哪儿

*汇集还是逐件。* 每件事的实际用时在估计上下摆动（标准差约为估计的 #pc(E2a.s, d: 0)）。两种留法：把缓冲 $z s sqrt(sum p^2)$ 留在一串事的最后（汇集），或者给每件事各留 $z s p$（逐件）。@tab-e2a 是 $z = 1.65$ 时的结果，@fig-buffer 左图是各个 $z$ 的结果。

#figure(
  T((auto, auto, auto, auto, auto),
    ([一串几件事], [汇集：平均缓冲（格）], [汇集：按时做完], [逐件：平均缓冲（格）], [逐件：按时做完]),
    ..E2a.rows.filter(r => r.z == 1.65).map(r => (str(r.n), f(r.B, d: 1), pc(r.pooled), f(r.Q, d: 1), pc(r.padded))),
    align: center,
  ),
  caption: [实验 E2a：$z = 1.65$ 时两种留法的缓冲大小和按时率（各 20000 次；正态近似的理论值是 #pc(E2a.phi.at("1.65"))）],
  kind: table,
) <tab-e2a>

#let r16 = E2a.rows.filter(r => r.z == 1.65 and r.n == 16).first()
汇集缓冲的按时率稳定在 94% 上下，和定理 2 的预言只差一个百分点左右（差在分布不是严格的正态）。逐件留的按时率更高，可那是用多得多的格子换的：16 件事时，逐件要留 #f(r16.Q, d: 1) 格，汇集只要 #f(r16.B, d: 1) 格。多出来的 #f(r16.Q - r16.B, d: 0) 格，买的是从 #pc(r16.pooled, d: 0) 到 #pc(r16.padded, d: 0) 的那几个百分点。

#figure(
  placement: auto,
  image("../fig/buffer.svg", width: 100%),
  caption: [实验 E2。左：汇集缓冲的按时率随保护倍数 $z$ 的变化，四条线几乎重合，并贴着理论曲线。右：五问一线法的 $z$ 从 0 调到 4，“整周全守率”和“价值提前度”此消彼长；方块和三角是截止优先和密度优先],
) <fig-buffer>

*保费曲线。* 把缓冲放回整个方法里。场景里的实际用时有三成摆动（没有系统偏差），先让方法“复盘”30 周学到校准系数（#g(calc.min(..E2b.values().map(x => x.kappa)))～#g(calc.max(..E2b.values().map(x => x.kappa)))，来自凑整）和摆幅，再把 $z$ 从 0 调到 4（@tab-e2b、@fig-buffer 右图）。

#{
  let zs = E2b.student.z.keys()
  let cell(k, r) = (pn(r.kept, d: 1), f(r.early))
  [#figure(
    placement: auto,
    T((1.3fr, auto, auto, auto, auto, auto, auto),
      (
        table.cell(rowspan: 2, align: left + horizon)[*做法*],
        table.cell(colspan: 2)[*学生周*], table.cell(colspan: 2)[*职场周*], table.cell(colspan: 2)[*项目型*],
        [全守], [提前], [全守], [提前], [全守], [提前],
      ),
      ..zs.map(z => ([五问一线，$z = #z$], ..three.map(k => cell(k, E2b.at(k).z.at(z))).flatten())),
      table.hline(stroke: 0.45pt),
      ..(("edf", "截止优先"), ("wspt", "密度优先")).map(((id, name)) => (name, ..three.map(k => cell(k, E2b.at(k).ref.at(id))).flatten())),
      align: (left, center, center, center, center, center, center),
    ),
    caption: [实验 E2b：估时有三成摆动时，保护倍数 $z$ 与整周全守率（%）、价值提前度的关系（每类 #N(200) 个场景）],
    kind: table,
  ) <tab-e2b>]
}

#let zk(k, z) = E2b.at(k).z.at(z)
- *不留缓冲不行。* $z = 0$ 时整周全守率只有 #pc(calc.min(..three.map(k => zk(k, "0").kept)), d: 0)～#pc(calc.max(..three.map(k => zk(k, "0").kept)), d: 0)：纸面上守得住的一周，估时只要有三成摆动，就有四分之一到一半要误期。
- *缺省的 $z = 1.65$ 把整周全守率提到 #pc(calc.min(..three.map(k => zk(k, "1.65").kept)), d: 0)～#pc(calc.max(..three.map(k => zk(k, "1.65").kept)), d: 0)*，单个硬期限守住的比例是 #pc(calc.min(..three.map(k => zk(k, "1.65").hard)), d: 0)～#pc(calc.max(..three.map(k => zk(k, "1.65").hard)), d: 0)。
- *$z$ 是一个可以自己拧的旋钮。* 拧到 4，整周全守率和截止优先相当，价值提前度仍然高出 #f((zk("student", "4").early / E2b.student.ref.edf.early - 1) * 100, d: 0)%～#f((zk("project", "4").early / E2b.project.ref.edf.early - 1) * 100, d: 0)%。往回拧，每少一分保险，多一分提前。“我愿意为保底付多少”是主体自己的事，方法只负责把价格标清楚。
- *软期限不在保险范围内。* $z = 1.65$ 时学生周的软期限按时率是 #pc(zk("student", "1.65").soft, d: 0)，低于截止优先的 #pc(E2b.student.ref.edf.soft, d: 0)。缓冲只为硬期限留；真的不能误的事，要标成硬期限。

== E3　走神

只打开“注意力（走神）”这一种机制，走神温度 $tau$ 从 0 调到 2.5（@fig-attention；每类 #N(150) 个场景）。

#figure(
  placement: auto,
  image("../fig/attention.svg", width: 100%),
  caption: [实验 E3a：保底率随走神温度的变化。五问一线法的线是平的],
) <fig-attention>

#let w3(k) = E3a.at(k).wuwen
走神越厉害，没有掩码的方法丢的期限越多：学生周里，截止优先的保底率从 #pc(E3a.student.edf.at("0").hard, d: 0) 降到 #pc(E3a.student.edf.at("2.5").hard, d: 0)，看板从 #pc(E3a.student.kanban.at("0").hard, d: 0) 降到 #pc(E3a.student.kanban.at("2.5").hard, d: 0)。五问一线法在所有温度下都不低于 #pc(calc.min(..E3a.values().map(x => calc.min(..x.wuwen.values().map(r => r.hard)))), d: 1)。

原因不是它让人不走神，而是它让走神变得无害：今日清单上只有付得起的事，人在清单里随便挑，硬期限也不受影响；余量一告急，清单上就只剩那件必须做的事。走神的代价转移到了第二层：学生周的价值提前度从 #f(w3("student").at("0").early) 降到 #f(w3("student").at("2.5").early)。

“同时开几件事”的实验（E3b）已经在第 7 章给出：同时推进四件事，价值提前度降低一到四成，取决于切换损耗的大小。

== E4　校准

让实际用时系统地比估计多四成（再加三成随机摆动）。加上凑整，真实的校准系数是 #f(E4.truth, d: 2)。为了让“按真实用时算仍然排得下”，这个实验里每个时间块多给了几格。比较五种做法（@fig-calib 左图；每类 #N(200) 个场景）。

#figure(
  placement: auto,
  image("../fig/calib.svg", width: 100%),
  caption: [实验 E4。左：实际用时是估计的 1.4 倍时，校准前后的整周全守率和价值提前度。右：记录的事越多，校准系数越准],
) <fig-calib>

#let a4(k, a) = E4.kinds.at(k).arms.at(a)
- *不校准，计划形同虚设。* 整周全守率只有 #pc(a4("student", "未校准").kept, d: 0)（学生周）和 #pc(a4("office", "未校准").kept, d: 0)（职场周）：账上的余量是按乐观的估计算的，实际并不存在。
- *只乘一个系数，就回到 #pc(a4("student", "只校准系数").kept, d: 0) 和 #pc(a4("office", "只校准系数").kept, d: 0)；* 再把摆幅也校准，是 #pc(a4("student", "系数和摆幅都校准").kept, d: 0) 和 #pc(a4("office", "系数和摆幅都校准").kept, d: 0)。
- *截止优先不需要校准也很稳*（#kp(a4("student", "截止优先").kept)% 和 #kp(a4("office", "截止优先").kept)%），因为它本来就把全部时间先给了有期限的事；代价仍然是提前度（学生周 #f(a4("student", "截止优先").early) 对 #f(a4("student", "系数和摆幅都校准").early)）。
- *记多少笔才够？* 右图：只记 3 件事，校准系数的平均误差是 #f(E4.conv.at(0).err, d: 2)；记 10 件是 #f(E4.conv.at(2).err, d: 2)；记 40 件是 #f(E4.conv.at(4).err, d: 2)。所以程序满 3 笔记录就开始用校准系数，并取最近的 20 笔。

== E5　配位

只打开“精力效率”：精力低于事务的“力”时，进度按比例打折。比较配位和不配位（@tab-e5；每类 #N(200) 个场景，先复盘再执行）。

#{
  let row(a) = {
    let s = E5.student.arms.at(a)
    let o = E5.office.arms.at(a)
    (a, pn(s.kept, d: 1), f(s.early), pn(s.fit, d: 0), f(s.span, d: 1), pn(o.kept, d: 1), f(o.early), pn(o.fit, d: 0), f(o.span, d: 1))
  }
  [#figure(
    T((1fr,) + (auto,) * 8,
      (
        table.cell(rowspan: 2, align: left + horizon)[*做法*],
        table.cell(colspan: 4)[*学生周*], table.cell(colspan: 4)[*职场周*],
        [全守], [提前], [匹配], [总工期], [全守], [提前], [匹配], [总工期],
      ),
      ..E5.student.arms.keys().map(row),
      align: (left,) + (center,) * 8,
    ),
    caption: [实验 E5：配位的效果。“纸面”= 精力不影响进度，“实做”= 精力不足时进度打折。总工期 = 最后一件事完成于第几格],
    kind: table,
  ) <tab-e5>]
}

#let s5 = E5.student.arms
#let o5 = E5.office.arms
配位把精力匹配率提高了 #f((s5.at("实做·配位").fit - s5.at("实做·不配位").fit) * 100, d: 0) 个百分点左右。精力真的影响效率时，这换来了时间：同样的事，学生周少花 #f((1 - s5.at("实做·配位").span / s5.at("实做·不配位").span) * 100, d: 0)%，职场周少花 #f((1 - o5.at("实做·配位").span / o5.at("实做·不配位").span) * 100, d: 0)%；职场周的整周全守率也从 #pc(o5.at("实做·不配位").kept, d: 0) 升到 #pc(o5.at("实做·配位").kept, d: 0)（学生周则是 #pc(s5.at("实做·配位").kept) 对 #pc(s5.at("实做·不配位").kept)，差别在 200 个场景的抽样误差之内）。效果是实的，但不大，所以它排在三条原则的最后。

== 小结：哪些结论站得住，哪些要打折

*站得住的。*

+ 守住期限的前提下，倒排让值钱的事明显更早完成（比截止优先高两到四成），而且离穷举的最优解很近。
+ 把“急”和“密”加权相加的简单打分做不到这一点：要守得住，权重就得偏向“急”，提前度随之掉下去。
+ 做不完的时候，止损比任何排序都重要。
+ 缓冲汇集着留，比逐件留省得多：四件事省近一半，十六件事省七成。
+ 把“会伤到硬期限的事”从清单上筛掉，保底就不怕走神。
+ 校准立竿见影：记三五笔“估了几格、实际几格”，乘一个系数。
+ 同时推进的事越少越好。

*要打折的。*

+ *有噪声时，保底不是百分之百。* 缺省设置下单个硬期限守住 97%～99%；要更稳，就调高 $z$，付出提前度。
+ *在“保底”这一层，五问一线法最多和截止优先打平，* 它赢在第二层。只在乎期限、不在乎别的事什么时候做的人，用截止优先就够了。
+ *“择优”是平均意义上的。* 在单个例子上，可以有别的守得住的排法让值钱的事更早完成（小林的一周就是，见 E1d）；五问一线法为缓冲和配位付了成本，也没有保证每一例都最优。
+ *软期限没有保险，* 有噪声时它的按时率低于截止优先。
+ *配位的收益是个位数的百分比。*
+ *多条时间线只有示例级的检验*（第 6 章）。
+ *场景是随机生成的，认知机制的参数是设定的，不是从真人身上测出来的。* 这些实验检验的是“方法在模型里的表现”；模型以外的事，要靠每个人自己的复盘记录来回答。
