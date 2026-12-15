# 失败记录

| 日期 | 范式 | 任务 id | 失败标签 | 现象 | 可能原因 |
|---|---|---|---|---|---|
| 2026-12-15 | cot | b2-001 | wrong_answer | CoT 不调用工具，读不到 sales.txt，回答错误 | 范式本身无工具（预期） |
| 2026-12-15 | cot | b3-001 | wrong_answer | CoT 无法修改代码，pytest 判分失败 | 范式本身无工具（预期） |
| 2026-12-15 | plan | b3-001 | success（steps=12） | 恰好用满 max_steps=12 才 finish，步数偏多 | executor 步骤冗余，M2 观察 |
| 2026-12-15 | - | - | - | 根目录 `pytest -q` 收集 `tasks/workspace/b3-001` 的故意失败夹具，出现 1 failed | 加 `pytest.ini` 设置 `testpaths = tests` |
| 2026-12-15 | cot | b2-001,b2-003,b2-004,b2-005,b2-006,b2-007 | wrong_answer | 无工具读文件，回答“无法确定”，判分失败 | 范式无工具（预期） |
| 2026-12-15 | cot | b2-002,b3-001,b3-002,b3-004,b3-005 | format_error | 回答无法访问文件/代码或未输出 FINAL 行 | 无工具或未遵守 FINAL 格式 |
| 2026-12-15 | cot | b3-003,b3-006 | wrong_answer | 无法访问代码仓库/运行测试 | 范式无工具（预期） |
| 2026-12-15 | react | b1-007 | wrong_answer | 方程求解算成 x=9.6，期望 8 | 模型算术错误 |
| 2026-12-15 | plan | b1-005 | plan_parse_error | planner 直接输出 "27" 而不是 JSON 计划 | planner 未遵守输出格式 |
| 2026-12-15 | plan | b3-001..b3-006 | success（steps=12） | 6 条 code_fix 全部用满 max_steps=12 才 finish | executor 调用冗余，待 Phase 2/后续优化 |
| 2026-12-15 | - | - | - | Phase 2 测试初次失败 2 项：plan 测试条目缺 `goal` 被 `lab.common.extract_plan` 拒绝；timestamp 断言不一致 | 改成含 `goal` 的 plan 条目；使用完整 ISO timestamp |
| 2026-12-15 | - | - | - | Phase 2 评估中 rule 风险分可能 >1，触发 `ValueError: y_prob contains values greater than 1: 1.5` | 仅在分数位于 [0,1] 时计算 Brier，否则记 None |
| 2026-12-15 | react / plan | 全部 | 样本不足 | 20 条任务中 ReAct 仅 b1-007 失败、Plan 仅 b1-005 失败；跨范式迁移目标每范式仅 1 个正类，指标不可判定 | 后续需扩大任务数、重复次数或增加难例，不能把当前指标当结论 |
| 2026-12-15 | 全部 | 全部 | 评估设计限制 | 检查点按完整轨迹步数回看（first/p25/p50/p75/last），不是在线部署触发器；majority OOF 因折间常数折差异 AUROC 非 0.5 | 报告中如实说明；后续可改为固定步预算或在线触发器评估 |
| 2026-12-15 | 全部 | 全部 | MVP 口径修正 | 用户指出 MVP 核心应是“只用可观测轨迹特征做早期失败预警 + 预测器跨 CoT/ReAct/Plan 迁移”，而非先做三范式横评 | 三范式对照改标为数据底座；MVP 核心新增全部 6 个跨范式方向与 `forecast/run_mvp.py`，旧名 `run_phase2` 保留兼容 |
| 2026-12-15 | 全部 | 全部 | 跨范式评估限制 | 全 6 方向迁移结果混合不稳定；ReAct 5/48、Plan 10/48 失败正类仍少；单类源已用 `insufficient_source_classes` 标记 | 只作探索性描述，不作“迁移可行/不可行”的结论 |
| 2026-12-15 | react / plan | h2-003, h2-008 | wrong_answer | 模型答 42.5 / 178.8，判分期望 42.50 / 178.80；严格 exact 比较把尾随零格式差异算成错误（提示词已要求保留两位小数） | 属格式问题而非数值算错；保留严格判分并在报告中说明，不改成宽松判分以免改变口径 |
| 2026-12-15 | plan | h1-004, h2-001 | wrong_answer | h1-004 答 46（期望 41）；h2-001 答 730.0（期望 552.25，应为加权/正确公式）；其余 h2-002/h2-003/h2-008 为数值/格式错误 | 规划或执行计算错误，列入 Phase 2 失败样本 |
| 2026-12-15 | - | - | - | hard 任务脚本初次生成时 h2-007 目录未创建导致写 schedule.csv 前需补 mkdir；已修复脚本并重跑验证 | 生成脚本漏 `(WS / "h2-007").mkdir(...)`；已补上 |
| 2026-12-15 | - | - | - | 框架对照的 token/耗时与裸实现不是严格受控（system prompt、消息封装、token 统计口径不同）；LangChain ReAct/AutoGen ReAct 通过 b1-007，LangChain Plan 仍 b1-005 plan_parse_error | 框架适配差异；README 已标注为非受控探索，需面试/报告中说明 |
