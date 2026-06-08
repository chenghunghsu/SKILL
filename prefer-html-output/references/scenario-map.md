# 场景映射表

> agent 在 Layer 2 场景识别时优先查这张表；命中后必须先 `Read` 对应示例文件再生成 HTML。

## 类别 1 · 方案/设计对比
- **#01 exploration-code-approaches** — 并排展示 3 种代码实现方案 | 形态：分列对比卡片
  - 文件：`references/examples/01-exploration-code-approaches.html`
  - 触发关键词：对比方案、A/B/C 方案、实现路径对比、几种写法
  - HTML 优势：空间并列让差异一眼可见；markdown 三段文字会变成"三堵墙"
- **#02 exploration-visual-designs** — 多个布局/调色板方向并排 | 形态：缩略图栅格
  - 文件：`references/examples/02-exploration-visual-designs.html`
  - 触发关键词：设计方向、UI 风格选项、颜色方案
  - HTML 优势：让用户"对设计做出反应"而非"想象"

## 类别 2 · 实施计划
- **#16 implementation-plan** — 时间轴里程碑 + 数据流图 + 风险表 | 形态：多模块综合页
  - 文件：`references/examples/16-implementation-plan.html`
  - 触发关键词：实施路线、roadmap、里程碑、时间轴、风险
  - HTML 优势：综合视图（时间 + 风险 + 数据流）一页可见

## 类别 3 · 代码审查输出
- **#03 code-review-pr** — diff 渲染 + 边际注释 + 严重级标签 | 形态：注释式 diff
  - 文件：`references/examples/03-code-review-pr.html`
  - 触发关键词：PR 评审、diff 评论、code review 报告
  - HTML 优势：空间信息（行号、注释位置）比扁平 markdown 易扫描
- **#17 pr-writeup** — 动机 + 前后对比 + 按文件讲解 | 形态：结构化 PR 描述
  - 文件：`references/examples/17-pr-writeup.html`
  - 触发关键词：PR 描述、变更说明、前后对比
  - HTML 优势：层次清晰，审查者能定位想看的部分

## 类别 4 · 代码理解 / 架构图
- **#04 code-understanding** — 代码逻辑标注 + 跳转链接 | 形态：带注释源码
  - 文件：`references/examples/04-code-understanding.html`
  - 触发关键词：讲解这段代码、陌生模块讲解、code walk-through
  - HTML 优势：交互式跳转 + 视觉强调，markdown 做不到

## 类别 5 · 设计系统 / 组件展示
- **#05 design-system** — 颜色/字体/间距 token 渲染为可复制色板 | 形态：可视化 token 库
  - 文件：`references/examples/05-design-system.html`
  - 触发关键词：色板、design token、设计系统、字号规范
  - HTML 优势：渲染样式即文档；markdown 只能描述
- **#06 component-variants** — 组件所有尺寸/状态/意图 平铺 | 形态：矩阵网格
  - 文件：`references/examples/06-component-variants.html`
  - 触发关键词：组件状态总览、按钮变体、UI 状态
  - HTML 优势：一张图看完所有变体

## 类别 6 · 原型 / 动画 / 交互
- **#07 prototype-animation** — 隔离动画 + 时长/缓动滑块 | 形态：交互沙箱
  - 文件：`references/examples/07-prototype-animation.html`
  - 触发关键词：动画效果、过渡、缓动
  - HTML 优势：运动只能感受不能描述，5 秒胜过 500 字
- **#08 prototype-interaction** — 4 个链接的可点击屏幕 | 形态：迷你原型
  - 文件：`references/examples/08-prototype-interaction.html`
  - 触发关键词：点击流程、交互草稿、操作路径
  - HTML 优势：交互体验只能交互式验证

## 类别 7 · 图示 / 流程图
- **#10 svg-illustrations** — 内联 SVG 图，可手动调 | 形态：博客内联图
  - 文件：`references/examples/10-svg-illustrations.html`
  - 触发关键词：SVG 图、技术插图、概念可视化
  - HTML 优势：agent 拿到"真正的笔"，向量图可粘贴最终文档
