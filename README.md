# Speak · KAIKOU 4.0 测试版

[开口技能](kaikou/SKILL.md) 包含全文精读、迁移训练、原生可选交互和 Speaking Studio 断点协议。原有 Library 用户继续使用原归档。新版教学规则位于 Studio 加载器读取的第 2–6 节。

复测可运行 `python -m pip install jsonschema` 和 `python -m unittest discover -s tests -v`。如持有 Studio 源码，可运行 `python tests/studio_roundtrip.py PATH/TO/lib/archive.mjs`。代码测试使用虚拟记录。生产教学规则版本以 resume_practice 中的 kaikouGuidance.commit/status 为准。
