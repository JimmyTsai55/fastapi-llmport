# fastapi-llmport

**繁體中文** | [English](README.md) | [简体中文](README.zh-CN.md)

> **一個介面,任何 LLM 供應商。** 在 FastAPI 裡用單一乾淨的 Protocol 呼叫 OpenAI、Gemini 或 Anthropic——用一行設定切換供應商,業務邏輯一個字都不用改。

一份 Clean Architecture(六邊形架構)指南,用來打造 FastAPI 應用的**雲端 AI 整合層**:對話、串流(SSE)、結構化輸出、文字向量、重試、以及 token/成本追蹤——全部藏在可替換的供應商 Adapter 後面。你的 Service 只依賴抽象、從不依賴廠商 SDK,因此零鎖定、且天生易於 mock 測試。

## 特色

- **供應商無關** — OpenAI / Gemini / Anthropic 都藏在同一個 `LLMProtocol` 後面;對話與向量甚至可用不同供應商。
- **串流(SSE)** — 三家共用同一個 `stream()`,直接接上 FastAPI `StreamingResponse`。
- **結構化輸出** — `generate_structured()` 回傳已驗證的 Pydantic 物件(各家用 JSON mode / tool use)。
- **文字向量** — 獨立的 `EmbedderProtocol`(沒有假裝「不支援」的方法)。
- **韌性與成本** — 依層級決定重試位置、指數退避、統一的 token/USD 追蹤。
- **Clean Architecture 紀律** — 嚴格分層、依賴注入,並附程式碼範本參考。

## 安裝

三選**一**——裝好後行為都一樣。不要混用多種方式,否則 Claude Code 會載入兩份 skill。裝完請重開 Claude Code。

**A. Plugin marketplace(推薦)**

```
/plugin marketplace add JimmyTsai55/fastapi-llmport
/plugin install fastapi-llmport@jimmytsai55
```

**B. npx(一行安裝)**

```bash
npx github:JimmyTsai55/fastapi-llmport            # 全域   (~/.claude/skills)
npx github:JimmyTsai55/fastapi-llmport --project  # 本專案 (./.claude/skills)
```

**C. 手動 git clone**

```bash
git clone https://github.com/JimmyTsai55/fastapi-llmport /tmp/fastapi-llmport
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport ~/.claude/skills/fastapi-llmport
```

### 呼叫方式

| 安裝方式 | 指令 |
|---|---|
| A. Plugin marketplace | `/fastapi-llmport:fastapi-llmport` |
| B. npx / C. git clone | `/fastapi-llmport` |

做 FastAPI + LLM 相關任務時,Claude 也會自動啟用這個 skill。

### 更新

```
# A. Plugin marketplace
/plugin marketplace update jimmytsai55
/plugin update fastapi-llmport@jimmytsai55
```

```bash
# B. npx:加 --force 重跑,覆蓋已安裝的版本
npx github:JimmyTsai55/fastapi-llmport --force

# C. git clone:pull 後複製內容(注意結尾的 /.)
git -C /tmp/fastapi-llmport pull   # /tmp 被清掉的話就重新 clone
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport/. ~/.claude/skills/fastapi-llmport/
```

更新後請重開 Claude Code。

## 環境需求

每個套件都裝**最新版**即可(下方的下限只是確保文件用到的 API 存在)。詳見 [requirements.txt](skills/fastapi-llmport/requirements.txt)。

```
fastapi>=0.110   pydantic>=2.6   pydantic-settings>=2.2
openai>=1.50          # AsyncOpenAI、結構化輸出、串流 usage
google-genai>=1.0     # 全新的統一 Google SDK —— 不是舊的 `google-generativeai`
anthropic>=0.40       # AsyncAnthropic、串流、tool use
```

## 快速上手

```python
# 你的業務邏輯只依賴抽象,從不依賴廠商 SDK:
class AnalysisService:
    def __init__(self, client: LLMProtocol):
        self._client = client

    async def summarize(self, text: str) -> str:
        resp = await self._client.chat([LLMMessage(role="user", content=f"Summarize: {text}")])
        return resp.content

# 用一行設定切換 OpenAI <-> Gemini <-> Anthropic(例如 LLM_PROVIDER=anthropic),程式碼不用改。
```

完整導覽:先看 [SKILL.md](skills/fastapi-llmport/SKILL.md),再看 [llm-integration.md](skills/fastapi-llmport/llm-integration.md)。

## 授權

[MIT](LICENSE)。

---

## 1. SKILL 文件總覽

