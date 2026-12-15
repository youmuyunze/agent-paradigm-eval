# 任务集

## 格式

`tasks/tasks.jsonl`，每行一条 JSON：

```json
{"id":"b1-001","bucket":"no_tool","prompt":"...","grader":"exact","expected":"42","max_steps":12}
{"id":"b3-001","bucket":"code_fix","prompt":"修复 test_add.py 的失败","repo":"tasks/workspace/b3-001","grader":"pytest","expected":"all tests pass","max_steps":12}
```

| 字段 | 说明 |
|---|---|
| `id` | `b<桶>-<三位序号>` |
| `bucket` | `no_tool` / `one_lookup` / `code_fix` |
| `prompt` | 给模型的题面，三种范式共用同一份 |
| `grader` | `exact` / `script` / `pytest` |
| `expected` | exact 时的期望值，或说明文字 |
| `repo` | code_fix 的工作目录（每次 run 复制到临时目录，跑完不污染） |
| `max_steps` | 默认 12 |

## 三桶（共 20 条）

| 桶 | 数量 | 说明 | 预期占优 |
|---|---|---|---|
| `no_tool` | ~7 | 信息全在题面 | CoT |
| `one_lookup` | ~7 | 查本地文件/数据 1–2 步 | ReAct |
| `code_fix` | ~6 | 小 Python 仓库 + 失败测试 | Plan-and-Execute |

## 判分规则

- `exact`：去首尾空白、忽略大小写后比较。
- `script`：`python tasks/graders/<id>.py <answer>`，退出码 0 为成功。
- `pytest`：复制 `repo` 到临时目录，跑 `pytest`，全绿为成功。
- 任一判分不通过 → `success=false`。

## 原则

- 每题必须有唯一可自动判定的结果，不依赖模型自评。
- 三种范式看同一份题面、跑同一份判分。
- 难度控制在零基础本科生两周内能做完 20 条。

## 当前进度

- 基础任务集 `tasks/tasks.jsonl`：20 条，`no_tool` 7 条（b1-001..b1-007）、`one_lookup` 7 条（b2-001..b2-007）、`code_fix` 6 条（b3-001..b3-006）；对应夹具在 `tasks/workspace/<id>/`。
- 扩展 hard 任务集 `tasks/hard_tasks.jsonl`：28 条（2026-12-15 由 `scripts/build_hard_tasks.py` 生成），`no_tool` 12 条（h1-001..h1-012）、`one_lookup` 8 条（h2-001..h2-008）、`code_fix` 8 条（h3-001..h3-008）；夹具在 `tasks/workspace/<id>/`。目的：为 Phase 2 提供更多失败样本。
- 合并任务集 `tasks/all_tasks.jsonl`：48 条 = 基础 20 + hard 28（no_tool 19 / one_lookup 15 / code_fix 14）。
- 扩展 extra 任务集 `tasks/extra_tasks.jsonl`：24 条（2026-12-15 由 `scripts/build_extra_tasks.py` 生成），`no_tool` 8 条（x1-001..x1-008）、`one_lookup` 8 条（x2-001..x2-008）、`code_fix` 8 条（x3-001..x3-008）；夹具在 `tasks/workspace/<id>/`。目的：进一步增加 ReAct / Plan 的失败正类（不造必败题）。
- 合并扩展集 `tasks/all_tasks_expanded.jsonl`：72 条 = 基础 20 + hard 28 + extra 24（no_tool 27 / one_lookup 23 / code_fix 22）。
- 扩展 extra2 任务集 `tasks/extra2_tasks.jsonl`：32 条（2026-12-15 由 `scripts/build_extra2_tasks.py` 生成），`no_tool` 12 条（y1-001..y1-012）、`one_lookup` 12 条（y2-001..y2-012）、`code_fix` 8 条（y3-001..y3-008）；夹具在 `tasks/workspace/<id>/`。目的：继续增加 ReAct / Plan 失败正类（不造必败题）；实测只新增 ReAct +2、Plan +3 失败正类。
- 合并扩展集 `tasks/all_tasks_v3.jsonl`：104 条 = 基础 20 + hard 28 + extra 24 + extra2 32（no_tool 39 / one_lookup 35 / code_fix 30）。
- 所有 `code_fix` 夹具初始 pytest 均失败；修复后应全绿。
