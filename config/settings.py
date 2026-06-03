"""应用配置：仅包含飞书凭证与问答归档相关项。"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 飞书应用凭证
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_bot_name: str = ""

    # Slack Bot 凭证（xoxb- 开头）
    slack_bot_token: str = ""
    slack_bot_user_id: str = ""  # 可选，不填则 auth.test 自动获取
    slack_monitored_channel_ids: str = ""  # 逗号分隔；空表示所有频道

    # 输出目录（相对项目根目录或绝对路径）
    output_root: str = "output"

    # 群历史 FAQ 提取
    group_history_days: int = 180
    group_history_max_messages: int = 10000
    monitored_chat_ids: str = ""  # 逗号分隔；空表示所有群

    # 对话归档（JSONL）
    qa_archive_enabled: bool = True
    qa_archive_delay_seconds: float = 10.0

    # 相似问合并
    similar_qa_merge_enabled: bool = False
    similar_qa_merge_interval_seconds: int = 86400
    similar_qa_edit_distance_threshold: int = 8

    # 历史消息解析
    history_resolve_remote_names: bool = False
    history_resolve_quotes: bool = False

    # HTTP
    http_retry_attempts: int = 3
    http_retry_backoff_seconds: float = 1.0
    http_trust_env: bool = False

    timezone: str = "Asia/Shanghai"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


settings = Settings()
