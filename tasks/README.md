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

已写完 20 条任务：`no_tool` 7 条（b1-001..b1-007）、`one_lookup` 7 条（b2-001..b2-007）、`code_fix` 6 条（b3-001..b3-006）；对应夹具在 `tasks/workspace/<id>/`。
