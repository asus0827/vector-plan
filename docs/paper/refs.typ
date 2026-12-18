#import "lib.typ": *

#heading(numbering: none)[参考文献]

本文的框架、五问一线法和程序是自己搭的，但每一块砖都有来历。密度优先和“从后往前排”来自单机排序理论：前者是 Smith（1956）规则，后者在所有事一样重要时就是 Smith 的倒排法，带依赖关系的推广见 Lawler（1973）；截止优先来自 Jackson（1955）；一般情形的难度见 Lenstra 等（1977）。项目管理部分来自关键路径法（Kelley 和 Walker，1959）和关键链（Goldratt，1997），汇集缓冲的想法出自后者。四象限法、GTD、看板分别见 Covey（1989）、Allen（2001）、Anderson（2010）。认知机制方面，计划谬误见 Kahneman 和 Tversky（1979）、Buehler 等（1994），切换损耗见 Monsell（2003），注意力的 softmax 形式借自 Vaswani 等（2017），配位用到的重排不等式见 Hardy 等（1934），“事情会膨胀到占满给它的时间”出自 Parkinson（1955）。

#{
  set text(size: 9.2pt)
  let items = (
    [Allen D. Getting Things Done: The Art of Stress-Free Productivity. New York: Viking, 2001.],
    [Anderson D J. Kanban: Successful Evolutionary Change for Your Technology Business. Sequim: Blue Hole Press, 2010.],
    [Buehler R, Griffin D, Ross M. Exploring the “planning fallacy”: why people underestimate their task completion times. Journal of Personality and Social Psychology, 1994, 67(3): 366–381.],
    [Covey S R. The 7 Habits of Highly Effective People. New York: Free Press, 1989.],
    [Goldratt E M. Critical Chain. Great Barrington: North River Press, 1997.],
    [Hardy G H, Littlewood J E, Pólya G. Inequalities. Cambridge: Cambridge University Press, 1934.],
    [Jackson J R. Scheduling a production line to minimize maximum tardiness. Research Report 43, Management Science Research Project, University of California, Los Angeles, 1955.],
    [Kahneman D, Tversky A. Intuitive prediction: biases and corrective procedures. TIMS Studies in Management Science, 1979, 12: 313–327.],
    [Kelley J E, Walker M R. Critical-path planning and scheduling. Proceedings of the Eastern Joint Computer Conference, 1959: 160–173.],
    [Lawler E L. Optimal sequencing of a single machine subject to precedence constraints. Management Science, 1973, 19(5): 544–546.],
    [Lenstra J K, Rinnooy Kan A H G, Brucker P. Complexity of machine scheduling problems. Annals of Discrete Mathematics, 1977, 1: 343–362.],
    [Monsell S. Task switching. Trends in Cognitive Sciences, 2003, 7(3): 134–140.],
    [Parkinson C N. Parkinson's law. The Economist, 1955-11-19.],
    [Smith W E. Various optimizers for single-stage production. Naval Research Logistics Quarterly, 1956, 3(1–2): 59–66.],
    [Vaswani A, Shazeer N, Parmar N, et al. Attention is all you need. Advances in Neural Information Processing Systems 30, 2017: 5998–6008.],
  )
  // 整张文献表不跨页；每条悬挂缩进
  block(breakable: false, for (k, x) in items.enumerate() {
    par(first-line-indent: 0em, hanging-indent: 2.4em, leading: 0.6em, spacing: 0.62em, justify: false)[\[#(k + 1)\]#h(0.6em)#x]
  })
}
