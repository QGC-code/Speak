> 仅供识别和恢复旧档案。正式课程只读写 Speaking Studio。以下旧文件协议不得用于新增课程、选取断点、单独写档或失败回退。

# 进度与证据协议

在现有唯一 JSON 顶层新增 immersion_v2，不删除、重命名或覆盖 schema v3 字段。首次读取时先检查实际结构；不存在则在第一次真实记录时初始化。已有历史不能被当作新证据，数据不一致原样保留。

建议结构：
- version: 2
- cursor: lesson_id, stage, sentence_index (从0起), review_shown, pending_question, repair_round, updated_at；保存原文、句子数组与目标ID，另存最近纠错语料，确保断点可恢复。
- 保留旧 repair_passages 和所有 repair_* 字段快照。在 immersion_v2.lessons51[lesson_id] 保存 mode、预算用量、轮次、阶段、原题、原答、反馈状态、目标、唯一必学材料、可选旧稿、索引、停止原因和事件。旧 OUTPUT 有题则等待，有答待评则先评。旧 REPAIR 有稿未讲则恢复精读前。原指针与新状态分层，已有新状态优先。已展示的精读推进至复习，复习后等待继续。旧 RETEST 待答不重出。
- items: 以稳定类型+规范化词块/句型标识索引，每项含 type, canonical, legacy_id (如匹配), level, due, interval_step, last_review, evidence_ids。
- events: 追加记录，唯一 event_id（同一实际回答或展示阶段与目标ID的稳定组合，重试复用）、lesson_id, time, topic, item_id, event_type, prompt, learner_excerpt, hint, correctness, naturalness, evidence_note, modality。event_type 区分 exposure, comprehension, guided, recall, transfer, failure, not_observed, correction, stage_change；hint: full, keyword, none_reported, unknown。明确无提示但是否回看无法确定时记录 none_reported，不声称监控到用户行为。
- weaknesses: 语法或搭配模式，真实原句、改法、观察次数、最近时间、待练状态；疑似转写不计。
- daily_memory: 按 [每日记忆协议](daily-memory.md) 保存日期索引、待写队列与已确认事件引用；不修改旧字段，不把日志当成新的独立回忆证据。

证据原则：
- exposure 只证明展示，不证明用户理解或完成朗读；用户报告朗读记自报。
- comprehension 需用户释义、选择或实答显示理解，不凭教练讲解升级。
- guided/即时模仿最多 S3；同日无提示正确可 S4，但不视为延迟记忆；不同话题且无提示证据为 S5；S6 需跨日证据（两次不同日不同情境，其中一次至少7天后）。
- 未使用、合理同义表达、题面没有合适机会 -> not_observed，不记失败或降低等级；提示后使用只证明 guided；明确尝试后搭配错误或主动说想不起来 -> failure。
- 单词块与整段语法/内容分别评价；不以华丽程度评记忆。失败不删除历史证据，当前掌握可降一级，安排次日。
- 初次接触 due=次日；间隔独立成功（非同日重复）逐级 1→3→7→14→30天，上限30天；失败回到1天；没有观察则保留到期日。不得仅阅读即重置 due，允许优先排入新语料进行教学。
- 旧 chunks 按原 due 和 introduced 状态进入候选复习库，逾期最早优先。若新 item 与旧词块匹配，保存 legacy_id，旧 q、reps、evidence、history、due 原值不改写；新证据使用 immersion_v2 独立调度。新 item 有新 due 后只用它调度，避免双重重复；未迁移项目仍使用旧 due。
- 每个阶段及答复保存实际增量。版本冲突时重读最新文件，按 event_id 去重追加，维护其他会话字段。cursor 冲突不得覆盖更新的另一课，保留各 lesson cursor 并选最近明确活跃课；不要重复增加次数。保存前校验 JSON、唯一 ID 和引用有效性。

调度借鉴（不是内置算法）：Lute https://github.com/LuteOrg/lute-v3 的文本学习、FluentAnyLang https://github.com/Jim-Elijah/fluent-any-lang 的逐句听读、FSRS https://github.com/open-spaced-repetition/fsrs4anki 的按复习表现调度。研究参考 https://doi.org/10.1002/tesq.445 和 https://doi.org/10.1177/13621688211053525。固定间隔是可调的初始策略，并非声称最佳。

### 6.0 证据适配

full、keyword、guided 均按有帮助处理。none_reported 和 unknown 不推断为 verified_none。另存证据来源，只有可核实独立条件才传 verified_none。level 保留历史最高，lapsed 表示当前待再验证，last_failure 记录失误日期。首次正确但帮助未知时设次日观察，不赋独立等级。复测按原题、日期、场景和提示标记留证。按区间统计时保留历史作为间隔依据，只统计区间内的实际作答。
