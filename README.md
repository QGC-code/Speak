# 开口 KAIKOU 5.1

英文口语训练，面向生活、雅思与工作。说「开口」或「继续开口」。标准课计划三轮，可能提前停止，最多四轮。全课只精选一篇升级稿。按句精读后单独回顾，继续才换场景迁移。明确说「雅思口语模考」使用原独立考官流程。

## 安装与验证

从 [5.1 发布页](https://github.com/QGC-code/Speak/releases/tag/v5.1.0) 下载 kaikou-5.1.zip 并核对 SHA256SUMS。备份旧个人技能，在 ChatGPT 技能管理中用压缩包更新同名 kaikou，确认 SKILL.md 和界面描述均为 5.1。若客户端只支持新建，先保留旧版备份，避免同时启用同名版本。Codex 可把解压后的 kaikou 放入个人 skills 目录。新会话核实加载的技能版本和单稿规则。另行授权原有学习档案，包内不含私人路径。

Studio 独立发布。用合并提交的 SKILL.md 第2节至第7节前内容更新 lib/kaikou-baseline.json 的 teaching 和 commit，同步策略与服务端，测试、构建并保持原访问范围部署。用 resume_practice 验证返回版本、来源 SHA 和教学正文，随后按 archiveLessonId 回读。详见 [宿主协议](kaikou/references/hosts.md) 和 [发布说明](CHANGELOG.md)。

Python 3.10+ 在仓库根运行 `python3 -B tests/accept.py`。标准库即可。用显式检查和 [独立模型记录](tests/model.md) 分别验收控制逻辑与实际语言表现。运行时只需安装 kaikou 目录，tests 中为获准公开的独立案例，不导入生产档案。
