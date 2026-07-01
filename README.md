# Investing Dashboard

本项目是一个本地个人交易复盘与研究 Dashboard，使用 Python、Streamlit、DuckDB、Pandas 和 Plotly。项目不连接券商 API；交易、持仓、净值、研究资料和雪球日报都以本地文件和本地 DuckDB 为核心。

## Git 同步原则

GitHub 只同步代码、页面、测试、脚本和示例配置。

不要提交这些本机数据：

- 真实 DuckDB 数据库
- DuckDB WAL 文件
- 券商导出的 CSV / Excel
- 原始 PDF 研报
- 公司研究原文资料
- Snowball state.json
- `.env` 和 `.streamlit/secrets.toml`

这些内容已通过 `.gitignore` 排除。跨机器迁移真实数据时，请使用数据库备份或迁移包。

## 页面结构

- `00 总览 Dashboard`
- `01 数据中心`
- `02 盘前计划`
- `03 交易工作台`
- `04 组合与风控`
- `05 研究中台`
- `06 报告中心`
- `07 实验室`
- `08 系统设置`

详细研究页仍保留：

- `14 公司研究`
- `15 研究资料导入`
- `16 雪球关注日报`

## Mac 首次安装

```bash
git clone <your-github-repo-url>
cd Investing
./scripts/setup_mac.sh
./scripts/run_mac.sh
```

`run_mac.sh` 会在未设置 `TRADE_REVIEW_DB_PATH` 时使用：

```text
data/db/trade_review.duckdb
```

如需本机自定义路径：

```bash
cp .env.example .env
export TRADE_REVIEW_DB_PATH="$PWD/data/db/trade_review.duckdb"
./scripts/run_mac.sh
```

## Windows 首次安装

在 PowerShell 中运行：

```powershell
git clone <your-github-repo-url>
cd Investing
.\scripts\setup_windows.ps1
.\scripts\run_windows.ps1
```

`run_windows.ps1` 会在未设置 `TRADE_REVIEW_DB_PATH` 时使用：

```text
data\db\trade_review.duckdb
```

如需本机自定义路径：

```powershell
Copy-Item .env.example .env
$env:TRADE_REVIEW_DB_PATH = "$PWD\data\db\trade_review.duckdb"
.\scripts\run_windows.ps1
```

## 日常 Git 流程

在 Mac 或 Windows 上拉取代码：

```bash
git pull
```

提交代码变更：

```bash
git status
git add app.py pages src scripts README.md .gitignore .env.example data/README.md data/.gitkeep
git commit -m "Update Investing Dashboard"
git push
```

不要 `git add data/`。真实数据库、备份、研究原文和导出文件都应留在本机。

## 为什么数据库不直接提交

DuckDB 是单文件数据库，但它仍是运行时数据：

- 可能包含真实交易、资金、持仓和研究内容。
- Streamlit 正在运行时可能存在 WAL/lock 状态。
- Mac 与 Windows 同时修改同一个二进制数据库文件，Git 很难合并。
- 数据库体积会快速增大。

推荐方式：

- 代码用 GitHub 同步。
- 数据用备份文件或迁移包同步。

## 备份数据库

命令行备份：

```bash
python3 scripts/backup_db.py
```

Windows：

```powershell
.\.venv\Scripts\python.exe scripts\backup_db.py
```

备份会写入：

```text
data/backups/
```

也可以在 Dashboard 的 `08 系统设置` 页面点击“备份数据库”。

## 生成迁移包

命令行：

```bash
python3 scripts/create_migration_bundle.py
```

或在 `08 系统设置` 点击“生成迁移包”，然后下载 zip。

迁移包包含：

- checkpoint 后的 DuckDB 副本
- `manifest.json`
- `table_counts.json`
- `requirements.txt`
- `.env.example`
- `config/*.example.*` 如存在

迁移包不包含：

- `.env`
- `.streamlit/secrets.toml`
- Chrome cookie
- Snowball `state.json`
- 原始 PDF 研报
- `data/research/companies/` 原文资料
- `data/research/snowball/` 原文日报

## 在 Windows 恢复迁移包

先 clone 代码并完成 Windows setup：

```powershell
git clone <your-github-repo-url>
cd Investing
.\scripts\setup_windows.ps1
```

然后恢复迁移包：

```powershell
.\.venv\Scripts\python.exe scripts\restore_migration_bundle.py C:\path\to\trade_review_migration_YYYYMMDD_HHMMSS.zip
```

如需指定数据库位置：

```powershell
.\.venv\Scripts\python.exe scripts\restore_migration_bundle.py C:\path\to\bundle.zip --target-db-path .\data\db\trade_review.duckdb
```

恢复时如果目标数据库已存在，会先备份到 `data/backups/`。

## Snowball-Follow-Skill

Snowball-Follow-Skill 不随本项目自动迁移。Windows 主力工作机需要单独配置：

- Chrome 登录态
- `~/.snowball-follow/config.json`
- `~/.snowball-follow/state.json`
- Codex skill 环境

Dashboard 的 `16 雪球关注日报` 只负责导入和标注 Markdown，不运行 Chrome、不运行抓取器。

## 环境变量

可复制 `.env.example` 为 `.env`，但 `.env` 不提交。

常用变量：

```text
TRADE_REVIEW_DB_PATH=
TRADE_REVIEW_DATA_DIR=
OPENAI_API_KEY=
SNOWBALL_CONFIG_PATH=
SNOWBALL_STATE_PATH=
```

当前阶段 Dashboard 不调用 OpenAI API；`OPENAI_API_KEY` 仅作为后续扩展预留。
