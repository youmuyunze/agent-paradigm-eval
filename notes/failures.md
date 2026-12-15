# 失败记录

| 日期 | 范式 | 任务 id | 失败标签 | 现象 | 可能原因 |
|---|---|---|---|---|---|
| 2026-12-15 | cot | b2-001 | wrong_answer | CoT 不调用工具，读不到 sales.txt，回答错误 | 范式本身无工具（预期） |
| 2026-12-15 | cot | b3-001 | wrong_answer | CoT 无法修改代码，pytest 判分失败 | 范式本身无工具（预期） |
| 2026-12-15 | plan | b3-001 | success（steps=12） | 恰好用满 max_steps=12 才 finish，步数偏多 | executor 步骤冗余，M2 观察 |
| 2026-12-15 | - | - | - | 根目录 `pytest -q` 收集 `tasks/workspace/b3-001` 的故意失败夹具，出现 1 failed | 加 `pytest.ini` 设置 `testpaths = tests` |