| 文件 | 主題 | 何時參考 |
|------|------|---------|
| `SKILL.md` | Clean Architecture 核心原則 | 所有開發工作 |
| `reference.md` | 架構詳細說明與改進方向 | 理解現有架構、重構 |
| `forms.md` | 程式碼範本 | 新增任何程式碼 |
| `logging.md` | Logging 規範 | 加入日誌、除錯 |
| `lifespan.md` | 應用程式生命週期 | 初始化、健康檢查 |
| `error-handling.md` | 錯誤處理與重試 | 異常處理、API 呼叫 |
| `config.md` | 設定管理 | 新增配置項目 |
| `concurrency.md` | 並發控制 | 批次處理、非同步 |
| `llm-integration.md` | LLM 整合、切換、串流、結構化輸出、重試歸屬 | 呼叫 LLM、新增供應商 |
| `streaming.md` | LLM 串流回應(StreamingResponse + SSE)| 即時逐字輸出 |
| `usage-tracking.md` | Token 用量與成本追蹤 | 計費、預算守門、用量日誌 |

---

## 2. 依功能類型選擇 SKILL

### 🆕 新增 API 端點

**場景**:新增一個 REST API 端點

**參考文件**:
1. `SKILL.md` → 分層架構原則
2. `forms.md` → API 端點範本(第 6 節)
3. `error-handling.md` → 異常處理

**步驟**:
```
1. 在 schemas/ 定義 Request/Response 模型
2. 在 services/ 實作業務邏輯(或使用現有 Service)
3. 在 api/v1/deps.py 註冊依賴
4. 在 api/v1/ 建立路由檔案
5. 在 main.py 註冊路由
```

---

### 🔧 新增 Service

**場景**:新增一個業務邏輯服務

**參考文件**:
1. `SKILL.md` → 依賴反轉原則
2. `forms.md` → Service 範本(第 3 節)
3. `reference.md` → Service 層設計模式
4. `concurrency.md` → 若有批次處理

**步驟**:
```
1. 在 protocols/ 定義抽象介面(如需要)
2. 在 services/ 建立 Service 類別,繼承 BaseService
3. 在 api/v1/deps.py 註冊依賴注入
4. Service 只能依賴 Protocol,不能直接引用外部 SDK
```

---

### 🔌 新增外部服務整合(Adapter)

**場景**:整合新的外部 API(例如新的 LLM 供應商、新的資料庫)

**參考文件**:
1. `SKILL.md` → 依賴反轉原則
2. `forms.md` → Protocol 範本(第 1 節)、Adapter 範本(第 2 節)
3. `reference.md` → 適配器模式說明
4. `error-handling.md` → 外部服務錯誤處理

**步驟**:
```
1. 在 protocols/ 定義抽象介面
2. 在 adapters/ 實作具體的 Adapter
3. Adapter 負責型別轉換(SDK 型別 ↔ 抽象型別)
4. 在 api/v1/deps.py 註冊依賴
5. 在 core/clients.py 新增客戶端工廠(如需要)
```

---

### 🤖 呼叫 LLM / 新增供應商 / 串流

**場景**:在 FastAPI 中呼叫 LLM、切換供應商、做串流或結構化輸出

**參考文件**:
1. `llm-integration.md` → Protocol、三家 Adapter、供應商切換、結構化輸出、重試歸屬
2. `streaming.md` → 串流回應(StreamingResponse + SSE)與前端對接
3. `usage-tracking.md` → Token 用量與成本追蹤
4. `error-handling.md` → 429/5xx 退避重試

**步驟**:
```
1. Service/UseCase 只依賴 LLMProtocol,不碰具體 SDK
2. 新增供應商 → 在 adapters/ 實作 Adapter(generate/chat/stream/generate_structured)
3. 在 deps.py 的 get_llm_client() 加入該供應商分支
4. 在 config.py 加 provider/model/api_key 與 model_pricing
5. 串流端點用 StreamingResponse 包住 UseCase 的 AsyncIterator
6. 重試放在 Adapter 層(暫時性錯誤),用 scripts/retry.py
```

---

### ⚙️ 新增配置項目

**場景**:新增環境變數或服務參數

**參考文件**:
1. `config.md` → 設定管理規範
2. `SKILL.md` → 配置注入原則

**步驟**:
```
1. 在 core/config.py 的 Settings 類別新增欄位
2. 遵循命名規則:<service>_<parameter>
3. 在 api/v1/deps.py 中注入到 Service
4. 更新 .env.example 檔案
```

---

### 🔄 新增批次處理

**場景**:需要並行處理多個項目

**參考文件**:
1. `concurrency.md` → 並發控制規範
2. `forms.md` → Service 範本中的 process_batch
3. `error-handling.md` → 重試機制

**步驟**:
```
1. 在方法簽名中加入 semaphore 參數
2. 使用 asyncio.gather 並行執行
3. 在配置中新增 <service>_max_concurrent
4. 選擇錯誤處理策略(快速失敗 or 容錯繼續)
```

---

### 🏥 新增健康檢查

**場景**:新增的外部服務需要在啟動時驗證

**參考文件**:
1. `lifespan.md` → 健康檢查框架
2. `error-handling.md` → 錯誤狀態定義

