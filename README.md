# 作业批改助手（本地部署 · 小学语文 · 老师端）

基于大模型的小学语文作业预批工作台，**零部署成本**：老师电脑用 conda 跑一个 Python 服务，手机浏览器连同一 WiFi 打开内网网址即可使用。作业照片全部保存在本机，只有判题图片发送给云端模型 API（按量付费）。

流程：建模板（答案/批改要求/参考图）→ 拍照分拣（选学生→连拍）→ AI 逐题判定（对/错/半对/待确认 + 字级定位）→ 老师复核改判 / 中途追加批改要求 → 班级统计。

当前为 **P1 项目骨架**：完整链路已就位（判题核心 + 复核台 + 追加规则重批），部分留 TODO。

## 目录结构

```
作业批改助手/
├── docs/
│   ├── 方案.md              产品与技术方案（v4 定稿 · 本地部署版）
│   ├── 数据模型.md          SQLite 六张表 + REST API 约定
│   ├── 判题Prompt模板.md    判题提示词（系统/用户/few-shot/容错）
│   └── 架构与流程.drawio    系统架构图 + 批改流程图（draw.io 可编辑）
├── server/                  本地 Python 服务（FastAPI + SQLite + OpenCV）
│   ├── app.py               入口（API + 静态托管，启动时打印手机访问地址）
│   ├── config.py            端口 / API Key / 路径配置
│   ├── db.py                SQLite 初始化与查询助手
│   ├── routers/             classes / templates / batches / grading / review
│   ├── services/
│   │   ├── grader.py        判题核心：Prompt → Qwen-VL → JSON 容错解析
│   │   ├── preprocess.py    OpenCV 预处理（TODO P1/P2）
│   │   └── stats.py         统计聚合（高频错别字 TODO P2）
│   ├── uploads/             作业照片 / 参考图（不提交版本库）
│   ├── requirements.txt / environment.yml
├── web/                     手机浏览器 H5（Vue3 CDN 单页，无构建）
│   ├── index.html
│   ├── css/app.css
│   └── js/ api.js（后端调用封装 + 图片压缩）、app.js（5 个视图）
└── run.bat                  一键启动（Windows）
```

## 快速开始（Windows）

1. **安装 Anaconda/Miniconda**（已装可跳过），并确保 `conda` 在 PATH 中。
2. **模型 Key（不在仓库中，安全）**：首次使用前，在 PowerShell 执行一次（Key 存到系统环境变量，不会进 Git 仓库）：
   ```
   setx DASHSCOPE_API_KEY "sk-spd-你的TokenPlan专属Key"
   ```
   然后**重开命令行窗口**，再启动 run.bat。Key 是百炼 Token Plan 订阅套餐的专属 Key（sk-sp- 开头），判题走 token-plan 专属端点，消耗套餐 Credits。若没有 Key，去 [千问AI平台](https://platform.qianwenai.com) 订阅 Token Plan 获取；也可改用按量付费 Key（sk- 开头）并同步修改 `config.py` 中的 `TOKEN_PLAN_CHAT_URL`。
3. **双击 `run.bat`**：首次运行自动创建 conda 环境 `pigai` 并安装依赖；启动成功后终端会打印两个地址。
4. **先验证 Key**（可选但推荐，成本≈0）：另开一个终端运行
   ```
   conda run -n pigai python server\test_key.py
   ```
   或加 `--vision` 一并测试视觉判题链路（约几分钱）。
5. **手机访问**：手机与电脑连接**同一 WiFi**，浏览器打开终端显示的 `http://<电脑IP>:8000`。
6. **防火墙放行**（仅当手机打不开时，管理员命令行执行一次）：
   ```
   netsh advfirewall firewall add rule name="Pigai8000" dir=in action=allow protocol=TCP localport=8000
   ```
7. 首次使用：工作台新建班级 → 添加花名册 → 新建模板 → 拍照批改。

## P1 范围与 TODO

- [x] 模板（文本答案 + 批改要求 + 参考图上传）
- [x] 拍照分拣（手机浏览器 capture 调相机，按学生归组）
- [x] AI 判题闭环（线程池 8 并发，进度轮询；置信度 <0.7 强制"待确认"）
- [x] 复核台（改判 + **中途追加批改要求自动重批**）
- [ ] 图像预处理（OpenCV 纠偏/去阴影/增强）
- [ ] 参考图配准定位（P2，复用题区坐标）
- [ ] 批改图 canvas 合成导出（批注数据已落库）
- [ ] 花名册批量导入、班级统计明细 + Excel 导出（P2）

## 关键决策备忘

- 判定输出：`correct / wrong / half / pending / subjective`，低置信度强制 pending（宁可不判，不可错判）。
- **不判笔顺**（静态照片无法反映），只提示老师确认。
- 成本：仅模型 API 按量付费（50 人班估算 50~200 元/月）；部署/存储/预处理全部本地零成本。
- 局限：手机需与电脑同一 WiFi；跨网访问后续可加 Tailscale 等免费组网（见 [docs/方案.md](docs/方案.md) §10）。
