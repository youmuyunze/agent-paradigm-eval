# 三种范式的实现规格

## 0. 公共接口（三个实现必须完全一致）

```python
def run(task: dict, tools: dict, llm) -> dict:
    """返回:
    {
      "success": bool,          # 由 eval/grade.py 判定
      "answer": str,
      "trace": [ {"type": "thought|action|observation|plan|answer",
                  "content": str, "tokens": int} ],
      "steps": int,
      "tokens_prompt": int,
      "tokens_completion": int,
      "wall_seconds": float,
      "failure_label": str      # 见第 4 节
    }
    """
```

- 三种范式**共用**同一套工具函数、同一个模型、同一个任务文本。
- 每次模型调用都把 `tokens_prompt/tokens_completion` 累加。
- `temperature=0`；`max_steps=12`；每条任务独立运行，不共享上下文。

## 1. CoT（单次思考，不调用工具）

- **循环**：一次模型调用。system prompt 要求"先逐步推理，最后一行写 `FINAL: <答案>`"。
- **工具**：不提供。
- **停止**：第一次返回 FINAL 即结束。
- **失败判据**：没有 FINAL → `format_error`；答案与期望不符 → `wrong_answer`。
- **记录**：完整 prompt 与输出。

## 2. ReAct（边想边做）

- **循环**：直到出现 `finish` 或到上限。
  1. 模型输出 `Thought:` + `Action: tool(args_json)`，或 `Action: finish(answer)`。
  2. 解析动作，调工具，把结果写进 `Observation:`。
  3. 把 Observation 追加进对话，进入下一轮。
- **工具**：全部可用。
- **停止**：finish、`max_steps`、token 预算耗尽。
- **失败判据**：
  - 解析不出 Action → `format_error`（把错误信息回喂模型，计入步数）；
  - 连续两次相同 tool+参数 → 记 `repeated_action`，允许继续但打标记；
  - 到达上限还没 finish → `max_steps`。
- **记录**：每一步的 thought / action / observation。

## 3. Plan-and-Execute（先清单后执行）

- **第一阶段 Planner**：一次模型调用，产出 JSON 步骤清单 `[{"id":1,"goal":"..."}]`；规划阶段不调工具。
- **第二阶段 Executor**：逐步执行。每一步可调工具；每步结束时输出 `STEP_DONE` 或 `finish(answer)`。
- **停止**：所有步骤完成并给出答案，或到上限。
- **v1 不做重规划**（保持范式纯粹；重规划作为后续对照臂再议）。
- **失败判据**：
  - 计划 JSON 解析失败 → `plan_parse_error`；
  - 某步执行失败且无法继续 → `plan_invalid`；
  - 到达上限 → `max_steps`。
- **记录**：plan 原文 + 每步执行记录；token 分 planner / executor 记。

## 4. failure_label 枚举

| 标签 | 含义 |
|---|---|
| success | 判分通过 |
| wrong_answer | 给出了答案，但判分不通过 |
| format_error | 动作/格式解析失败 |
| repeated_action | 出现重复动作（标记，可与其他标签并存） |
| max_steps | 到步数上限仍没结束 |
| plan_parse_error | 计划 JSON 解析失败 |
| plan_invalid | 计划失效无法继续 |
| tool_error | 工具执行报错导致中断 |
| other | 占位 |

## 5. 公平性检查清单

- [ ] 三种范式用同一个 system prompt 的任务描述部分
- [ ] 同一个模型、同一份工具集、同一个 `max_steps`
- [ ] 每类任务的判分脚本独立于范式
- [ ] 同一条任务重复跑 ≥2 次（预算允许时）
- [ ] 记录每次 run 的耗时与 token
