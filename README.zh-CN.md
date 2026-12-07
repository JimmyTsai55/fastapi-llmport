# fastapi-llmport

[繁體中文](README.zh-TW.md) | [English](README.md) | **简体中文**

> **一个接口,任何 LLM 提供商。** 在 FastAPI 里用单一干净的 Protocol 调用 OpenAI、Gemini 或 Anthropic——用一行配置切换提供商,业务逻辑一个字都不用改。

一份 Clean Architecture(六边形架构)指南,用来构建 FastAPI 应用的**云端 AI 集成层**:对话、流式(SSE)、结构化输出、文本向量、重试,以及 token/成本追踪——全部藏在可替换的提供商 Adapter 后面。你的 Service 只依赖抽象、从不依赖厂商 SDK,因此零锁定、且天生易于 mock 测试。

## 特性

- **提供商无关** — OpenAI / Gemini / Anthropic 都藏在同一个 `LLMProtocol` 后面;对话与向量甚至可用不同提供商。
- **流式(SSE)** — 三家共用同一个 `stream()`,直接接上 FastAPI `StreamingResponse`。
- **结构化输出** — `generate_structured()` 返回已验证的 Pydantic 对象(各家用 JSON mode / tool use)。
- **文本向量** — 独立的 `EmbedderProtocol`(没有假装「不支持」的方法)。
- **韧性与成本** — 按层级决定重试位置、指数退避、统一的 token/USD 追踪。
- **Clean Architecture 纪律** — 严格分层、依赖注入,并附代码模板参考。

## 安装

三选**一**——装好后行为都一样。不要混用多种方式,否则 Claude Code 会载入两份 skill。装完请重启 Claude Code。

**A. Plugin marketplace(推荐)**

```
/plugin marketplace add JimmyTsai55/fastapi-llmport
/plugin install fastapi-llmport@jimmytsai55
```

**B. npx(一行安装)**

```bash
npx github:JimmyTsai55/fastapi-llmport            # 全局   (~/.claude/skills)
npx github:JimmyTsai55/fastapi-llmport --project  # 本项目 (./.claude/skills)
```

**C. 手动 git clone**

```bash
git clone https://github.com/JimmyTsai55/fastapi-llmport /tmp/fastapi-llmport
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport ~/.claude/skills/fastapi-llmport
```

### 调用方式

| 安装方式 | 指令 |
|---|---|
| A. Plugin marketplace | `/fastapi-llmport:fastapi-llmport` |
| B. npx / C. git clone | `/fastapi-llmport` |

做 FastAPI + LLM 相关任务时,Claude 也会自动启用这个 skill。

### 更新

```
# A. Plugin marketplace
/plugin marketplace update jimmytsai55
/plugin update fastapi-llmport@jimmytsai55
```

```bash
# B. npx:加 --force 重跑,覆盖已安装的版本
npx github:JimmyTsai55/fastapi-llmport --force

# C. git clone:pull 后复制内容(注意结尾的 /.)
git -C /tmp/fastapi-llmport pull   # /tmp 被清掉的话就重新 clone
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport/. ~/.claude/skills/fastapi-llmport/
```

更新后请重启 Claude Code。

## 环境要求

每个包都装**最新版**即可(下方的下限只是确保文档用到的 API 存在)。详见 [requirements.txt](skills/fastapi-llmport/requirements.txt)。

```
fastapi>=0.110   pydantic>=2.6   pydantic-settings>=2.2
openai>=1.50          # AsyncOpenAI、结构化输出、流式 usage
google-genai>=1.0     # 全新的统一 Google SDK —— 不是旧的 `google-generativeai`
anthropic>=0.40       # AsyncAnthropic、流式、tool use
```

## 快速上手

```python
# 你的业务逻辑只依赖抽象,从不依赖厂商 SDK:
class AnalysisService:
    def __init__(self, client: LLMProtocol):
        self._client = client

    async def summarize(self, text: str) -> str:
        resp = await self._client.chat([LLMMessage(role="user", content=f"Summarize: {text}")])
        return resp.content

# 用一行配置切换 OpenAI <-> Gemini <-> Anthropic(例如 LLM_PROVIDER=anthropic),代码不用改。
```

完整导览:先看 [SKILL.md](skills/fastapi-llmport/SKILL.md),再看 [llm-integration.md](skills/fastapi-llmport/llm-integration.md)。

## 许可证

[MIT](LICENSE)。

---

## 1. SKILL 文档总览

