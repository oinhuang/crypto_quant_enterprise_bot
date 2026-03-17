# crypto_quant_enterprise_bot

个人企业级半自动量化交易机器人，支持 **币安 + OKX**（未来可无缝切换任意 CCXT 交易所），采用 **7 层分层架构 + Streamlit 控制台**，完美兼容 **阿里云新加坡 VPS + Ubuntu 24.04**，达到生产级标准。

---

## 功能概览

- **交易所切换**：在 `config.yaml` 或 `.env` 中修改 `EXCHANGE_ID` 即可（binance / okx / bybit 等）
- **代理支持**：`.env` 中可填 SOCKS5/HTTP 代理（本地 VPN 备用）
- **半自动流程**：信号 → 风控 → **Telegram 审批**（`/approve` / `/reject` / `/panic`）
- **Streamlit 控制台**（默认 `http://localhost:8501`）：实时余额、仓位、信号、K 线图、一键切换交易所、紧急平仓、纸上/真实模式、日志查看
- **企业级**：审计日志、电路熔断器、VaR、1% 风险上限、IP 白名单提示、延迟监控

---

## Ubuntu 24.04 VPS 专属部署（阿里云新加坡）

本小节面向 **阿里云新加坡 VPS + Ubuntu 24.04**，从零到跑通的完整步骤。

### 1. 准备 VPS

- 系统：**Ubuntu 24.04 LTS**
- 区域：**新加坡**（推荐，与币安/OKX 延迟低）
- 安全组：放行 **22（SSH）、8501（Streamlit）、6379（仅内网可选）**

### 2. 五分钟部署命令

在 VPS 上依次执行（建议使用 root 或 sudo 用户）：

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装 Docker（官方推荐方式，兼容 Ubuntu 24.04）
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a644 /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "${VERSION_CODENAME:-$VERSION}") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# 验证 Docker 与 Compose v2
docker --version
docker compose version

# 克隆项目（请替换为你的仓库地址）
git clone https://github.com/your-username/crypto_quant_enterprise_bot.git
cd crypto_quant_enterprise_bot

# 复制环境变量并编辑
cp .env.example .env
nano .env   # 填写 API Key、Telegram Token、EXCHANGE_ID 等

# 一键启动（后台运行）
docker compose up -d --build
```

### 3. 通过浏览器访问控制台（新加坡 VPS 直连）

- 在本地浏览器打开：`http://<你的VPS公网IP>:8501`
- 若已绑定域名并配置 Nginx 反向代理，可访问：`https://你的域名`

**注意**：生产环境建议用 Nginx + HTTPS，并限制 8501 仅内网或 VPN 访问，再通过反向代理暴露。

### 4. 阿里云镜像加速（可选）

若拉取 Docker 镜像较慢，可配置阿里云容器镜像加速（在阿里云控制台「容器镜像服务」获取加速器地址，并配置 `/etc/docker/daemon.json`）。

---

## .env.example 填写指南

1. 复制为 `.env`：`cp .env.example .env`
2. **EXCHANGE_ID**：填 `binance` 或 `okx`（与所用交易所一致）
3. **BINANCE_API_KEY / BINANCE_API_SECRET**：使用币安时在币安后台创建 API Key
4. **OKX_API_KEY / OKX_API_SECRET / OKX_PASSPHRASE**：使用 OKX 时在 OKX 后台创建
5. **TELEGRAM_TOKEN**：由 @BotFather 创建机器人后获得
6. **TELEGRAM_ALLOWED_IDS**：你的 Telegram 用户 ID（可用 @userinfobot 查询），多个用逗号分隔
7. **PROXY_URL**：可选，如 `socks5://127.0.0.1:1080` 或留空直连
8. **PAPER_MODE**：`true` 纸上交易，`false` 真实交易

---

## IP 白名单设置

- **币安**：后台 API 管理 → 编辑 API → 限制访问 IP，填入 VPS 公网 IP
- **OKX**：API 管理 → 对应 API 设置 IP 白名单，填入 VPS 公网 IP

使用新加坡 VPS 时，建议只允许该 VPS 的 IP，降低密钥泄露风险。

---

## 安全注意事项

- **所有 Key 永不硬编码**：仅通过 `.env` 注入，且 `.env` 不要提交到 Git（已在 .gitignore 中）
- **IP 白名单**：交易所与 Telegram 建议限制 IP/用户
- **纸上模式**：首次部署建议 `PAPER_MODE=true`，确认流程无误再切真实
- **Kill Switch**：控制台提供紧急平仓；Telegram 支持 `/panic` 一键平仓
- **审计与监控**：所有关键操作写审计日志；Prometheus 指标可接告警

---

## 运行策略循环（信号→风控→Telegram 审批→执行）

Docker 默认只启动 Streamlit 控制台。若需运行完整半自动流程（拉取 K 线、产生信号、等待 Telegram `/approve` 后下单），可在宿主机或另一容器内执行：

```bash
docker compose run --rm app python main.py
```

或本地：`python main.py`（需已配置 .env 与 Redis）。

---

## 项目结构

```
crypto_quant_enterprise_bot/
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── README.md
├── config.yaml
├── main.py
├── src/
│   ├── exchange_wrapper.py   # 动态多交易所 + proxy
│   ├── data_layer.py
│   ├── strategy_layer.py
│   ├── risk_layer.py
│   ├── execution_layer.py   # Telegram 半自动审批
│   ├── persistence_layer.py
│   ├── monitoring_layer.py
│   └── console/             # Streamlit 控制台
├── tests/
└── requirements.txt
```

---

## 本地开发（非 Docker）

```bash
python -m venv .venv
.venv/Scripts/activate   # Windows
# source .venv/bin/activate  # Linux/macOS
pip install -r requirements.txt
cp .env.example .env && 编辑 .env
# 需本地 Redis：docker run -d -p 6379:6379 redis:7-alpine
streamlit run src/console/app.py --server.port 8501
```

---

## 技术栈

- Python 3.12、ccxt/ccxt pro、asyncio、pandas-ta、SQLAlchemy、Redis、aiogram 3.x、Streamlit、prometheus-client、tenacity
- Docker + Docker Compose v2，针对 Ubuntu 24.04 优化

---

**Ubuntu 24.04 新加坡 VPS 优化版项目已就绪。请 `git push` 后在 VPS 上重新 `git clone` 并按上述步骤部署。**
