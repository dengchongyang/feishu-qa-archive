# Feishu QA Archive

从飞书群聊中提取、归档问答对的独立工具库。可单独使用，也可集成到任意飞书机器人或 Agent 桥接项目中。

## 能做什么

1. **群历史 FAQ 提取**：拉取指定天数内的群消息，启发式配对「问题 → 下一条回复」，输出 Markdown 草稿。
2. **实时问答归档**：将机器人对话写入 `qa_archive.jsonl`，便于后续导入知识库或训练数据。
3. **相似问聚类**：对 JSONL 中的用户提问做编辑距离聚类，生成 `similar_questions.md` 供人工校对。

## 适用场景

- 客服/技术支持群：从历史聊天记录批量整理 FAQ
- 飞书机器人项目：在 Agent 任务完成后自动归档问答对
- 知识库建设：导出结构化问答，再人工筛选入库

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入 FEISHU_APP_ID / FEISHU_APP_SECRET
```

### 3. 导出群历史 FAQ（机器人已在群内）

```bash
set PYTHONPATH=.
python scripts/export_group_faq_history.py --chat-id oc_xxxxxxxx --days 365
```

输出示例：`output/conversation_log/<群名>_FAQ_History.md`

### 4. 用户身份导出（机器人不在群内）

需安装 [lark-cli](https://open.feishu.cn) 并完成 `lark-cli auth login`：

```bash
python scripts/export_group_faq_lark_user.py --chat-id oc_xxxxxxxx --days 365
```

### 5. 相似问合并

```bash
# 先在 .env 中设置 SIMILAR_QA_MERGE_ENABLED=true，或直接运行：
python scripts/merge_similar_questions.py
```

## 作为库集成

```python
from qa_archive import (
    append_qa_record,
    schedule_qa_archive,
    export_faq_markdown_for_chat,
    run_group_history_backfill,
)

# 直接写入一条问答
append_qa_record(
    channel="技术支持群",
    user_query="怎么重置密码？",
    bot_response="请在设置页点击「忘记密码」...",
)

# Agent 任务完成后延迟归档（可选传入 status JSON）
schedule_qa_archive(
    channel="技术支持群",
    user_query="怎么重置密码？",
    message_id="om_xxx",
    agent_id="agent_xxx",
    status_data={"summary": "..."},
    terminal_label="COMPLETED",
)

# 机器人入群时自动回溯（需提供 notify 回调发消息）
run_group_history_backfill(
    chat_id="oc_xxx",
    notify=lambda chat_id, text: send_feishu_message(chat_id, text),
)
```

## 飞书权限

| 权限 | 权限代码 | 说明 |
|------|----------|------|
| 获取群组中所有消息 | `im:message.group_msg` | 拉取群历史 |
| 获取与发送单聊、群组消息 | `im:message` | 可选，入群通知 |
| 获取通讯录基本信息 | `contact:contact.base:readonly` | 可选，解析用户名 |

## 目录结构

```text
feishu-qa-archive/
├── config/settings.py       # 环境变量配置
├── feishu/                  # 飞书 API 辅助（token、历史、解析）
├── network/                 # HTTP 客户端
├── qa_archive/              # 核心：归档、配对、相似问、回溯
├── scripts/                 # CLI 脚本
└── output/conversation_log/ # 默认输出（gitignore）
```

## 输出格式

### qa_archive.jsonl

每行一条 JSON：

```json
{
  "timestamp": "2026-06-03T10:00:00+08:00",
  "channel": "技术支持群",
  "user_query": "用户问题",
  "bot_response": "机器人回复",
  "feedback": "",
  "agent_id": "",
  "message_id": ""
}
```

### FAQ History Markdown

按「配对 N」列出问/答及发送者与时间，供人工筛选。

## 与原项目的关系

本仓库从 [feishu-cursor-robot](https://github.com/dengchongyang/cursor_robot) 中抽离问答归档相关能力，去除了 Cursor Agent 桥接、ComeIn 外部查询、文档 Wiki 同步等项目特有逻辑，便于在其他飞书场景中复用。

## License

MIT
