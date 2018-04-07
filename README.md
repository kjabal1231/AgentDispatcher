# AgentDispatcher

**Framework for running, verifying, and managing decentralized AI agent workflows across complex infrastructure.**

AgentDispatcher is a comprehensive framework designed to orchestrate, manage, and verify complex sequences of decentralized AI agent workflows. It provides the necessary infrastructure, utilities, network handling, and core logic required to deploy sophisticated, multi-agent systems on complex computing environments.

## ✨ Features

*   **Decentralized Workflow Management:** Framework tools to define, run, and manage interconnected AI agent tasks.
*   **Cross-Agent Communication:** Functions for managing interactions and collaboration between distinct AI agents.
*   **Infrastructure Integration:** Tools to launch, manage, and monitor agent execution across complex infrastructure (via mechanisms like podman).
*   **Robust Verification:** Comprehensive testing suite ensuring the accuracy and reliability of agent execution, audit logic, and output verification.
*   **Intelligent Utility Layer:** Built-in utilities for data processing, seed building, external tool interaction, and PII detection.
*   **Modular API:** RESTful endpoints and webhook capabilities for external system integration.
*   **Flexible LLM Orchestration:** Utilities for managing various LLM operations, including fallback agent management.
*   **Data Persistence:** Integrated adapters for persistent data storage via PostgreSQL.

## ⚙️ Architecture and Core Concepts

AgentDispatcher operates by coupling advanced LLM reasoning and tool-use capability with scalable infrastructure and audited execution tracking.

### Core Components:

1.  **Agent Execution Core (`src/core`):** Defines the models (`agent_models.py`) and the execution utilities (`agent_execution_utils.py`) required to run tasks.
2.  **System Abstraction (`src/network`):** Handles streaming and event handling (`stream_handler.py`, `callback_handler.py`) for real-time communication between agents and services.
3.  **Tool & Utilities (`src/utils`):** Provides essential functionalities like seeding agent scenarios (`seed_builder.py`), data translation (`excel_translator.py`), visual reporting (`text_visual.py`), and security scanning (`pii_detector.py`).
4.  **Data Layer:** Uses adapters for managing schema and persistent data storage, typically interacting with PostgreSQL (`postgres_adapter.py`).
5.  **Service Interface (`src/api`):** Exposes endpoints for configuring agents and receiving results, supporting interaction via gRPC (`gdb_api.py`) and HTTP methods.

## 🚀 Setup Guide

### Prerequisites

Ensure you have the following prerequisites installed on your environment:

*   Python 3.x
*   Docker/Podman (for deployment and container orchestration via `podman_launcher.py`)
*   PostgreSQL Database (for persistence configuration)

### Installation

1.  Clone the repository:
    ```bash
    git clone https://github.com/kjabal1231/AgentDispatcher.git
    cd AgentDispatcher
    ```

2.  Set up the environment dependencies (specific requirements detailed in external configuration files).

3.  Configure database settings within the project structure to initialize the PostgreSQL adapter.

## 🧪 Running and Testing

The framework is built with extensive test coverage to ensure reliability and correctness of the decentralized workflows.

### Example Agent Workflow Demo

The following script demonstrates how different components can be linked to run a comprehensive vision-based crew process:

```python
crewai_vcr_demo.py
```

### Executing Verification Tests

The framework includes dedicated tests for core system functionalities, including agent interactions, network integrity, data audit, and external settings verification. Execute the provided tests to ensure compliance:

```bash
pytest tests/test_mcp_integration.py
pytest tests/test_sessions_cli.py
pytest tests/test_audit_logic.py
# Run comprehensive audit and pipeline tests
pytest tests/test_learn_pipeline.py
```

## 📚 Documentation Strategy

Detailed architectural decisions, network layer interactions, and design strategies are documented separately to provide deeper context for advanced users:

*   [Architecture Overview](/stackport_architecture.md)
*   [Distributed System Architecture](/stackport_architecture.md)
*   [Documentation & Design Strategy](/documentation_strategy.md)