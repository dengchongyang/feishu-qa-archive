# Chat QA Archive

从 **飞书** 与 **Slack** 群聊中提取、归档问答对的独立工具库。可单独使用，也可集成到任意机器人或 Agent 桥接项目中。

## 能做什么

1. **群历史 FAQ 提取**：拉取指定天数内的频道/群消息，启发式配对「问题 → 下一条回复」，输出 Markdown 草稿。
2. **实时问答归档**：将机器人对话写入 `qa_archive.jsonl`，便于后续导入知识库或训练数据。
3. **相似问聚类**：对 JSONL 中的用户提问做编辑距离聚类，生成 `similar_questions.md` 供人工校对。

## 支持平台

| 平台 | 导出脚本 | 所需凭证 |
|------|----------|----------|
| 飞书 | `export_group_faq_history.py` | `FEISHU_APP_ID` + `FEISHU_APP_SECRET` |
| 飞书（用户身份） | `export_group_faq_lark_user.py` | 本机 `lark-cli auth login` |
| Slack | `export_slack_channel_faq_history.py` | `SLACK_BOT_TOKEN`（Bot 已加入频道） |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 按使用的平台填入对应凭证
```

### 3. 飞书：导出群历史 FAQ

```bash
set PYTHONPATH=.
python scripts/export_group_faq_history.py --chat-id oc_xxxxxxxx --days 365
```

### 4. Slack：导出频道历史 FAQ

1. 在 [Slack API](https://api.slack.com/apps) 创建 App，添加 Bot Token Scopes：
   - `channels:history`、`groups:history`（私有频道）
   - `channels:read`、`groups:read`
   - `users:read`（可选，解析用户名）
2. 将 Bot 安装到 Workspace，并 **邀请 Bot 加入目标频道**（`/invite @YourBot`）
3. 复制 **Bot User OAuth Token**（`xoxb-...`）到 `.env` 的 `SLACK_BOT_TOKEN`
4. 在 Slack 中右键频道 → 查看频道详情，复制 Channel ID（或以 `C` 开头的 ID）

```bash
set PYTHONPATH=.
python scripts/export_slack_channel_faq_history.py --channel-id C01234567 --days 365
```

输出示例：`output/conversation_log/Slack_#general_FAQ_History.md`

### 5. 相似问合并

```bash
python scripts/merge_similar_questions.py
```

## 作为库集成

### 飞书

```python
from qa_archive import export_faq_markdown_for_chat, run_group_history_backfill

out = export_faq_markdown_for_chat("oc_xxx", days=180)
```

### Slack

```python
from qa_archive import export_faq_markdown_for_channel, run_slack_channel_backfill

out = export_faq_markdown_for_channel("C01234567", days=180)

# Bot 被邀请进频道后自动回溯（需提供 notify 回调）
run_slack_channel_backfill(
    "C01234567",
    notify=lambda channel_id, text: post_slack_message(channel_id, text),
)
```

### 通用归档

```python
from qa_archive import append_qa_record, schedule_qa_archive

append_qa_record(
    source="slack",
    channel="#support",
    user_query="How do I reset password?",
    bot_response="Go to Settings → ...",
)
```

## 飞书权限

| 权限 | 权限代码 | 说明 |
|------|----------|------|
| 获取群组中所有消息 | `im:message.group_msg` | 拉取群历史 |
| 获取与发送单聊、群组消息 | `im:message` | 可选，入群通知 |
| 获取通讯录基本信息 | `contact:contact.base:readonly` | 可选，解析用户名 |

## Slack Bot Scopes

| Scope | 说明 |
|-------|------|
| `channels:history` | 公开频道历史 |
| `groups:history` | 私有频道历史 |
| `channels:read` / `groups:read` | 频道名称 |
| `users:read` | 用户名（可选） |

## 目录结构

```text
├── config/settings.py
├── feishu/                  # 飞书 API
├── slack/                   # Slack Web API
├── network/
├── qa_archive/              # 归档、配对、相似问
├── scripts/
└── output/conversation_log/
```

## 输出格式

### qa_archive.jsonl

```json
{
  "timestamp": "2026-06-03T10:00:00+08:00",
  "source": "slack",
  "channel": "#support",
  "user_query": "用户问题",
  "bot_response": "机器人回复",
  "feedback": "",
  "agent_id": "",
  "message_id": ""
}
```

## 与原项目的关系

本仓库从 [feishu-cursor-robot](https://github.com/dengchongyang/cursor_robot) 抽离问答归档能力，并扩展 Slack 支持，便于在多 IM 平台复用。

## License

MIT
