# CLAUDE.zh.md

本文件为 Claude Code (claude.ai/code) 在此代码库中工作时提供指导。

## ValueCell 概述

ValueCell 是一个社区驱动的多代理金融应用平台，旨在构建世界上最大的去中心化金融代理社区。它提供一组投资代理，帮助用户进行股票选择、研究、跟踪和交易。系统将敏感信息存储在本地设备上以确保安全。

## 架构

### 技术栈
- **后端**: Python 3.12+, FastAPI, SQLAlchemy, agno SDK, 各种金融数据库 (yfinance, akshare, baostock)
- **前端**: React 19, TypeScript, Tailwind CSS, Radix UI, Zustand, TanStack Query
- **桌面应用**: Tauri (基于 Rust)
- **AI/ML**: 多种 LLM 提供商 (兼容 OpenAI, Google, DeepSeek, Azure 等)

### 核心组件
- `valuecell/agents/`: 金融智能代理 (研究代理、新闻代理、策略代理、网格交易代理)
- `valuecell/core/`: 核心框架 (代理系统、超级代理、对话管理、事件系统、任务管理)
- `valuecell/server/`: 服务器组件 (API 路由、数据库模型、业务逻辑服务)
- `src/`: 前端 React 组件和服务

### 代理系统架构
- 基于 A2A (Agent-to-Agent) 协议使用 a2a-sdk
- BaseAgent 作为所有代理的基础
- 代理装饰器提供服务器功能
- 支持多种金融数据源和交易平台

## 开发命令

### 启动应用程序
```bash
# Linux/MacOS
bash start.sh

# Windows (PowerShell)
.\start.ps1
```

### 前端开发
```bash
cd frontend
bun install                    # 安装依赖
bun run dev                   # 启动开发服务器
bun run build                 # 构建生产版本
bun run lint                  # 代码检查
bun run lint:fix              # 修复检查问题
bun run format                # 格式化代码
bun run format:fix            # 修复格式问题
```

### 后端开发
```bash
cd python
uv sync                      # 安装/更新依赖
uv run python -m valuecell.server.main  # 运行后端服务器
```

### 测试
```bash
cd python
uv run pytest               # 运行测试
uv run pytest -v            # 详细测试输出
```

### 代码检查和格式化 (Python)
```bash
cd python
uv run ruff check .         # 检查代码问题
uv run ruff check --fix .   # 自动修复代码问题
```

### 访问应用程序
- **Web UI**: http://localhost:1420
- **API**: http://localhost:1420/api/

## 关键目录和文件

### 后端结构
- `valuecell/agents/`: 金融代理实现
- `valuecell/core/`: 核心框架组件
- `valuecell/server/`: API、数据库模型和服务
- `python/configs/providers/`: LLM 提供商配置

### 前端结构
- `src/components/`: UI 组件
- `src/api/`: API 客户端和服务调用
- `src/store/`: Zustand 状态管理
- `src/hooks/`: 自定义 React hooks
- `src/types/`: TypeScript 类型定义

### 配置
- 环境变量位于系统应用程序目录
- 提供商配置在 `python/configs/providers/`
- 前端配置在 `frontend/src/config/`

## 金融功能

### 支持的交易所
- Binance、OKX、Hyperliquid、Coinbase（合约交易）
- 多种加密货币和传统市场数据源
- 支持多种交易策略

### 数据源
- Yahoo Finance、AKShare、BaoStock（免费数据）
- 通过 EDGAR 系统获取的 SEC 文件
- 官方交易所 API

## 安全注意事项
- 敏感信息存储在本地设备上
- API 密钥在本地安全存储
- 本地优先架构确保数据隐私
- 建议定期轮换 API 密钥

## 国际化
- 多语言支持（英语、中文、日语）
- 市场特定本地化
- 本地化的金融术语