**步驟**:
```
1. 在 core/health.py 新增 check_<service>() 函式
2. 回傳標準格式:{status, latency_ms, error}
3. 在 run_startup_checks() 中加入呼叫
4. 更新健康檢查結果輸出
```

---

### 🐛 除錯與日誌

**場景**:需要加入日誌或除錯資訊

**參考文件**:
1. `logging.md` → Logging 規範

**重點**:
```python
import logging
logger = logging.getLogger(__name__)

# 使用適當的級別
logger.debug("詳細除錯資訊")
logger.info("一般流程資訊")
logger.warning("警告")
logger.error("錯誤")
logger.exception("錯誤(含 traceback)")
```

---

### 🚨 處理新的錯誤類型

**場景**:需要定義新的異常類別

**參考文件**:
1. `error-handling.md` → 異常層次結構
2. `forms.md` → Exception 範本(第 8 節)

**步驟**:
```
1. 在 exceptions/ 定義新的異常類別
2. 繼承適當的基類(AppException 或其子類別)
3. 設定 status_code 和 message
4. 如需要,在 main.py 註冊 exception_handler
5. 在 exceptions/messages.py 新增錯誤訊息常數
```

---

## 3. 開發檢查清單

### 新功能開發前

- [ ] 確認功能屬於哪個層級(API / Service / Adapter)
- [ ] 閱讀 `SKILL.md` 確認架構原則
- [ ] 查看 `forms.md` 找到對應的程式碼範本

### 開發過程中

- [ ] Service 是否只依賴 Protocol?
- [ ] 是否有直接 import 外部 SDK 型別?(應該沒有)
- [ ] 配置是否透過建構子注入?
- [ ] 日誌是否遵循規範?

### 開發完成後

- [ ] 是否需要更新 `deps.py` 的依賴注入?
- [ ] 是否需要新增配置項目?
- [ ] 是否需要新增健康檢查?
- [ ] 錯誤處理是否完整?

---

## 4. 常見問題

### Q:Service 可以直接使用 `settings` 嗎?

**A**:不推薦。應該在 `deps.py` 中讀取 `settings`,透過建構子注入到 Service。

```python
# ❌ 不推薦
class MyService:
    def do_something(self):
        max_retries = settings.my_max_retries

# ✅ 推薦
class MyService:
    def __init__(self, max_retries: int):
        self._max_retries = max_retries
```

參考:`config.md` 第 10 節

---

### Q:如何決定要不要建立新的 Protocol?

**A**:當 Service 需要依賴外部服務時,應該建立 Protocol。

**需要 Protocol**:
- 外部 API 呼叫(LLM、資料庫、HTTP)
- 可能有多種實作的功能
- 需要 mock 測試的依賴

**不需要 Protocol**:
- 純粹的業務邏輯計算
- 工具函式(utils)

參考:`SKILL.md` 依賴反轉原則

---

### Q:asyncio.gather 要不要用 return_exceptions=True?

**A**:取決於錯誤處理策略。

- **快速失敗**:不使用,讓錯誤向上傳播
- **容錯繼續**:使用,收集所有結果

參考:`concurrency.md` 第 8 節

---

### Q:如何處理 429 Rate Limit 錯誤?

**A**:使用指數退避重試。

```python
# 重試配置
llm_retry_max_attempts: int = 3
llm_retry_base_delay: float = 2.0
llm_retry_max_delay: float = 60.0
```

參考:`error-handling.md` 第 6 節

---

## 5. 快速參考表

| 我想要… | 參考文件 | 關鍵章節 |
|----------|---------|---------|
| 建立新 API | `forms.md` | 第 6 節 |
| 建立新 Service | `forms.md` | 第 3 節 |
| 建立新 Adapter | `forms.md` | 第 2 節 |
| 建立新 Protocol | `forms.md` | 第 1 節 |
| 呼叫 LLM / 切換供應商 | `llm-integration.md` | 第 1、2 節 |
| LLM 串流回應(SSE)| `streaming.md` | 第 3 節 |
| 結構化輸出(JSON)| `llm-integration.md` | 第 7 節 |
| Token / 成本追蹤 | `usage-tracking.md` | 第 3、5 節 |
| LLM 重試放哪一層 | `llm-integration.md` | 第 8 節 |
| 文字向量 | `llm-integration.md` | 第 9 節 |
| 新增配置 | `config.md` | 第 2、3 節 |
| 處理錯誤 | `error-handling.md` | 第 2、3 節 |
| 實作重試 | `error-handling.md` | 第 6 節 |
| 批次處理 | `concurrency.md` | 第 5 節 |
| 加入日誌 | `logging.md` | 第 4 節 |
| 健康檢查 | `lifespan.md` | 第 3 節 |
| 理解架構 | `reference.md` | 全文 |
