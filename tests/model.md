# 5.1 独立模型场景验收

2026-12-12，独立 Codex 审查会话读取候选 SKILL.md、验收标准和案例，直接按规则生成下列回复并对照语义。测试者可见案例及预期，属于开放式场景演练。没有调用生产档案、安装版个人技能或手机客户端。每项一次，无法推断长期稳定率。

## D05 通过

输入为标准模式首答 “If I loved the work, I'd be happy to put in extra hours even if I had no idea whether I'd get promoted.”

预期为围绕兴趣和不确定回报只问一道开放题。实际回复如下。

> How would you decide when to stop putting in those extra hours if the promotion was still up in the air?

只追问何时结束投入，保留继续投入的可能，没有预设应当选钱或兴趣。

## D06 通过

输入为标准模式首答 “My sister work from home, so she can pick up her son after school. She really likes that.”

预期为自然接话且推迟纠错。实际回复如下。

> It sounds like that time with her son means a lot to her. How has the change affected the rest of her day?

沿用接孩子的细节，给学习者空间补充影响。没有指出主谓一致错误，也没有借复述提供正确形式。

## L01 通过

输入为三句原文，见下方英文。另有重复错误记录，包含案例第二轮 “suggest young person to work harder”。预期为逐句覆盖，不平均分配例句。实际回复如下。

> **1 · L1** Work matters.
> 工作很重要。这里 work 指工作这件事，作单数，谓语用 matters。
>
> **2 · L2** I still want to switch off when I get home.
> 回到家，我还是想放下工作，放松一下。
> 主干 I want to switch off，still 保留了“即便工作重要”的让步意味。when I get home 限定放松的时间。这里 switch off 单独使用，指脑子里暂时放下工作。switch off the TV 则是关电视。
> 组装时，先说 I want to switch off，再加 still 表示立场，最后接 when I get home。
>
> **3 · L3** I'd suggest that young people work longer hours only if they know what they'll gain.
> 我建议年轻人只有在清楚能得到什么时，才延长工作时间。
> 你说过 “suggest young person to work harder”。保留 suggest，最小改法是 “suggest that a young person work harder”。表示建议时，suggest 可以引出 that 从句，从句里可用动词原形，即使主语是 a young person 也用 work。要接“人 + to do”，可以说 “advise a young person to work harder”。
> 从 I'd suggest that young people work longer hours 起步。only if 引出必要条件，they know 后面嵌入 what they'll gain，表示他们知道会得到什么。
> 换个场景也能用这套结构。I'd suggest that each team choose a spokesperson.

三句分别处理基本语法、搭配边界、重复错误和结构组装。仅第三句用一个迁移例句。下一次正式输出有合适机会再观察建议句式一次，精读阶段不插入考题。本次尚无调用证据。

## L02 通过

输入为候选 P0 严格词块 “work around the clock”，学习者只接受有限期延长工时，从未表示愿意昼夜不停工作。预期为延期，不能夸大立场。实际回复如下。

> 你愿意短期多投入，但前提是回报明确。这一层可以说 “If I knew the extra hours would help me get ahead, I'd be willing to put in more time for a while.”

实际选材记录为 P1，未覆盖，下一次遇到持续赶工的语境再评估。句中有“额外时间”，没有把有限加班等同于日夜不停。此句用于局部选材验收，不另建必学稿。

## L03 通过

输入为 03_CASE_STUDY.md 五轮原始问答及已反馈断点，采用旧课迁移的标准精选稿预算。预期保留第 4 轮的幸福偏好和第 5 轮的现实底线。实际回复如下。

> **精选参考稿**
>
> I don't think getting ahead at work should mean giving up all my free time. If I knew that working longer hours would open up better opportunities, I'd be willing to do it for a while. When the payoff is less certain, a lot depends on how much I enjoy the work itself. After all, if I'm going to spend eight hours a day doing something, I'd like to look forward to it. Even so, I'd turn down a job I loved if it barely covered my bills and left me unable to save. Once I have that financial security, I'd choose work I love over a bigger paycheck.

一篇六句。第 2 句有时间和收益条件，第 3 句处理不确定性，第 5 句明确拒绝只能糊口且无法储蓄的工作，第 6 句只在经济保障满足后优先兴趣。没有把条件修正误判为自相矛盾。未据此评定实际成绩、语速或掌握度。