| 文档 | 主题 | 何时参考 |
|------|------|---------|
| `SKILL.md` | Clean Architecture 核心原则 | 所有开发工作 |
| `reference.md` | 架构详细说明与改进方向 | 理解现有架构、重构 |
| `forms.md` | 代码模板 | 新增任何代码 |
| `logging.md` | Logging 规范 | 加入日志、调试 |
| `lifespan.md` | 应用程序生命周期 | 初始化、健康检查 |
| `error-handling.md` | 错误处理与重试 | 异常处理、API 调用 |
| `config.md` | 配置管理 | 新增配置项 |
| `concurrency.md` | 并发控制 | 批处理、异步 |
| `llm-integration.md` | LLM 集成、切换、流式、结构化输出、重试归属 | 调用 LLM、新增提供商 |
| `streaming.md` | LLM 流式响应(StreamingResponse + SSE)| 实时逐字输出 |
| `usage-tracking.md` | Token 用量与成本追踪 | 计费、预算守门、用量日志 |

---

## 2. 按功能类型选择 SKILL

### 🆕 新增 API 端点

**场景**:新增一个 REST API 端点

**参考文档**:
1. `SKILL.md` → 分层架构原则
2. `forms.md` → API 端点模板(第 6 节)
3. `error-handling.md` → 异常处理

**步骤**:
```
1. 在 schemas/ 定义 Request/Response 模型
2. 在 services/ 实现业务逻辑(或使用现有 Service)
3. 在 api/v1/deps.py 注册依赖
4. 在 api/v1/ 创建路由文件
5. 在 main.py 注册路由
```

---

### 🔧 新增 Service

**场景**:新增一个业务逻辑服务

**参考文档**:
1. `SKILL.md` → 依赖反转原则
2. `forms.md` → Service 模板(第 3 节)
3. `reference.md` → Service 层设计模式
4. `concurrency.md` → 若有批处理

**步骤**:
```
1. 在 protocols/ 定义抽象接口(如需要)
2. 在 services/ 创建 Service 类,继承 BaseService
3. 在 api/v1/deps.py 注册依赖注入
4. Service 只能依赖 Protocol,不能直接引用外部 SDK
```

---

### 🔌 新增外部服务集成(Adapter)

**场景**:集成新的外部 API(例如新的 LLM 提供商、新的数据库)

**参考文档**:
1. `SKILL.md` → 依赖反转原则
2. `forms.md` → Protocol 模板(第 1 节)、Adapter 模板(第 2 节)
3. `reference.md` → 适配器模式说明
4. `error-handling.md` → 外部服务错误处理

**步骤**:
```
1. 在 protocols/ 定义抽象接口
2. 在 adapters/ 实现具体的 Adapter
3. Adapter 负责类型转换(SDK 类型 ↔ 抽象类型)
4. 在 api/v1/deps.py 注册依赖
5. 在 core/clients.py 新增客户端工厂(如需要)
```

---

### 🤖 调用 LLM / 新增提供商 / 流式

**场景**:在 FastAPI 中调用 LLM、切换提供商、做流式或结构化输出

**参考文档**:
1. `llm-integration.md` → Protocol、三家 Adapter、提供商切换、结构化输出、重试归属
2. `streaming.md` → 流式响应(StreamingResponse + SSE)与前端对接
3. `usage-tracking.md` → Token 用量与成本追踪
4. `error-handling.md` → 429/5xx 退避重试

**步骤**:
```
1. Service/UseCase 只依赖 LLMProtocol,不碰具体 SDK
2. 新增提供商 → 在 adapters/ 实现 Adapter(generate/chat/stream/generate_structured)
3. 在 deps.py 的 get_llm_client() 加入该提供商分支
4. 在 config.py 加 provider/model/api_key 与 model_pricing
5. 流式端点用 StreamingResponse 包住 UseCase 的 AsyncIterator
6. 重试放在 Adapter 层(瞬时错误),用 scripts/retry.py
```

---

### ⚙️ 新增配置项

**场景**:新增环境变量或服务参数

**参考文档**:
1. `config.md` → 配置管理规范
2. `SKILL.md` → 配置注入原则

**步骤**:
```
1. 在 core/config.py 的 Settings 类新增字段
2. 遵循命名规则:<service>_<parameter>
3. 在 api/v1/deps.py 中注入到 Service
4. 更新 .env.example 文件
```

---

### 🔄 新增批处理

**场景**:需要并行处理多个项

**参考文档**:
1. `concurrency.md` → 并发控制规范
2. `forms.md` → Service 模板中的 process_batch
3. `error-handling.md` → 重试机制

**步骤**:
```
1. 在方法签名中加入 semaphore 参数
2. 使用 asyncio.gather 并行执行
3. 在配置中新增 <service>_max_concurrent
4. 选择错误处理策略(快速失败 or 容错继续)
```

---

### 🏥 新增健康检查

**场景**:新增的外部服务需要在启动时验证

