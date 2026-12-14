# Claude Code Skills

[한국어](README.md) | [English](README.en.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[@seungboshim](https://github.com/seungboshim) 创建的 Claude Code 技能集合。

<p align="center">
  <strong>korean-tone 已迁移到独立仓库 →
  <a href="https://github.com/fromshim/korean-tone">fromshim/korean-tone</a></strong><br>
  <code>/plugin install korean-tone@fromshim</code>
</p>

---

## 技能列表

### korean-tone → [fromshim/korean-tone](https://github.com/fromshim/korean-tone)

让 Claude 的韩语自然流畅，同时保留 `client_id` 等需要检索的代码标识符。
附带写作技能与 `tone-linter` 钩子。现由独立仓库维护，本市场仍保留入口。

### shimmy-tone

开发博客 (velog) 的写作声音 — 用日常比喻、标题党加反转、梗和 emoji 把难懂的概念讲得有趣。
它叠加在 korean-tone 之上：翻译腔禁令保留，但「少用 emoji」这条护栏被刻意解除。

### feature-flow

从头到尾贯穿一个屏幕/功能的完整周期指南 — scope → plan → execute → review → commit → document。

- 9 个步骤,每次过渡都有用户检查点
- 执行期间的 Karpathy 4 原则 self-monitoring (Think / Simple / Surgical / Goal-driven)
- 可选的文档化步骤 — `_inbox/{research,spec,patch,scratch}` → `research-notes/` / `feature-specs/` 晋级流程
- 项目无关 — 适应你现有的约定

### feature-flow-superpowers

feature-flow 的 superpowers 集成版本。每个 step 显式调用对应的 superpowers 技能。

- 需要 [superpowers](https://github.com/obra/superpowers) 插件
- 通过 `superpowers:test-driven-development` 实现 TDD-first 执行
- 通过 `superpowers:verification-before-completion` 实现 evidence-based 完成
- 显式解决 4 原则 ↔ TDD 风格冲突

### daily

会话定向 + 工作推荐 — 读取 backlog、最近的补丁说明和 git 状态，生成"我在哪里"的概览和按优先级排序的"该做什么"清单。

- 只读 — 仅定向和推荐，不修改文件
- 发现你的 backlog/patch 约定（项目无关）
- 作为 feature-flow 的周期入口配套

### worklog

工作后的文档化流程 — 简洁的 release-note 补丁说明 + (行为变化时) feature-spec 更新 + backlog 勾选，一次完成。

- 与完整周期解耦 — 任何一段工作后都可单独调用
- 项目无关 — 发现你的文档约定
- 作为 feature-flow 的周期出口配套

### handoff

从 100k token 起每隔 50k(也包括空闲压缩阈值和自动压缩窗口 -10、-5 个百分点处)静默准备简短的交接文档 `.claude/handoff.local.md`,从 80% 起才建议 `/clear`。compact 或 `/clear` 后把文档交给新会话。

- 文档控制在 40 行、3,000 字以内,compact 后注入也不会重新占满上下文
- 准备过程是静默的,只有到 80% 以上才通知用户
- 超过 80% 后,每次超过 85、90、95% 都会重写文档,迟一点整理也能留下最新状态
- 离开超过 1 小时、上下文在 100k 以上时回来,会拦下一次提示并建议 `/clear`(缓存已过期);重新发送同一条消息即可继续,`HANDOFF_IDLE_BLOCK=0` 可关闭
- 钩子的动作记录在 `~/.claude/handoff-events.jsonl`,`python3 hooks/handoff.py audit` 以表格显示指示次数、实际写入率、注入和拦截
- 用 `/handoff` 随时手动刷新
- 附带 Stop、SessionStart、UserPromptSubmit 钩子,自动检测仅在作为 Claude Code 插件安装时才生效

### tailwind-design-system

Tailwind CSS + Next.js 项目的设计系统构建器与重构指南。

- 从初始设计提示到 style audit、semantic token 定义、共享组件提取、迁移以及持续的 compliance 审查
- 同时支持新项目 (Phase 0: 设计提示) 与现有项目 (Phase 1: style audit)
- 用于设计令牌合规的 ongoing audit 模式

### refined-ui

只需一个主色和一句概念，就能在其上一致地做出显得精致的 UI。

- 不替你决定颜色和氛围，而是把给定主题落实到 token、表面、文字和动效的规则
- 附带仅用标准库的脚本，按 WCAG 对比度 (正文 4.5:1，大字与图标 3:1) 从主色推导 key / key-on / key-ink / key-soft 及暗色值
- 涵盖偏向主色的墨色阶、语义色规则、veil / glass / paper 表面层级，以及空状态、加载、错误模式

### truman

把今天的开发痕迹做成第三人称观察类纪录片剧集。

- 汇总 commit、reflog、Claude 会话里你输入的发言与 shell 历史，再编成剧本
- 季与集数会累积，没做完的事就成为下集预告；同一项反复出现时会写成「连续三集登场」
- 结尾两块（制作笔记、下集预告）只写可观测的信号，可以直接当复盘用
- 采集全部基于本地文件，只读，不联网

### date-sim

在聊天里完整跑一次模拟相亲，用来训练对话习惯。

- 只需选难度、场地和对象，就会进行 8~12 轮。每轮给出好感度变化和一句点评
- 对方身上有一个雷区和一个隐藏需求。需求全程不公开，只在报告里揭晓
- 结束后给出复盘报告：自我陈述占比、提问次数、三个转折点，以及只有一条的下次练习课题
- 次数累积后会和上一次对比，同一条指摘出现三次以上就标记为「顽疾」
- 平淡的回答不会得高分。对方替你把话都接住的设定练不出东西

### prompt-mbti

把你一直以来对智能体说过的话全部数一遍，诊断你的指令习惯。

- 用指令长度、工作时段、要求确认的频率、仓库集中度四条轴，给出 16 型中的一个
- 依据全是真实数字。不用答题，它数的是你已经说过的话
- 还会给出口头习惯和字母缩写（`ㄱㄱ`、`ㅇㅋ`）排行
- 指标距阈值三个百分点以内会标为「边界型」，不硬往一边推
- 不输出指令原文，只给数值与词频，也不联网

### harness-audit

清点这台机器上安装的全部技能与插件，找出损坏和前后不一致的地方。

- 扫描四个范围：`~/.claude/skills`、`~/.claude/plugins`、市场仓库，以及各项目的 `.claude`。
- 识别指向不存在目标的符号链接、与目录不符的安装、以及只占地方的捆绑包。
- 计数由脚本确定性地完成。代理的报告与脚本不一致时，以脚本为准。
- 调查只读。删除或修复只在你从建议中选定之后进行。
- 可与上次结果比较，只输出这次变化的部分。

详细说明见 [skills/harness-audit/SKILL.md](skills/harness-audit/SKILL.md)。

### korean-landing

在以韩语文本为主的落地页上，补齐其他设计技能留下的三处空白。

- 韩语排版：`word-break: keep-all`、按词节换行、字体栈与字重。
- 令牌与明暗契约：两种主题共用同一套令牌名称，只有取值不同。
- 状态传达：用 `aria-live` 告知屏幕外发生的事，并照顾焦点。
- 其余交给别的技能：画面设计交给 `impeccable`，检查交给 `web-design-guidelines`，文案交给 `humanize-korean`。
- 不挑技术栈。只定规则，实现遵循项目已有的做法。

详细说明见 [skills/korean-landing/SKILL.md](skills/korean-landing/SKILL.md)。

### creative-web

规划并制作以交互为主角的页面。适用于个人网站、作品集、活动落地页等需要令人记住的场景的地方。

- 不堆砌效果，只选一个代表场景，其余动效保持简短克制。
- 以场景为单位解读参考网站，区分源码确认的内容与仅凭画面的推测。
- 用真实内容做出 2~3 个候选，亲手比较后再选。
- 使用经过验证的做法：海报式字标、覆盖式封面、排版索引、作品墙、详情过渡、可操作的讲解组件。
- 每个场景旁边都保留普通路径，触屏、键盘和减少动态效果设置下也能完整获取内容。
- 韩语排版、令牌与状态传达遵循 `korean-landing`，表现与动效的范围由本技能负责。

详细说明见 [skills/creative-web/SKILL.md](skills/creative-web/SKILL.md)。

### session-move

移动或重命名仓库文件夹后，把旧路径下积累的 Claude、Codex、opencode 对话接到新路径上继续使用。

- 三个工具都按文件夹路径归档对话，文件夹一变，`--continue` 和 `resume` 就找不到旧对话。
- `scan` 通过 origin URL 和首个提交哈希匹配旧路径与新路径。
- `move --dry-run` 先展示将要改动的内容，确认后再实际迁移。
- Claude 对话采用复制，Codex、opencode 记录改写为新路径。改写前的原件会另行备份。
- 附带回归测试（`test-session-move.sh`），在临时 HOME 中模拟三个工具的存储。

详细说明见 [skills/session-move/SKILL.md](skills/session-move/SKILL.md)。

---

## 安装

### 作为插件安装

仅适用于 Claude Code。可逐个选择技能，并用 `/plugin` 启用或停用。

```bash
/plugin marketplace add seungboshim/skills
/plugin install shimmy-tone@seungboshim-skills
/plugin install feature-flow@seungboshim-skills
/plugin install feature-flow-superpowers@seungboshim-skills
/plugin install daily@seungboshim-skills
/plugin install worklog@seungboshim-skills
/plugin install handoff@seungboshim-skills
/plugin install tailwind-design-system@seungboshim-skills
/plugin install refined-ui@seungboshim-skills
/plugin install truman@seungboshim-skills
/plugin install date-sim@seungboshim-skills
/plugin install prompt-mbti@seungboshim-skills
/plugin install harness-audit@seungboshim-skills
/plugin install korean-landing@seungboshim-skills
/plugin install creative-web@seungboshim-skills
/plugin install session-move@seungboshim-skills
```

### 通过 skills.sh 安装

除 Claude Code 外，还会安装到 Codex、Cursor、Antigravity、Amp、Gemini CLI 等。
下面的命令会一次性获取本仓库的全部技能。

```bash
npx skills add seungboshim/skills
```

> korean-tone 位于 [fromshim/korean-tone](https://github.com/fromshim/korean-tone)。

## 许可证

MIT
