# 本地服务配置：环境变量优先，其次此处默认值
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "pigai.db"
UPLOAD_DIR = BASE_DIR / "uploads"
WEB_DIR = BASE_DIR.parent / "web"

# 模型 API Key（百炼 Token Plan 订阅套餐，sk-sp-/sk-spd- 开头）
# 安全约定：Key 不写入代码/仓库，只从环境变量读取。
# 设置方法（PowerShell 执行一次，永久生效，然后重开命令行窗口）：
#   setx DASHSCOPE_API_KEY "sk-spd-你的Key"
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
# Token Plan OpenAI 兼容端点（chat completions）
TOKEN_PLAN_CHAT_URL = os.getenv(
    "TOKEN_PLAN_CHAT_URL",
    "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/chat/completions",
)
# 判题用视觉模型（qwen4-max 圈错字最准；想省钱可换 qwen3.7-plus，但错字可能漏圈）
VLM_MODEL = os.getenv("VLM_MODEL", "qwen4-max")
VLM_BASE_URL = os.getenv("VLM_BASE_URL", TOKEN_PLAN_CHAT_URL)
# 文本类轻量模型（测试连通 / 学情总结可用）
TEXT_MODEL = os.getenv("TEXT_MODEL", "qwen3.8-flash")

# 服务监听
HOST = "0.0.0.0"  # 0.0.0.0 = 允许局域网内手机访问
PORT = int(os.getenv("PORT", "8000"))

# 批改并发（50 人 × 2 页 = 100 页，8 并发约 1~3 分钟）
VLM_CONCURRENCY = int(os.getenv("VLM_CONCURRENCY", "8"))
