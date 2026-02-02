# 智能体代码分析文档

本文档详细介绍了 ValueCell 项目中所有智能体的代码结构、工作原理和实现细节。

## 目录

- [智能体概览](#智能体概览)
- [BaseAgent 抽象基类](#baseagent-抽象基类)
- [ResearchAgent 研究智能体](#researchagent-研究智能体)
- [NewsAgent 新闻智能体](#newsagent-新闻智能体)
- [策略智能体](#策略智能体)
  - [PromptBasedStrategyAgent](#promptbasedstrategyagent)
  - [GridStrategyAgent](#gridstrategyagent)
- [智能体公共基础设施](#智能体公共基础设施)
- [流式响应机制](#流式响应机制)

---

## 智能体概览

ValueCell 项目包含 4 个主要智能体，位于 `python/valuecell/agents/` 目录下：

| 智能体名称 | 路径 | 类型 | 功能描述 |
|-----------|------|------|----------|
| **ResearchAgent** | `research_agent/` | 研究型 | 金融数据分析与研究，使用 SEC filings、加密项目搜索等工具 |
| **NewsAgent** | `news_agent/` | 新闻型 | 新闻获取与分析，支持实时搜索、财经新闻、突发事件 |
| **PromptBasedStrategyAgent** | `prompt_strategy_agent/` | 策略型 | 基于 LLM 的策略编排器，将市场特征转换为交易指令 |
| **GridStrategyAgent** | `grid_agent/` | 策略型 | 网格交易策略代理，支持现货和衍生品网格交易 |

### 智能体文件结构

```
agents/
├── research_agent/
│   ├── __init__.py
│   ├── __main__.py          # 服务启动入口
│   ├── core.py              # 核心实现 (ResearchAgent类)
│   ├── knowledge.py         # 知识库配置
│   ├── prompts.py           # 提示词模板
│   ├── schemas.py           # 数据模式定义
│   ├── sources.py           # 数据源工具 (20KB+)
│   ├── vdb.py              # 向量数据库配置
│   └── tests/
│       └── test_fault_tolerance.py
│
├── news_agent/
│   ├── __init__.py
│   ├── __main__.py          # 服务启动入口
│   ├── core.py              # 核心实现 (NewsAgent类)
│   ├── prompts.py           # 提示词模板
│   └── tools.py             # 工具函数
│
├── prompt_strategy_agent/
│   ├── __init__.py
│   ├── __main__.py          # 服务启动入口
│   ├── core.py              # 核心实现 (PromptBasedStrategyAgent类)
│   └── templates/           # 策略模板
│       ├── aggressive.txt
│       ├── default.txt
│       └── insane.txt
│
├── grid_agent/
│   ├── __init__.py
│   └── grid_agent.py        # 核心实现 (GridStrategyAgent类)
│
└── common/
    └── trading/             # 交易智能体公共模块
        ├── base_agent.py    # BaseStrategyAgent 抽象基类
        ├── decision/        # 决策编排器 (GridComposer, LlmComposer)
        ├── features/        # 特征计算管道
        ├── execution/       # 交易执行接口
        ├── data/            # 数据源接口
        └── portfolio/       # 投资组合管理
```

---

## BaseAgent 抽象基类

### 文件位置

`python/valuecell/core/types.py` (第 449-496 行)

### 接口定义

`BaseAgent` 是所有智能体的抽象基类，定义了两个核心接口：

```python
class BaseAgent(ABC):
    """Abstract base class for all agents."""

    @abstractmethod
    async def stream(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[StreamResponse, None]:
        """
        Process user queries and return streaming responses (user-initiated)

        Args:
            query: User query content
            conversation_id: Conversation ID
            task_id: Task ID
            dependencies: Optional dependencies containing language, timezone, and other context

        Yields:
            StreamResponse: Stream response containing content and completion status
        """
        raise NotImplementedError

    async def notify(
        self,
        query: str,
        conversation_id: str,
        task_id: str,
        dependencies: Optional[Dict] = None,
    ) -> AsyncGenerator[NotifyResponse, None]:
        """
        Send proactive notifications to subscribed users (agent-initiated)

        Yields:
            NotifyResponse: Notification content and status
        """
        raise NotImplementedError
```

### 核心特点

| 方法 | 用途 | 是否必须实现 |
|------|------|-------------|
| `stream()` | 用户发起的查询处理，返回异步生成器流式响应 | 是 |
| `notify()` | 智能体主动推送通知（可选实现） | 否 |

### 流式响应类型

流式响应使用 `StreamResponse` 模型：

```python
class StreamResponse(BaseModel):
    """Response model for streaming agent responses."""
    content: Optional[str] = Field(None, description="消息内容")
    event: StreamResponseEvent | TaskStatusEvent | CommonResponseEvent = Field(...)
    metadata: Optional[dict] = Field(None, description="元数据")
```

### 事件类型枚举

```python
class StreamResponseEvent(str, Enum):
    MESSAGE_CHUNK = "message_chunk"           # 消息内容块
    TOOL_CALL_STARTED = "tool_call_started"   # 工具调用开始
    TOOL_CALL_COMPLETED = "tool_call_completed"  # 工具调用完成
    REASONING_STARTED = "reasoning_started"   # 推理开始
    REASONING = "reasoning"                   # 推理过程
    REASONING_COMPLETED = "reasoning_completed"  # 推理完成
```

---

## ResearchAgent 研究智能体

### 文件位置

- 核心实现: `python/valuecell/agents/research_agent/core.py`
- 工具函数: `python/valuecell/agents/research_agent/sources.py`
- 数据模式: `python/valuecell/agents/research_agent/schemas.py`
- 提示词模板: `python/valuecell/agents/research_agent/prompts.py`

### 类的继承结构

```
BaseAgent (抽象基类)
    └── ResearchAgent (具体实现类)
```

### 核心属性

| 属性名 | 类型 | 说明 |
|--------|------|------|
| `knowledge_research_agent` | `agno.Agent` | Agno 框架的核心智能体实例 |
| `config_manager` | `ConfigManager` | 配置管理器 |

### 核心方法

#### `__init__` 方法

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)

    # 1. 初始化工具列表
    tools = [
        fetch_periodic_sec_filings,      # SEC 定期文件 (10-K/10-Q)
        fetch_event_sec_filings,         # SEC 事件驱动文件 (8-K/3/4/5)
        fetch_ashare_filings,            # A股财报
        web_search,                      # 网络搜索
        search_crypto_projects,          # 加密货币项目
        search_crypto_vcs,               # 加密货币风投
        search_crypto_people,            # 加密货币行业人物
    ]

    # 2. 创建内部 Agno Agent（知识研究代理）
    self.knowledge_research_agent = Agent(
        model=model_utils_mod.get_model_for_agent("research_agent"),
        instructions=[KNOWLEDGE_AGENT_INSTRUCTION],
        expected_output=KNOWLEDGE_AGENT_EXPECTED_OUTPUT,
        tools=tools,
        knowledge=knowledge,  # 知识库
        db=InMemoryDb(),      # 内存数据库
        # 上下文配置
        search_knowledge=knowledge is not None,
        add_datetime_to_context=True,
        add_history_to_context=True,
        num_history_runs=3,
        read_chat_history=True,
        enable_session_summaries=True,
        debug_mode=agent_debug_mode_enabled(),
    )

    # 3. 配置 SEC EDGAR 身份
    sec_email = os.getenv("SEC_EMAIL")
    if sec_email:
        set_identity(sec_email)
```

#### `stream` 方法

```python
async def stream(
    self,
    query: str,
    conversation_id: str,
    task_id: str,
    dependencies: Optional[Dict] = None,
) -> AsyncGenerator[StreamResponse, None]:
    """Stream research responses."""
    # 调用内部 Agno Agent 执行研究任务
    response_stream = self.knowledge_research_agent.arun(
        query,
        stream=True,
        stream_intermediate_steps=True,
        session_id=conversation_id,
        add_dependencies_to_context=True,
        dependencies=build_ctx_from_dep(dependencies),
    )

    # 转换 Agno 事件为 ValueCell 流式响应
    async for event in response_stream:
        if event.event == "RunContent":
            yield streaming.message_chunk(event.content)
        elif event.event == "ToolCallStarted":
            yield streaming.tool_call_started(
                event.tool.tool_call_id, event.tool.tool_name
            )
        elif event.event == "ToolCallCompleted":
            yield streaming.tool_call_completed(
                event.tool.result, event.tool.tool_call_id, event.tool.tool_name
            )

    yield streaming.done()
```

### 智能体的工作流程

```
用户查询 → ResearchAgent.stream()
                 ↓
         Agno Agent (knowledge_research_agent.arun)
                 ↓
         ┌───────┴───────┐
         ↓               ↓
    工具调用         内容生成
         ↓               ↓
    (7种工具)        LLM 响应
         ↓               ↓
         └───────┬───────┘
                 ↓
         流式事件转换
                 ↓
         StreamResponse 输出
```

### 使用的工具和数据源

#### SEC 文件工具

| 工具 | 用途 | 参数 | 数据源 |
|------|------|------|--------|
| `fetch_periodic_sec_filings` | 获取定期报告 (10-K/10-Q) | ticker, forms, year, quarter, limit | SEC EDGAR |
| `fetch_event_sec_filings` | 获取事件驱动文件 (8-K/3/4/5) | ticker, forms, start_date, end_date, limit | SEC EDGAR |

#### A 股文件工具

| 工具 | 用途 | 参数 |
|------|------|------|
| `fetch_ashare_filings` | 获取 A 股财报 | stock_code, report_types, year, quarter, limit |

**A 股数据源**: CNINFO (巨潮资讯网)

#### 网络搜索工具

| 工具 | 用途 | 默认提供商 |
|------|------|-----------|
| `web_search` | 网络搜索 | Perplexity Sonar (可通过环境变量切换 Google) |

#### 加密货币数据工具 (RootData)

| 工具 | 用途 | 返回格式 |
|------|------|---------|
| `search_crypto_projects` | 搜索加密货币项目 | JSON |
| `search_crypto_vcs` | 搜索加密货币风投 | JSON |
| `search_crypto_people` | 搜索加密货币行业人物 | JSON |

### 提示词模板

**`KNOWLEDGE_AGENT_INSTRUCTION`** 定义了：
- **角色定位**: 金融研究助手
- **工具使用规则**: 7 种工具的详细使用说明
- **A-share 特殊规则**: 中文报告类型翻译为英文
- **路由矩阵**: 根据查询类型选择不同策略

**`KNOWLEDGE_AGENT_EXPECTED_OUTPUT`** 定义了三种响应风格：
- **事实性查询**: 直接答案 + 关键事实 + 简短解释
- **分析性查询**: 解读性摘要 + 数据叙事 + 业务含义
- **探索性查询**: 主题组织 + 会话语气 + 洞察优先

### 错误处理机制

```python
async def _write_and_ingest(filings, knowledge_dir):
    for filing in filings:
        # 1. 文档内容容错
        try:
            content: str = filing.document.markdown()
        except Exception:
            try:
                content = str(filing.document)  # 回退到字符串转换
            except Exception:
                content = ""  # 静默处理

        # 2. 文件写入异常处理
        try:
            async with aiofiles.open(path, "w", encoding="utf-8") as file:
                await file.write(content)
        except Exception as e:
            logger.error(f"Failed to write filing: {e}")
            continue  # 继续处理其他文件

        # 3. 知识库导入异常处理
        try:
            await insert_md_file_to_knowledge(name=file_name, path=path, metadata=metadata.__dict__)
        except Exception as e:
            logger.error(f"Failed to insert to knowledge: {e}")
```

---

## NewsAgent 新闻智能体

### 文件位置

- 核心实现: `python/valuecell/agents/news_agent/core.py`
- 工具函数: `python/valuecell/agents/news_agent/tools.py`
- 提示词模板: `python/valuecell/agents/news_agent/prompts.py`

### 类的继承结构

```
BaseAgent (抽象基类)
    └── NewsAgent
```

### 核心属性

| 属性名 | 类型 | 说明 |
|--------|------|------|
| `config_manager` | `ConfigManager` | 配置管理器 |
| `agent_config` | `dict` | 智能体配置 |
| `knowledge_news_agent` | `agno.Agent` | Agno 框架的核心智能体实例 |

### 初始化流程

```python
def __init__(self, **kwargs):
    """Initialize the News Agent."""
    super().__init__(**kwargs)

    # 1. 加载配置管理器
    self.config_manager = get_config_manager()
    self.agent_config = self.config_manager.get_agent_config("news_agent")

    # 2. 注册可用工具
    available_tools = []
    available_tools.extend([web_search, get_breaking_news, get_financial_news])

    # 3. 创建 Agno Agent 实例
    self.knowledge_news_agent = Agent(
        model=create_model_for_agent("news_agent"),  # 从配置创建模型
        tools=available_tools,                        # 绑定工具
        instructions=NEWS_AGENT_INSTRUCTIONS,         # 系统提示词
    )
```

### 流式处理流程

```
用户请求 → stream() 方法
    ↓
生成 conversation_id 和 task_id
    ↓
调用 agno_agent.arun() 开启流式响应
    ↓
遍历事件流并转换:
    ├─ RunContent → streaming.message_chunk()
    ├─ ToolCallStarted → streaming.tool_call_started()
    └─ ToolCallCompleted → streaming.tool_call_completed()
    ↓
发送 streaming.done() 完成信号
```

### 使用的工具

#### `web_search` 工具

```python
async def web_search(query: str) -> str:
    # 方案1: Google Search (需要 GOOGLE_API_KEY)
    if os.getenv("WEB_SEARCH_PROVIDER", "google").lower() == "google" and os.getenv("GOOGLE_API_KEY"):
        return await _web_search_google(query)

    # 方案2: Perplexity Sonar (默认，通过 OpenRouter)
    model = create_model(
        provider="openrouter",
        model_id="perplexity/sonar",
    )
    response = await Agent(model=model).arun(query)
    return response.content
```

#### `get_breaking_news` 工具

```python
async def get_breaking_news() -> str:
    """Get breaking news and urgent updates."""
    search_query = "breaking news urgent updates today"
    news_content = await web_search(search_query)
    return news_content
```

#### `get_financial_news` 工具

```python
async def get_financial_news(
    ticker: Optional[str] = None,
    sector: Optional[str] = None
) -> str:
    """Get financial and market news."""
    search_query = "financial market news"

    if ticker:
        search_query = f"{ticker} stock news financial market"
    elif sector:
        search_query = f"{sector} sector financial news market"

    # 添加时间约束，获取当日新闻
    today = datetime.now().strftime("%Y-%m-%d")
    search_query += f" {today}"

    news_content = await web_search(search_query)
    return news_content
```

### 系统提示词设计

`NEWS_AGENT_INSTRUCTIONS` 定义了智能体的行为准则：

1. **只提供事实新闻内容** - 不包含任何引导性短语
2. **输出格式规范** - 包含标题、关键信息、来源和日期
3. **财经新闻特殊格式** - 市场概览、个股新闻、经济因素

### 禁止使用的短语

```
- "我来为您查找..."
- "以下是..."
- "根据最新信息..."
- "让我为您搜索..."
```

---

## 策略智能体

策略智能体是特殊类型的智能体，继承自 `BaseStrategyAgent`，具有持续执行、状态管理和交易执行能力。

### 继承体系概览

```
BaseAgent (valuecell.core.types)
    │
    └── BaseStrategyAgent (抽象基类)
            │
            ├── PromptBasedStrategyAgent (基于LLM的策略智能体)
            │
            └── GridStrategyAgent (网格交易策略智能体)
```

### BaseStrategyAgent 抽象基类

**文件位置**: `python/valuecell/agents/common/trading/base_agent.py`

#### 核心抽象方法

| 方法名 | 功能描述 |
|--------|----------|
| `_build_features_pipeline(request)` | 构建特征管道，负责获取市场数据和计算特征向量 |
| `_create_decision_composer(request)` | 创建决策编排器，决定交易行为（可选重写） |

#### 可选钩子方法

| 方法名 | 功能描述 |
|--------|----------|
| `_on_start(runtime, request)` | 策略启动后的自定义初始化 |
| `_on_cycle_result(result, runtime, request)` | 每个决策周期完成后的回调 |
| `_on_stop(runtime, request, reason)` | 策略停止前的清理工作 |

#### 核心工作流程

```python
async def stream(self, query, conversation_id, task_id, dependencies):
    # 1. 解析请求
    request = UserRequest.model_validate_json(query)

    # 2. 创建策略运行时
    runtime = await self._create_runtime(request)

    # 3. 循环执行决策周期
    while controller.is_running():
        result = await runtime.run_cycle()
        controller.persist_cycle_results(result)
        await asyncio.sleep(request.trading_config.decide_interval)

    # 4. 清理和平仓
    await runtime.coordinator.close_all_positions()
```

---

## PromptBasedStrategyAgent

### 文件位置

`python/valuecell/agents/prompt_strategy_agent/core.py`

### 实现

```python
class PromptBasedStrategyAgent(BaseStrategyAgent):
    async def _build_features_pipeline(self, request) -> BaseFeaturesPipeline | None:
        return DefaultFeaturesPipeline.from_request(request)

    async def _create_decision_composer(self, request) -> BaseComposer | None:
        return LlmComposer(request=request)
```

**特点**: 使用默认特征管道 + LLM 决策编排器

---

## GridStrategyAgent

### 文件位置

`python/valuecell/agents/grid_agent/grid_agent.py`

### 实现

```python
class GridStrategyAgent(BaseStrategyAgent):
    async def _build_features_pipeline(self, request) -> BaseFeaturesPipeline | None:
        return DefaultFeaturesPipeline.from_request(request)

    async def _create_decision_composer(self, request) -> BaseComposer | None:
        return GridComposer(
            request=request,
            step_pct=0.001,      # 0.1%步长
            max_steps=3,         # 每周期最多3步
            base_fraction=0.08,  # 基础仓位8%
            use_llm_params=True, # 使用LLM动态调整参数
        )
```

**特点**: 使用默认特征管道 + 规则驱动的网格决策编排器

### 网格交易规则

| 场景 | 行为 |
|------|------|
| 无持仓 + 价格下跌 >= 1 步 | 做多 (买入) |
| 无持仓 + 价格上涨 >= 1 步 (非现货) | 做空 (卖出) |
| 多头 + 价格下跌 >= 1 步 | 加仓 |
| 多头 + 价格上涨 >= 1 步 | 减仓 |
| 空头 + 价格上涨 >= 1 步 (非现货) | 加空 |
| 空头 + 价格下跌 >= 1 步 | 平空 |

---

## 智能体公共基础设施

### create_wrapped_agent 装饰器

**文件位置**: `python/valuecell/core/agent/decorator.py`

```python
def create_wrapped_agent(agent_class: Type[BaseAgent]):
    """Create a wrapped agent instance with server capabilities."""
    # 1. 从本地配置加载 AgentCard
    agent_card = find_local_agent_card_by_agent_name(agent_class.__name__)

    # 2. 使用 _serve 装饰器包装类
    return _serve(agent_card)(agent_class)()
```

### GenericAgentExecutor

A2A 协议与 BaseAgent 之间的桥梁：

```python
class GenericAgentExecutor(AgentExecutor):
    def __init__(self, agent: BaseAgent):
        self.agent = agent

    async def execute(self, context: RequestContext, event_queue: EventQueue):
        # 1. 提取查询和任务元数据
        query = context.get_user_input()
        task_meta = context.message.metadata

        # 2. 选择处理方法 (stream 或 notify)
        query_handler = (
            self.agent.notify if task_meta.get("notify") else self.agent.stream
        )

        # 3. 流式处理并更新任务状态
        async for response in query_handler(query, context_id, task_id, dependencies):
            # 根据事件类型更新状态
            ...
```

### AgentCard 管理

**文件位置**: `python/valuecell/core/agent/card.py`

```python
def find_local_agent_card_by_agent_name(
    agent_name: str, base_dir: Optional[str | Path] = None
) -> Optional[AgentCard]:
    """从本地 JSON 配置文件查找 AgentCard"""
    agent_cards_path = Path(base_dir) if base_dir else Path(get_agent_card_path())

    for json_file in agent_cards_path.glob("*.json"):
        with open(json_file, "r", encoding="utf-8") as f:
            agent_card_dict = json.load(f)
        if agent_card_dict.get("name") == agent_name:
            return parse_local_agent_card_dict(agent_card_dict)
    return None
```

### AgentCard JSON 结构

```json
{
  "name": "AgentName",
  "display_name": "Display Name",
  "url": "http://localhost:PORT/",
  "description": "Agent description",
  "capabilities": { "streaming": true },
  "skills": [...],
  "enabled": true,
  "metadata": {
    "local_agent_class": "valuecell.agents.xxx.xxx:ClassName"
  }
}
```

---

## 流式响应机制

### 流式响应工厂

**文件位置**: `python/valuecell/core/agent/responses.py`

```python
streaming = _StreamResponseNamespace()
notification = _NotifyResponseNamespace()
```

#### 提供的工厂方法

| 方法 | 用途 |
|------|------|
| `streaming.message_chunk(content)` | 消息分块输出 |
| `streaming.tool_call_started(id, name)` | 工具调用开始 |
| `streaming.tool_call_completed(result, id, name)` | 工具调用完成 |
| `streaming.component_generator(content, type, id)` | 生成 UI 组件 |
| `streaming.done(content)` | 任务完成 |
| `streaming.failed(content)` | 任务失败 |

### 事件断言工具

```python
class EventPredicates:
    @staticmethod
    def is_task_completed(response_event) -> bool
    @staticmethod
    def is_task_failed(response_event) -> bool
    @staticmethod
    def is_tool_call(response_event) -> bool
    @staticmethod
    def is_reasoning(response_event) -> bool
    @staticmethod
    def is_message(response_event) -> bool
```

---

## 交易智能体公共组件

### 架构概览

```
BaseStrategyAgent
    ├── _build_features_pipeline() -> BaseFeaturesPipeline
    ├── _create_decision_composer() -> BaseComposer
    ├── _on_start() - 初始化钩子
    ├── _on_cycle_result() - 周期结果钩子
    └── _on_stop() - 停止钩子
```

### 特征管道 (Features Pipeline)

**文件位置**: `python/valuecell/agents/common/trading/features/interfaces.py`

```python
class BaseFeaturesPipeline(ABC):
    """抽象特征管道，产生特征向量（包括市场特征）"""

    @abstractmethod
    async def build(self) -> FeaturesPipelineResult:
        """计算特征向量并返回"""
        raise NotImplementedError

class CandleBasedFeatureComputer(ABC):
    """从原始市场数据计算特征向量"""

    @abstractmethod
    def compute_features(
        self,
        candles: Optional[List[Candle]] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> List[FeatureVector]:
        """从给定输入构建特征向量"""
```

### 决策编排器 (Decision Composer)

**文件位置**: `python/valuecell/agents/common/trading/decision/interfaces.py`

```python
class BaseComposer(ABC):
    """LLM 驱动的决策合成器（含护栏）"""

    def __init__(self, request: UserRequest, default_slippage_bps: int = 25):
        self._request = request
        self._default_slippage_bps = default_slippage_bps

    @abstractmethod
    async def compose(self, context: ComposeContext) -> ComposeResult:
        """根据当前上下文生成标准化的交易指令"""
        raise NotImplementedError

    def _normalize_quantity(...) -> tuple:
        """数量规范化: 过滤器、限制、购买力检查"""

    def _normalize_plan(...) -> List[TradeInstruction]:
        """将计划提案规范化为可执行指令"""
```

### 执行网关 (Execution Gateway)

**文件位置**: `python/valuecell/agents/common/trading/execution/interfaces.py`

```python
class BaseExecutionGateway(ABC):
    """针对交易所/经纪商执行标准化交易指令"""

    @abstractmethod
    async def execute(
        self,
        instructions: List[TradeInstruction],
        market_features: Optional[List[FeatureVector]] = None,
    ) -> List[TxResult]:
        """执行指令并返回结果"""
        raise NotImplementedError

    @abstractmethod
    async def test_connection(self) -> bool:
        """测试与交易所的连接"""
        raise NotImplementedError

    @abstractmethod
    async def close(self) -> None:
        """关闭网关并释放资源"""
        raise NotImplementedError
```

### 市场数据源 (Market Data Source)

**文件位置**: `python/valuecell/agents/common/trading/data/interfaces.py`

```python
class BaseMarketDataSource(ABC):
    """供特征计算使用的抽象市场数据访问"""

    @abstractmethod
    async def get_recent_candles(
        self, symbols: List[str], interval: str, lookback: int
    ) -> List[Candle]:
        """返回给定符号/区间最近的蜡烛图"""

    @abstractmethod
    async def get_market_snapshot(self, symbols: List[str]) -> MarketSnapShotType:
        """返回轻量级市场快照（符号 -> 价格映射）"""
```

### 投资组合服务 (Portfolio Service)

**文件位置**: `python/valuecell/agents/common/trading/portfolio/interfaces.py`

```python
class BasePortfolioService(ABC):
    """为决策模块提供当前投资组合状态"""

    @abstractmethod
    def get_view(self) -> PortfolioView:
        """返回最新的投资组合视图"""
        raise NotImplementedError

    def apply_trades(
        self, trades: List[TradeHistoryEntry], market_features: List[FeatureVector]
    ) -> None:
        """将已执行交易应用到投资组合视图（可选）"""
```

---

## 普通智能体 vs 策略智能体对比

| 特性 | 普通智能体 (ResearchAgent等) | 策略智能体 (StrategyAgent) |
|------|----------------------------|--------------------------|
| **执行模式** | 单次请求响应 | 持续循环执行 |
| **生命周期** | 短生命周期 | 长生命周期 (可配置间隔) |
| **状态管理** | 无状态 | 有状态 (投资组合、交易历史) |
| **核心组件** | LLM + Tools | 特征管道 + 决策编排器 + 执行网关 |
| **数据流** | 查询 → 响应 | 数据 → 特征 → 决策 → 执行 → 记录 |
| **持久化** | 无 | 策略状态、交易记录、组合快照 |
| **用户交互** | 即时响应 | 流式状态更新 + 停止控制 |
| **交易执行** | 无 | 真实交易执行 (Paper/LIVE) |

### 代码对比

**普通智能体** (ResearchAgent):
```python
class ResearchAgent(BaseAgent):
    async def stream(self, query, conversation_id, task_id, dependencies):
        # 直接调用LLM获取研究结果
        yield {"event": "message_chunk", "content": "分析中..."}
        result = await self._analyze(query)
        yield {"event": "done"}
```

**策略智能体** (BaseStrategyAgent):
```python
class BaseStrategyAgent(BaseAgent):
    async def stream(self, query, conversation_id, task_id, dependencies):
        # 1. 解析请求
        request = UserRequest.model_validate_json(query)

        # 2. 创建运行时 (特征管道 + 决策编排器)
        runtime = await self._create_runtime(request)

        # 3. 循环执行决策周期
        while controller.is_running():
            result = await runtime.run_cycle()
            controller.persist_cycle_results(result)
            await asyncio.sleep(request.trading_config.decide_interval)

        # 4. 清理和平仓
        await runtime.coordinator.close_all_positions()
```

---

## 关键文件清单

| 文件路径 | 用途 |
|----------|------|
| `core/types.py` | BaseAgent 定义、响应模型 |
| `core/agent/decorator.py` | create_wrapped_agent、GenericAgentExecutor |
| `core/agent/responses.py` | 流式/通知响应工厂、事件断言 |
| `core/agent/client.py` | AgentClient A2A 客户端 |
| `core/agent/connect.py` | RemoteConnections 连接管理器 |
| `core/agent/card.py` | AgentCard 解析 |
| `agents/research_agent/core.py` | ResearchAgent 核心实现 |
| `agents/research_agent/sources.py` | ResearchAgent 工具函数 |
| `agents/news_agent/core.py` | NewsAgent 核心实现 |
| `agents/news_agent/tools.py` | NewsAgent 工具函数 |
| `agents/prompt_strategy_agent/core.py` | PromptBasedStrategyAgent |
| `agents/grid_agent/grid_agent.py` | GridStrategyAgent |
| `agents/common/trading/base_agent.py` | BaseStrategyAgent |
| `agents/common/trading/features/interfaces.py` | 特征管道接口 |
| `agents/common/trading/decision/interfaces.py` | 决策合成器接口 |
| `agents/common/trading/execution/interfaces.py` | 执行网关接口 |
| `agents/common/trading/data/interfaces.py` | 市场数据源接口 |
| `agents/common/trading/portfolio/interfaces.py` | 投资组合服务接口 |
| `agents/common/trading/_internal/coordinator.py` | 决策协调器 |
| `agents/common/trading/models.py` | 核心数据模型 |

---

## 服务启动模式

### 带有 __main__.py 的智能体

```python
# __main__.py
from valuecell.agents.xxx import XxxAgent
from valuecell.core import create_wrapped_agent

if __name__ == "__main__":
    agent = create_wrapped_agent(XxxAgent)
    asyncio.run(agent.serve())
```

启动命令：
```bash
python -m valuecell.agents.research_agent
python -m valuecell.agents.news_agent
python -m valuecell.agents.prompt_strategy_agent
```

### GridStrategyAgent (无 __main__.py)

GridStrategyAgent 使用不同的启动模式，通过主服务器统一管理。

---

## 总结

ValueCell 的智能体系统采用模块化设计：

1. **普通智能体** (ResearchAgent, NewsAgent) 继承自 `BaseAgent`，专注于特定领域的任务处理
2. **策略智能体** (PromptBasedStrategyAgent, GridStrategyAgent) 继承自 `BaseStrategyAgent`，具有持续执行和交易能力
3. 所有智能体都支持 A2A 协议，可以通过 `create_wrapped_agent` 装饰器转换为独立服务
4. 流式响应机制确保用户可以获得实时的处理进度反馈
5. 策略智能体的公共组件（特征管道、决策编排器、执行网关等）提供了良好的可扩展性
