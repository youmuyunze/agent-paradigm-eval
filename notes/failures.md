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
| 2026-12-15 | 全部 | 全部 | 迁移评估协议问题 | 第一版跨范式迁移在源/目标使用同一批 48 条任务的 task_id 训练/测试，属于任务泄漏，不能证明范式迁移 | 第二版改为按 task_id 留出目标任务组（GroupKFold），`task_held_out=True`；结果见 `reports/phase2_results.json` |
| 2026-12-15 | 全部 | 全部 | 结果邻近特征 | `has_answer`/`plan_parse_failed`/`format_hint_count` 与前缀答案/错误状态距离过近，可能泄漏结果信号 | 主模型改用 9 维 `PRIMARY_FEATURE_NAMES` 排除；三者仅保留在 single_feature_auroc 诊断和 rule 基线；待做全 12 维与 9 维并列消融 |
| 2026-12-15 | 全部 | 全部 | 在线检查点样本不足 | k2 后 CoT 无 rows；ReAct 仅 5 个失败（k3=2、k4=1、k6=0），Plan 10 个失败（k6=2）；后期指标（如 ReAct k3 MLP 0.964、Plan k6 1.000）来自极少正类，不具稳定统计意义 | 如实报告并限制结论；扩题/重复增加正类后再评估，不用造必败题凑数 |
| 2026-12-15 | react/plan | h2-003,h2-008 | 判分敏感性 | 严格 exact 判分把尾随零格式（42.5 vs 42.50、178.8 vs 178.80）计为失败；数值归一化后 ReAct 29→31、Plan 24→26 成功，CoT 不变 | 主结果仍用严格 exact；由 `forecast/grade_sensitivity.py` 单独报告限制 |
| 2026-12-15 | 全部 | 全部 | 桶效应 | CoT 失败集中在 one_lookup 15/15、code_fix 14/14（no_tool 2/19），单范式 CoT 指标含任务桶效应 | 结果增加 bucket_counts 与 by_bucket；报告中必须分桶解释 |
| 2026-12-15 | 全部 | 全部 | MVP 口径修正 | 用户指出 MVP 核心应是“只用可观测轨迹特征做早期失败预警 + 预测器跨 CoT/ReAct/Plan 迁移”，而非先做三范式横评 | 三范式对照改标为数据底座；MVP 核心新增全部 6 个跨范式方向与 `forecast/run_mvp.py`，旧名 `run_phase2` 保留兼容 |
| 2026-12-15 | 全部 | 全部 | 跨范式评估限制 | 全 6 方向迁移结果混合不稳定；ReAct 5/48、Plan 10/48 失败正类仍少；单类源已用 `insufficient_source_classes` 标记 | 只作探索性描述，不作“迁移可行/不可行”的结论 |
| 2026-12-15 | react / plan | h2-003, h2-008 | wrong_answer | 模型答 42.5 / 178.8，判分期望 42.50 / 178.80；严格 exact 比较把尾随零格式差异算成错误（提示词已要求保留两位小数） | 属格式问题而非数值算错；保留严格判分并在报告中说明，不改成宽松判分以免改变口径 |
| 2026-12-15 | plan | h1-004, h2-001 | wrong_answer | h1-004 答 46（期望 41）；h2-001 答 730.0（期望 552.25，应为加权/正确公式）；其余 h2-002/h2-003/h2-008 为数值/格式错误 | 规划或执行计算错误，列入 Phase 2 失败样本 |
| 2026-12-15 | - | - | - | hard 任务脚本初次生成时 h2-007 目录未创建导致写 schedule.csv 前需补 mkdir；已修复脚本并重跑验证 | 生成脚本漏 `(WS / "h2-007").mkdir(...)`；已补上 |
| 2026-12-15 | - | - | - | 框架对照的 token/耗时与裸实现不是严格受控（system prompt、消息封装、token 统计口径不同）；LangChain ReAct/AutoGen ReAct 通过 b1-007，LangChain Plan 仍 b1-005 plan_parse_error | 框架适配差异；README 已标注为非受控探索，需面试/报告中说明 |
| 2026-12-15 | 全部 | extra x1-* / x2-* / x3-* | 扩题到 72 条 | 新增 24 条 extra 任务并跑完 72 条 × 3 范式：CoT 失败 48/72、ReAct 10/72、Plan 19/72；extra 本身 CoT 7/24、ReAct 19/24、Plan 15/24；Plan 失败含 4 个 plan_parse_error 与 5 个 wrong_answer；新增 4 条尾随零格式差异 | 扩题增加了正类但不能造必败题；ReAct/Plan 后期检查点正类仍少，迁移结论仍未定 |
| 2026-12-15 | react / plan | x2-001,x2-003,x2-005,x2-008 | 判分敏感性 | 数值归一化后 72 条版 ReAct 40→46、Plan 31→37（翻 6 条尾随零：h2-003、h2-008、x2-001、x2-003、x2-005、x2-008），CoT 不变（24→24） | 主结果仍用严格 exact；旧 48 条敏感性归档在 `reports/grade_sensitivity_48.json` |
| 2026-12-15 | - | - | - | README 的 72 条同范式在线表第一次 edit 替换失败（旧字符串不匹配），改用脚本按表头定位替换成功 | 后续修改长 Markdown 表时优先读当前行再小步替换 |
| 2026-12-15 | react / plan | h2-003,h2-008,x2-001,x2-003,x2-005,x2-008 | 格式错误 | 6 条 exact 尾随零回答在数值归一化下翻转；旧 48 条版是 2 条（h2-003、h2-008），扩题后增至 6 条 | 保留严格判分并单独报告敏感性 |
| 2026-12-15 | 全部 | extra2 y1-* / y2-* / y3-* | 扩题到 104 条 | 新增 32 条 extra2 任务并跑完 104 条×3 范式：CoT 35/104（0.337）、ReAct 92/104（0.885）、Plan 82/104（0.788）；extra2 单独 CoT 11/32、ReAct 30/32、Plan 29/32。失败正类 CoT 69/104、ReAct 12/104、Plan 22/104，相较 72 条只新增 ReAct +2、Plan +3 | 简单题扩样本的边际收益下降；按用户 m01716 应停止继续堆量并检查更换更针对失败模式的路径 |
| 2026-12-15 | react / plan | y2-001,y2-011 | 判分敏感性 | extra2 新增 2 条尾随零格式差异：ReAct/Plan 答 81.0/25.0，期望 81.00/25.00；104 条敏感性检查 74 exact 任务中 CoT 35→35（0 翻）、ReAct 62→70（8 翻）、Plan 52→60（8 翻） | 严格 exact 保留并单独报告；旧 72 条敏感性归档 `reports/grade_sensitivity_72.json` |
| 2026-12-15 | 全部 | extra2 y1-* / y2-* / y3-* | 简单扩题边际收益下降 | 72→104 条只新增 ReAct 失败 +2（10→12）、Plan +3（19→22）；新增 32 条多为容易题，ReAct/Plan 基本全过 | 按用户 m01716 停止继续堆题，改走受控独立重复采样协议（temperature=0.7） |
| 2026-12-15 | 全部 | all_tasks_v3 104 条 | 受控重复采样完成 | 104 条 × 3 范式 × 2 repeats（temperature=0.7）共 624 runs：CoT 失败 135/208、ReAct 22/208、Plan 42/208；`reports/phase2_results_repeat_t07.json` | 前半段串行 job 被手动停止（避免重复跑）后按未完成组合拆 4 个并行 job 补齐；只保留 temperature≈0.7 的唯一组合 |
| 2026-12-15 | 全部 | 跨范式 6 方向 | 迁移结论 | 重复采样 k1 跨范式：除 CoT→Plan logistic AUROC 0.703 外，其余方向 logistic/MLP 约 0.30–0.61，方向/模型/检查点无一致优势；k2 后仅 ReAct↔Plan 约 0.43–0.50 | 报告为“当前任务分布、模型、提示与预算下不支持稳定跨范式迁移”的不可行/不支持证据；不宣称原创，也不声称绝对不可能 |
| 2026-12-15 | 全部 | 判分敏感性（重复采样） | 格式伪影 | `reports/grade_sensitivity_repeat_t07.json`：每范式 148 个 exact run；CoT 73→73（0 翻）、ReAct 126→142（16 翻）、Plan 109→125（16 翻），共 32 条尾随零翻转 | 主结果仍用严格 exact；敏感性单独报告；不通过放宽判分改变标签 |
| 2026-12-15 | 全部 | 样本独立性限制 | 方法限制 | temperature=0.7 的 2 repeats 共享任务/提示/模型且无固定 seed，不是完全独立随机样本；单模型单 endpoint；未做显著性检验 | README/docs 明确标注为探索性证据，不做强因果/泛化声明 |
| 2026-12-15 | cot/react/plan | all_tasks_v3 | 核心创新标签口径 | 严格 exact → 数值归一化翻转 32 条：CoT 0/208（失败 135→135），ReAct 16/208（22→6），Plan 16/208（42→26）；归一化后 ReAct 仅 6 个失败正类 | 主标签改为归一化并保留 `label_strict` 双轨；在报告中显式说明标签口径强影响结论 |
| 2026-12-15 | 全部 | 跨范式迁移核心审计 | 迁移结论不显著 | 6 方向 k1 zero-shot 仅 CoT→Plan（F0/F1 logistic AUPRC lift .695/.672，p=.005，Holm=.428）与 ReAct→Plan（F0 .632，但 F1 -.007）达到点估计条件，共 2/6；Holm 校正后无一显著 | 按预注册阈值判“证据不足、偏向不支持稳定跨范式迁移”；不宣称可行或绝对不可能 |
| 2026-12-15 | cot/react/plan | 目标侧 Platt 校准（E3） | 校准无统一改善 | CoT→Plan logistic F1 AUPRC lift .672→.452、recall .769→.615；ReAct→Plan F0 .632→.724 但 F1 .016；其余方向仍接近随机/负 | 报告校准未救回迁移；后续可试其他校准/域适应但不得静默换题 |
| 2026-12-15 | 全部 | 在线检查点与提前量 | 早期预警受限 | 归一化后 ReAct k2 仅 3 正类、k3+ 为 0；Plan k2–k6 正类 5/5/5/3 且 lift 低；决策诊断平均提前步数 0–1（CoT 单步、Plan 失败多首步） | 报告标注为限制；后续需更早/更可分任务或序列表征，当前不夸大“早期”价值 |
| 2026-12-15 | 全部 | 方法/外部效度 | 单模型单 endpoint、半重复非完全独立、OOF 阈值诊断 | 6 方向任务留出、F0/F1 对照、bootstrap/Holm 已做；仍未解决多模型复现、prompt/harness 消融；决策阈值为 OOF 诊断性选择 | 结果文件与报告中明确列为限制；不宣称首次/原创/因果 |