**参考文档**:
1. `lifespan.md` → 健康检查框架
2. `error-handling.md` → 错误状态定义

**步骤**:
```
1. 在 core/health.py 新增 check_<service>() 函数
2. 返回标准格式:{status, latency_ms, error}
3. 在 run_startup_checks() 中加入调用
4. 更新健康检查结果输出
```

---

### 🐛 调试与日志

**场景**:需要加入日志或调试信息

**参考文档**:
1. `logging.md` → Logging 规范

**要点**:
```python
import logging
logger = logging.getLogger(__name__)

# 使用合适的级别
logger.debug("详细调试信息")
logger.info("一般流程信息")
logger.warning("警告")
logger.error("错误")
logger.exception("错误(含 traceback)")
```

---

### 🚨 处理新的错误类型

**场景**:需要定义新的异常类

**参考文档**:
1. `error-handling.md` → 异常层次结构
2. `forms.md` → Exception 模板(第 8 节)

**步骤**:
```
1. 在 exceptions/ 定义新的异常类
2. 继承合适的基类(AppException 或其子类)
3. 设置 status_code 和 message
4. 如需要,在 main.py 注册 exception_handler
5. 在 exceptions/messages.py 新增错误消息常量
```

---

## 3. 开发检查清单

### 新功能开发前

- [ ] 确认功能属于哪个层级(API / Service / Adapter)
- [ ] 阅读 `SKILL.md` 确认架构原则
- [ ] 查看 `forms.md` 找到对应的代码模板

### 开发过程中

- [ ] Service 是否只依赖 Protocol?
- [ ] 是否有直接 import 外部 SDK 类型?(应该没有)
- [ ] 配置是否通过构造函数注入?
- [ ] 日志是否遵循规范?

### 开发完成后

- [ ] 是否需要更新 `deps.py` 的依赖注入?
- [ ] 是否需要新增配置项?
- [ ] 是否需要新增健康检查?
- [ ] 错误处理是否完整?

---

## 4. 常见问题

### Q:Service 可以直接使用 `settings` 吗?

**A**:不推荐。应该在 `deps.py` 中读取 `settings`,通过构造函数注入到 Service。

```python
# ❌ 不推荐
class MyService:
    def do_something(self):
        max_retries = settings.my_max_retries

# ✅ 推荐
class MyService:
    def __init__(self, max_retries: int):
        self._max_retries = max_retries
```

参考:`config.md` 第 10 节

---

### Q:如何决定要不要创建新的 Protocol?

**A**:当 Service 需要依赖外部服务时,应该创建 Protocol。

**需要 Protocol**:
- 外部 API 调用(LLM、数据库、HTTP)
- 可能有多种实现的功能
- 需要 mock 测试的依赖

**不需要 Protocol**:
- 纯粹的业务逻辑计算
- 工具函数(utils)

参考:`SKILL.md` 依赖反转原则

---

### Q:asyncio.gather 要不要用 return_exceptions=True?

**A**:取决于错误处理策略。

- **快速失败**:不使用,让错误向上传播
- **容错继续**:使用,收集所有结果

参考:`concurrency.md` 第 8 节

---

### Q:如何处理 429 Rate Limit 错误?

**A**:使用指数退避重试。

```python
# 重试配置
llm_retry_max_attempts: int = 3
llm_retry_base_delay: float = 2.0
llm_retry_max_delay: float = 60.0
```

参考:`error-handling.md` 第 6 节

---

## 5. 快速参考表

| 我想要… | 参考文档 | 关键章节 |
|----------|---------|---------|
| 创建新 API | `forms.md` | 第 6 节 |
| 创建新 Service | `forms.md` | 第 3 节 |
| 创建新 Adapter | `forms.md` | 第 2 节 |
| 创建新 Protocol | `forms.md` | 第 1 节 |
| 调用 LLM / 切换提供商 | `llm-integration.md` | 第 1、2 节 |
| LLM 流式响应(SSE)| `streaming.md` | 第 3 节 |
| 结构化输出(JSON)| `llm-integration.md` | 第 7 节 |
| Token / 成本追踪 | `usage-tracking.md` | 第 3、5 节 |
| LLM 重试放哪一层 | `llm-integration.md` | 第 8 节 |
| 文本向量 | `llm-integration.md` | 第 9 节 |
| 新增配置 | `config.md` | 第 2、3 节 |
| 处理错误 | `error-handling.md` | 第 2、3 节 |
| 实现重试 | `error-handling.md` | 第 6 节 |
| 批处理 | `concurrency.md` | 第 5 节 |
| 加入日志 | `logging.md` | 第 4 节 |
| 健康检查 | `lifespan.md` | 第 3 节 |
| 理解架构 | `reference.md` | 全文 |