- **#13 flowchart-diagram** — 流程图，节点可点击展开 | 形态：可交互流程图
  - 文件：`references/examples/13-flowchart-diagram.html`
  - 触发关键词：部署流程、决策树、状态机、工作流
  - HTML 优势：复杂分支结构 markdown 表达不出来

## 类别 8 · 演示 / 报告 / 讲解
- **#09 slide-deck** — 箭头键导航的单文件幻灯片 | 形态：演示文稿
  - 文件：`references/examples/09-slide-deck.html`
  - 触发关键词：幻灯片、ppt、演讲稿、分页展示
  - HTML 优势：20 行 JS 即可做演示
- **#11 status-report** — 周报：已发布/延期/小图表 | 形态：状态卡片
  - 文件：`references/examples/11-status-report.html`
  - 触发关键词：周报、月报、status update、进度汇报
  - HTML 优势：让"会被浏览的文档"变成"会被认真读的"
- **#12 incident-report** — 分钟级时间轴 + 日志 + checklist | 形态：事件复盘
  - 文件：`references/examples/12-incident-report.html`
  - 触发关键词：事件复盘、postmortem、故障报告、RCA
  - HTML 优势：时间轴 + 色彩极大提升可读性
- **#14 research-feature-explainer** — 速览框 + 折叠步骤 + 标签代码 + 术语表 | 形态：教程式讲解器
  - 文件：`references/examples/14-research-feature-explainer.html`
  - 触发关键词：功能讲解、feature explainer、教程
  - HTML 优势：分层结构让新主题可导航
- **#15 research-concept-explainer** — 实时交互演示 + 对比表 + 悬停术语 | 形态：概念探索器
  - 文件：`references/examples/15-research-concept-explainer.html`
  - 触发关键词：概念讲解、原理解释、可视化教学
  - HTML 优势：交互式探索 vs markdown 的线性转储

## 类别 9 · 临时编辑器（少见）
- **#18 editor-triage-board** — 拖放看板，导出 markdown | 形态：mini 工具
  - 文件：`references/examples/18-editor-triage-board.html`
  - 触发关键词：分类看板、ticket triage、优先级排序
  - HTML 优势：临时为当前任务造的编辑器
- **#19 editor-feature-flags** — 分组切换 + 依赖警告 + 复制 diff | 形态：mini 工具
  - 文件：`references/examples/19-editor-feature-flags.html`
  - 触发关键词：feature flag 编辑、配置切换
  - HTML 优势：交互比纯文本快得多
- **#20 editor-prompt-tuner** — 模板槽 + 实时样本重渲 | 形态：mini 工具
  - 文件：`references/examples/20-editor-prompt-tuner.html`
  - 触发关键词：prompt 调优、模板迭代
  - HTML 优势：迭代工作流闭环

## 场景关键词 → 编号 快查

| 关键词 | 编号 | scenario key（传给 render.sh） |
|---|---|---|
| 对比方案 | 01 | comparison |
| 设计方向 | 02 | comparison |
| 实施计划 | 16 | implementation-plan |
| PR 评审 / code review | 03 | pr-review |
| PR 描述 / 变更说明 | 17 | pr-writeup |
| 代码讲解 | 04 | code-understanding |
| 设计系统 / 色板 | 05 | design-system |
| 组件状态 | 06 | component-variants |
| 动画 | 07 | prototype |
| 交互草稿 | 08 | prototype |
| SVG 图 | 10 | svg-illustration |
| 流程图 / 决策树 | 13 | flowchart |
| 幻灯片 | 09 | slide-deck |
| 周报 / 月报 | 11 | weekly-report |
| 事件复盘 | 12 | incident-report |
| 功能讲解 | 14 | feature-explainer |
| 概念讲解 | 15 | concept-explainer |
| 看板 | 18 | triage-board |
| feature flag | 19 | feature-flags |
| prompt 调优 | 20 | prompt-tuner |
