---
name: fastapi-clean-llm
description: A guide for developers to quickly and cleanly integrate cloud AI API providers using FastAPI, based on Clean Architecture (Hexagonal Architecture) and the Dependency Inversion Principle. Use this skill when you need to call LLMs (OpenAI/Gemini/Anthropic) in FastAPI, switch providers, stream responses (SSE), produce structured output, generate text embeddings, retry, or do token billing; or when creating a new feature/Service/Adapter, refactoring, or reviewing a layered architecture.
user-invocable: true
allowed-tools: Read, Glob, Grep, Edit, Write, Bash
---

# Clean Architecture Development Guide

This project follows the design principles of **Clean Architecture** combined with **Hexagonal Architecture**.

## Core Principles

### 1. Dependency Inversion Principle

- **High-level modules should not depend on low-level modules**; both should depend on abstractions
- The Service layer may depend only on Protocols (abstract interfaces), never directly referencing concrete implementations
- The Infrastructure layer is responsible for implementing Protocols and handling type conversion for external SDKs

### 2. Layered Architecture

```
┌─────────────────────────────────────────┐
│  API Layer (api/)                       │  ← HTTP handling, validation, serialization
├─────────────────────────────────────────┤
│  Use Case Layer (use_cases/)            │  ← Flow coordination, multi-Service integration
├─────────────────────────────────────────┤
│  Service Layer (services/)              │  ← Single business logic
├─────────────────────────────────────────┤
│  Protocol Layer (protocols/)            │  ← Abstract interface definitions
├─────────────────────────────────────────┤
│  Infrastructure (adapters/, core/)      │  ← External service implementations
└─────────────────────────────────────────┘
```

### 3. Responsibilities of Each Layer

| Layer | Directory | Responsibility | May Depend On |
|------|------|------|--------|
| API | `api/` | HTTP endpoints, request validation | Use Case, Service, Schemas |
| Use Case | `use_cases/` | Coordinate the flow across multiple Services | Service, Protocol |
| Service | `services/` | Single business logic | Protocol, Schemas |
| Protocol | `protocols/` | Define abstract interfaces | None |
| Infrastructure | `adapters/` | Implement Protocols | External SDKs |
| Core | `core/` | Settings, client factories | External SDKs |
| Schemas | `schemas/` | Data model definitions | None |

## Development Conventions

### When Adding a Feature

1. **Define the Protocol first**: define the abstract interface in `protocols/`
2. **Implement the Service**: implement the business logic in `services/`, depending only on the Protocol
3. **Implement the Adapter**: implement the concrete external service integration in `adapters/`
4. **Register dependencies**: configure dependency injection in `api/v1/deps.py`
5. **Create the endpoint**: create the API route in `api/v1/`

### Prohibitions

- The Service layer must not directly import external SDK types
- The API layer must not contain complex business flow logic
- Do not directly reference the global `settings` in a Service; inject it through the constructor instead

### Naming Conventions

| Type | Naming Rule | Example |
|------|---------|------|
| Protocol | `<Name>Protocol` | `LLMProtocol`, `EmbedderProtocol` |
| Adapter | `<Provider>Adapter` | `OpenAIAdapter`, `GeminiEmbedder` |
| Service | `<Domain>Service` | `AnalysisService` |
| Use Case | `<Action><Domain>UseCase` | `AnswerWithContextUseCase` |

## Validation Scripts

Use the following scripts to verify that the project follows the architectural conventions:

| Script | Purpose | How to Run |
|------|------|---------|
| `validate-architecture.sh` | Validate Clean Architecture conventions | `./skill/scripts/validate-architecture.sh` |
| `list-dependencies.sh` | Analyze the dependencies of each layer | `./skill/scripts/list-dependencies.sh` |

## Reference Documents

| Document | Description |
|------|------|
| [reference.md](reference.md) | Detailed architecture explanation and improvement directions |
| [forms.md](forms.md) | Code templates |
| [README.md](README.md) | SKILL usage guide |
| [logging.md](logging.md) | Logging specification |
| [lifespan.md](lifespan.md) | Application Lifespan |
| [error-handling.md](error-handling.md) | Error handling and retries |
| [config.md](config.md) | Settings management specification |
| [concurrency.md](concurrency.md) | Concurrency control specification |
| [llm-integration.md](llm-integration.md) | LLM SDK integration, switching, streaming, structured output, retry placement |
| [streaming.md](streaming.md) | LLM streaming responses (FastAPI StreamingResponse + SSE) |
| [usage-tracking.md](usage-tracking.md) | Token usage and cost tracking |
