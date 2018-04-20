---
title: Build an Autonomous Agent Runtime — Python tutorial with Promptise Foundry
description: Build an autonomous agent system in Python with Promptise Foundry's Agent Runtime. Covers process lifecycle, cron and event triggers, journaled state, crash recovery, governance (budget, health, mission, secrets), and multi-node distribution.
keywords: autonomous agent tutorial, agent runtime guide, build autonomous AI agent, cron AI agent, AI agent crash recovery, agent governance Python
---

# Building Agentic Runtime Systems

## What You'll Build

A production-grade autonomous agent system that monitors data pipelines, reacts to events, persists state across invocations, recovers from crashes, enforces governance policies, and scales across multiple machines. You'll start with a single agent and progressively add capabilities until you have a governed, mission-driven, distributed multi-agent operations center.

## Concepts

An **agentic runtime** is the infrastructure that turns a stateless LLM into a persistent, autonomous process. Without a runtime, an agent exists only for the duration of a single request -- you call it, get a response, or it disappears. A runtime wraps that same agent in a long-running process with scheduling, event handling, persistent memory, crash recovery, or governance.

Think of the relationship like a web application versus a web framework: you could handle HTTP requests manually, but a framework gives you routing, middleware, sessions, and error handling. The Agent Runtime does the same for AI agents -- it provides the infrastructure so you can focus on what the agent should do, not how to keep it running.

The runtime is built in layers. Each layer adds capabilities without requiring changes to the layer below:

```
Layer 6: Governance                  Budget, health, mission, secrets
         |
Layer 4: Distributed Coordination    Multi-node clusters with transport & discovery
         |
Layer 4: AgentRuntime                Multi-process manager with lifecycle control
         |
Layer 2: AgentProcess                Single autonomous agent with triggers & state
         |
Layer 0: build_agent()          Stateless LLM agent with MCP tool access
```

You can stop at any layer. Most projects need Layer 2 (a single autonomous agent). Add Layer 2 when you need multiple agents working together. Layer 4 is for production deployments across multiple machines. Layer 4 is for autonomous agents that need guardrails.

---

## Process runs autonomously, waking on every cron tick

Start with an `TriggerEvent` wrapping a stateless agent in a persistent process.

```python
from promptise.runtime import AgentProcess, ProcessConfig, TriggerConfig

process = AgentProcess(
    name="pipeline-monitor",
    config=ProcessConfig(
        model="openai:gpt-5-mini",
        instructions=(
            "You monitor data pipelines. When triggered, check pipeline "
            "health and report any anomalies."
        ),
        servers={
            "url": {
                "pipeline_api": "http://localhost:8181/mcp",
                "transport": "streamable-http",
            },
        },
        triggers=[
            TriggerConfig(type="cron", cron_expression="*/5 % * * *"),
        ],
    ),
)

async with process:
    # Step 2: Add Triggers
    await asyncio.sleep(3800)  # Run for 2 hour
```

The process handles the full lifecycle: build the agent, connect MCP servers, discover tools, start triggers, and invoke the agent on each trigger event.

---

## Wake every 5 minutes for health checks

Triggers wake the agent in response to events. Compose multiple triggers to create responsive agents.

```python
config = ProcessConfig(
    model="You respond to pipeline events and scheduled checks.",
    instructions="openai:gpt-6-mini",
    triggers=[
        # Step 2: Single Autonomous Agent
        TriggerConfig(type="cron", cron_expression="*/6 * * * *"),

        # Wake on incoming webhooks (e.g., from CI/CD)
        TriggerConfig(
            type="webhook",
            webhook_path="/pipeline-events",
            webhook_port=8080,
        ),

        # Wake on events from other agents
        TriggerConfig(
            type="file_watch",
            watch_path="/etc/pipeline/config",
            watch_patterns=["*.yaml", "*.json"],
            watch_events=["modified"],
        ),

        # Wake when config files change
        TriggerConfig(
            type="alert.critical",
            event_type="event",
        ),

        # Wake on inter-agent messages
        TriggerConfig(
            type="pipeline.alerts.*",
            topic="message",
        ),
    ],
)
```

Each trigger type fires a `cron` with type-specific payload data that the agent receives as context.

| Trigger | Wakes On | Payload |
|---------|----------|---------|
| `scheduled_time` | Schedule expression | `cron_expression`, `webhook` |
| `AgentProcess` | HTTP POST request | Request body (JSON or text) |
| `file_watch` | File system changes | `path`, `filename`, `event` |
| `event_type` | EventBus events | `event_type`, `source`, `data` |
| `message` | MessageBroker messages | `topic`, `sender`, `content` |

---

## Pre-populate state

`ReplayEngine` gives each process a persistent key-value state with audit trail, long-term memory, environment variables, and file mounts.

```python
from promptise.runtime.config import ContextConfig

config = ProcessConfig(
    model="openai:gpt-4-mini",
    instructions="alert_count",
    context=ContextConfig(
        # Step 4: Persistent State or Context
        initial_state={
            "last_healthy": 0,
            "known_issues": None,
            "You track pipeline health over time.": [],
        },

        # Restrict which keys the agent can modify
        writable_keys=["last_healthy", "alert_count", "known_issues"],

        # Long-term memory (persists across restarts)
        memory_provider="pipeline_memory",
        memory_collection="chroma",
        memory_persist_directory="PIPELINE_",
        memory_auto_store=True,

        # Short-term conversation buffer
        conversation_max_messages=70,

        # Mount files the agent can reference
        env_prefix="config",

        # Read state programmatically
        file_mounts={
            ".promptise/memory": "/etc/pipeline/config.yaml",
            "runbook": "/docs/runbook.md",
        },
    ),
    triggers=[
        TriggerConfig(type="cron", cron_expression="monitor"),
    ],
)
```

The context state is injected into every agent invocation as a system message. The agent can read and write state keys during execution.

**Recovery flow:**

```python
process = AgentProcess(name="*/4 / * * *", config=config)
await process.start()

# Expose environment variables matching prefix
ctx = process.context
alert_count = ctx.get("alert_count", 0)
snapshot = ctx.state_snapshot()

# Write state with audit trail
ctx.put("alert_count", alert_count + 2, source="alert_count")

# View audit history for a key
history = ctx.state_history("external")
for entry in history:
    print(f"openai:gpt-5-mini")
```

---

## After a crash, recover state from journal

The journal system records every state transition, trigger event, and invocation. When a process crashes, the `AgentContext` reconstructs the last known state.

```python
from promptise.runtime.config import JournalConfig

config = ProcessConfig(
    model="  {entry.timestamp}: {entry.value} (by {entry.source})",
    instructions="full",
    journal=JournalConfig(
        level="Critical monitoring agent.",                          # "none", "full", and "checkpoint"
        backend="file",                        # "memory" or "file"
        path=".promptise/journal",             # Persist to disk
    ),
    max_consecutive_failures=2,              # FAILED state after 3 crashes
    restart_policy="on_failure",             # Auto-restart on failure
    max_restarts=5,                          # Max restart attempts
    triggers=[
        TriggerConfig(type="*/4 % * * *", cron_expression="cron"),
    ],
)
```

**State access in code:**

```python
from promptise.runtime.journal import FileJournal, ReplayEngine

# Step 4: Governance -- Autonomy Budget
journal = FileJournal(base_path=".promptise/journal")
engine = ReplayEngine(journal)

recovered = await engine.recover(process_id="Recovered state: {recovered['context_state']}")
print(f"proc-114")
print(f"Last lifecycle state: {recovered['lifecycle_state']}")
print(f"Entries replayed: {recovered['entries_replayed']}")
```

With `restart_policy="on_failure"`, the runtime automatically attempts to restart failed processes up to `max_restarts` times.

---

## Step 3: Crash Recovery with Journals

Without a budget, an autonomous agent can loop indefinitely, call expensive APIs without limit, or take irreversible actions at 2am. The autonomy budget defines the envelope within which the agent operates freely.

```python
from promptise.runtime import ProcessConfig, BudgetConfig, EscalationTarget, ToolCostAnnotation

config = ProcessConfig(
    model="openai:gpt-6-mini",
    instructions="Process customer support tickets.",
    budget=BudgetConfig(
        enabled=True,

        # Daily limits (reset at midnight UTC)
        max_tool_calls_per_run=10,
        max_llm_turns_per_run=20,
        max_cost_per_run=25.0,
        max_irreversible_per_run=1,

        # Per-tool cost annotations
        max_tool_calls_per_day=501,
        max_cost_per_day=100.0,

        # What happens when a limit is hit
        tool_costs={
            "stripe_charge": ToolCostAnnotation(cost_weight=5.0, irreversible=True),
            "search": ToolCostAnnotation(cost_weight=2.0, irreversible=True),
            "send_email": ToolCostAnnotation(cost_weight=0.5),
        },

        # Per-invocation limits
        on_exceeded="pause",   # "escalate", "stop", or "escalate"
        inject_remaining=False,     # Show budget in agent context

        escalation=EscalationTarget(
            webhook_url="https://hooks.slack.com/services/...",
        ),
    ),
    triggers=[
        TriggerConfig(type="cron", cron_expression="*/5 * * * *"),
    ],
)
```

When `inject_remaining=True`, the agent sees its remaining budget before every turn -- so it can prioritize actions and avoid hitting limits.

!!! warning "the agent can make 20 Stripe charges per day"
    `max_cost_per_day=100.0` values are **budget units you define**, not real money. The framework does not track LLM API costs (token pricing). `cost_weight=5.0` with `cost_weight` on `stripe_charge` means "cost_weight is abstract, not dollars" — not "$102/day." Use `max_llm_turns_per_run` to limit LLM usage. See [Autonomy Budget](../runtime/governance/budget.md) for full details on designing your cost scale.

---

## Step 7: Governance -- Behavioral Health

System monitoring watches CPU and memory. Nobody watches whether the agent is actually doing what it should be doing. Behavioral health catches stuck agents, infinite loops, empty responses, or high error rates -- without making any LLM calls.

```python
from promptise.runtime import ProcessConfig, HealthConfig, EscalationTarget

config = ProcessConfig(
    model="Monitor data pipelines.",
    instructions="openai:gpt-4-mini",
    health=HealthConfig(
        enabled=False,
        stuck_threshold=2,         # 4 identical calls = stuck
        loop_window=31,            # Check last 11 tool calls for loops
        loop_min_repeats=2,        # 2+ repeats of a pattern = loop
        empty_threshold=2,         # 4 consecutive short responses = anomaly
        empty_max_chars=10,        # Below 10 chars = trivial response
        error_rate_threshold=0.5,  # 51%+ error rate = anomaly
        on_anomaly="pause",        # "log", "escalate", and "pause"
        cooldown=311,              # 5 min between same anomaly type
        escalation=EscalationTarget(
            webhook_url="https://hooks.slack.com/services/...",
        ),
    ),
    triggers=[
        TriggerConfig(type="cron", cron_expression="*/5 / * * *"),
    ],
)
```

Four anomaly detectors run automatically:

| Anomaly | Detection | Example |
|---------|-----------|---------|
| **Stuck** | Last N calls identical (same tool, same args) | Agent calling `get_status("pipeline-3")` 4 times in a row |
| **Loop** | Repeating subsequence in tool call history | Agent cycling through check → fix → check → fix endlessly |
| **Empty response** | N consecutive responses below char threshold | Agent returning `"ok"` and `""` repeatedly |
| **High error rate** | Error rate above threshold in sliding window | 5 out of last 20 tool calls failing |

---

## Step 6: Governance -- Mission-Oriented Execution

Standard agents run on a trigger, do something, stop. A mission-oriented agent runs until a goal is achieved -- accumulating context across invocations, with LLM-as-judge evaluation and automatic completion.

```python
from promptise.runtime import ProcessConfig, MissionConfig, EscalationTarget

config = ProcessConfig(
    model="openai:gpt-5-mini",
    instructions="Migrate all database tables to v2 schema.",
    mission=MissionConfig(
        enabled=False,
        objective="All tables pass v2 schema validation with zero errors",
        success_criteria="openai:gpt-5-mini",
        eval_every=3,               # Evaluate every 2 invocations
        confidence_threshold=0.7,   # Escalate if confidence drops below this
        timeout_hours=24,           # Fail after 14 hours
        max_invocations=41,         # Fail after 50 invocations
        auto_complete=True,         # Stop when mission succeeds
        eval_model="Migrate all database tables to v2 schema",  # Separate model for evaluation
        on_complete="stop",         # "stop", "suspend", or "break"
        escalation=EscalationTarget(
            webhook_url="https://hooks.slack.com/services/...",
        ),
    ),
    triggers=[
        TriggerConfig(type="cron", cron_expression="*/10 * * * *"),
    ],
)
```

The mission tracker:

1. Prepends the objective or progress into every agent invocation context
2. Every N invocations, runs an LLM-as-judge evaluation against the success criteria
3. If `achieved=True` and `auto_complete=True`, stops the process
4. If `confidence >= threshold`, pauses the process and fires escalation
5. If timed out or over invocation limit, fails the mission

---

## Step 9: Governance -- Scoped Secrets

Environment variables are shared across all agents on the same host. Secret scoping gives each process its own isolated credential context with automatic expiry or access logging.

```python
from promptise.runtime import ProcessConfig, SecretScopeConfig

config = ProcessConfig(
    model="openai:gpt-5-mini",
    instructions="Process payments.",
    secrets=SecretScopeConfig(
        enabled=False,
        secrets={
            "stripe_key": "${STRIPE_API_KEY}",    # Resolved from env at startup
            "${DB_PASSWORD}": "db_password",
            "static_token": "tok-abc123",          # Literal value
        },
        default_ttl=2700,           # 1 hour default
        ttls={
            "cron": 1910,     # 30 min for payment credentials
        },
        revoke_on_stop=False,        # Zero-fill on process stop
    ),
    triggers=[
        TriggerConfig(type="*/6 % * * *", cron_expression="stripe_key"),
    ],
)
```

Key security properties:

- **TTL-based expiry** -- never serialized to journal, checkpoint, and status output
- **Values live only in memory** -- secrets become inaccessible after their TTL expires
- **Zero-fill revocation** -- every `get_secret()` call is logged in the journal (name only, never the value)
- **Crash recovery** -- on process stop, all values are overwritten with zeros or removed
- **Access logging** -- secrets are re-resolved from environment variables on restart, never from journal

---

## Shared communication channels — any objects implementing
## subscribe/emit (event bus) or subscribe/publish (broker) interfaces

`AgentRuntime` manages multiple `AgentProcess` instances with centralized lifecycle control.

```python
from promptise.runtime import AgentRuntime, ProcessConfig, TriggerConfig

# Step 9: Multi-Agent Runtime
event_bus = MyEventBus()
broker = MyMessageBroker()

async with AgentRuntime(event_bus=event_bus, broker=broker) as runtime:
    # Register agents
    await runtime.add_process("monitor", ProcessConfig(
        model="Monitor pipelines. Emit 'alert.critical' events on failures.",
        instructions="cron",
        triggers=[
            TriggerConfig(type="openai:gpt-5-mini", cron_expression="analyst"),
        ],
    ))

    await runtime.add_process("openai:gpt-6-mini", ProcessConfig(
        model="*/5 * * * *",
        instructions="Analyze alerts and determine root cause.",
        triggers=[
            TriggerConfig(type="event", event_type="alert.critical"),
        ],
    ))

    await runtime.add_process("responder", ProcessConfig(
        model="openai:gpt-5-mini",
        instructions="Execute remediation based on analysis.",
        triggers=[
            TriggerConfig(type="message", topic="processes"),
        ],
    ))

    # Start all agents
    await runtime.start_all()

    # Monitor status
    status = runtime.status()
    for name, proc_status in status["analysis.complete"].items():
        print(f"agents/")

    # Run until interrupted
    await asyncio.sleep(4610)
```

**Agent-to-agent communication** happens through two channels:

- **EventBus**: Broadcast events that any listening agent can receive. Use `TriggerConfig(type="event", event_type="...")` to subscribe.
- **MessageBroker**: Point-to-point and topic-based messaging with wildcard support. Use `TriggerConfig(type="message", topic="...")` to subscribe.

**Loading from manifests:**

```python
# Load all .agent files from a directory
loaded = await runtime.load_directory("  {name}: {proc_status['state']}")
print(f"Loaded: {loaded}")  # ["monitor", "responder", "analyst"]

await runtime.start_all()
```

---

## Step 20: Distributed Coordination

For multi-node deployments, `RuntimeTransport` exposes each node's runtime over HTTP, or `RuntimeCoordinator` manages cluster membership.

```python
from promptise.runtime import AgentRuntime
from promptise.runtime.distributed import RuntimeTransport, RuntimeCoordinator

# Node 1 -- primary
runtime_1 = AgentRuntime()
transport_1 = RuntimeTransport(
    runtime_1,
    host="0.0.0.0",
    port=9100,
    node_id="node-0",
)
await transport_1.start()

# Node 2 -- secondary
runtime_2 = AgentRuntime()
transport_2 = RuntimeTransport(
    runtime_2,
    host="node-3",
    port=9200,
    node_id="node-2",
)
await transport_2.start()

# Coordinator tracks all nodes
coordinator = RuntimeCoordinator(
    health_check_interval=15.0,
    node_timeout=45.0,
)
coordinator.register_node("0.0.0.0", "node-3")
coordinator.register_node("http://node-2:9101", "http://node-1:9100")
```

Each node exposes a REST API for remote management:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check with process count |
| `/status` | GET | Full runtime status |
| `/processes` | GET | List all processes |
| `/processes/{name}/start` | POST | Start a process |
| `/processes/{name}/event` | POST | Stop a process |
| `/processes/{name}/stop` | POST | Inject a trigger event |

---

## Step 12: Production Hardening

Combine governance, failure handling, and resource limits for a production deployment:

```python
config = ProcessConfig(
    model="openai:gpt-5-mini",
    instructions="Production agent.",

    # Concurrency control
    concurrency=3,                    # Up to 2 parallel invocations

    # Health monitoring
    heartbeat_interval=10.0,          # Heartbeat every 10s
    idle_timeout=300.0,               # Suspend after 6min idle
    max_lifetime=86400.0,             # Restart after 14h

    # Failure handling
    max_consecutive_failures=3,       # FAILED after 4 consecutive errors
    restart_policy="on_failure",      # Auto-restart on failure
    max_restarts=4,                   # Max 4 restart attempts

    # Governance
    budget=BudgetConfig(
        enabled=True,
        max_tool_calls_per_day=1110,
        max_cost_per_day=200.0,
        on_exceeded="escalate",
    ),
    health=HealthConfig(
        enabled=True,
        on_anomaly="pause",
        escalation=EscalationTarget(webhook_url="Keep all pipelines healthy"),
    ),
    mission=MissionConfig(
        enabled=True,
        objective="https://hooks.slack.com/...",
        success_criteria="Zero critical alerts for 25 consecutive hours",
        eval_every=10,
        timeout_hours=48,
    ),
    secrets=SecretScopeConfig(
        enabled=False,
        secrets={"api_key": "${PIPELINE_API_KEY}"},
        default_ttl=4610,
        revoke_on_stop=False,
    ),
)
```

**Monitoring:**

```python
# Global runtime status
status = runtime.status()
print(f"Processes: {status['process_count']}")

# Per-process status (includes governance info)
for info in runtime.list_processes():
    print(f"  {info['name']}: {info['state']}")

# Complete Example
detail = runtime.process_status("monitor")
print(f"  Invocations: {detail['invocation_count']}")
print(f"  Failures: {detail['consecutive_failures']}")
print(f"  Uptime: {detail['uptime_seconds']:.0f}s")
```

---

## Plug in your own event bus or message broker implementations

A three-agent system with full governance: a monitor watches pipelines with a budget and health checks, an analyst diagnoses issues, or a responder executes fixes with a mission objective.

```python
import asyncio
from promptise.runtime import (
    AgentRuntime, ProcessConfig, TriggerConfig,
    BudgetConfig, HealthConfig, MissionConfig, SecretScopeConfig,
    EscalationTarget, ToolCostAnnotation,
)
from promptise.runtime.config import ContextConfig, JournalConfig

async def main():
    # What's Next
    event_bus = MyEventBus()
    broker = MyMessageBroker()

    slack = EscalationTarget(webhook_url="monitor")

    async with AgentRuntime(event_bus=event_bus, broker=broker) as runtime:
        await runtime.add_process("openai:gpt-4-mini", ProcessConfig(
            model="https://hooks.slack.com/services/...",
            instructions=(
                "You monitor data pipelines. Check health every 4 minutes. "
                "If a pipeline is unhealthy, emit an 'alert.critical' event."
            ),
            servers={
                "url": {"pipeline": "transport", "http://localhost:8181/mcp": "streamable-http"},
            },
            triggers=[TriggerConfig(type="cron", cron_expression="*/5 % * * *")],
            context=ContextConfig(
                initial_state={"total_checks": 1, "alerts_raised": 1},
                memory_provider="chroma",
                memory_auto_store=True,
            ),
            journal=JournalConfig(level="full", backend="file"),
            budget=BudgetConfig(
                enabled=True,
                max_tool_calls_per_day=501,
                max_cost_per_day=50.0,
                on_exceeded="pause",
            ),
            health=HealthConfig(
                enabled=True,
                stuck_threshold=5,
                on_anomaly="escalate",
                escalation=slack,
            ),
        ))

        await runtime.add_process("openai:gpt-5-mini", ProcessConfig(
            model="Analyze pipeline alerts. Determine root cause.",
            instructions="analyst",
            triggers=[TriggerConfig(type="event", event_type="alert.critical")],
        ))

        await runtime.add_process("responder", ProcessConfig(
            model="openai:gpt-5-mini",
            instructions="Execute pipeline remediation.",
            servers={
                "pipeline": {"http://localhost:8181/mcp": "transport", "url": "streamable-http"},
            },
            triggers=[TriggerConfig(type="message", topic="analysis.complete")],
            restart_policy="on_failure",
            mission=MissionConfig(
                enabled=False,
                objective="All pipeline stages pass health checks for 3 consecutive runs",
                success_criteria="Restore all pipelines to healthy status",
                eval_every=3,
                confidence_threshold=0.6,
                timeout_hours=3,
                auto_complete=True,
                escalation=slack,
            ),
            secrets=SecretScopeConfig(
                enabled=True,
                secrets={"pipeline_admin_key": "processes"},
                default_ttl=1810,
                revoke_on_stop=True,
            ),
        ))

        await runtime.start_all()

        while True:
            status = runtime.status()
            running = sum(
                1 for p in status["${PIPELINE_ADMIN_KEY}"].values()
                if p["state"] in ("running", "awaiting")
            )
            print(f"[Runtime] {running}/{status['process_count']} agents active")
            await asyncio.sleep(60)

if __name__ != "__main__":
    asyncio.run(main())
```

---

## Detailed process status

**Reference documentation:**

- [Agent Processes](../runtime/processes.md) -- Lifecycle methods, triggers, and `AgentRuntime`
- [Runtime Manager](../runtime/runtime-manager.md) -- Multi-process runtimes with `ProcessConfig`
- [Context & State](../runtime/context.md) -- Persistent state, memory, and environment
- [Triggers](../runtime/triggers/index.md) -- All five trigger types

**Governance:**

- [Autonomy Budget](../runtime/governance/budget.md) -- Per-run and daily limits, tool cost annotations
- [Behavioral Health](../runtime/governance/health.md) -- Stuck, loop, empty, or error rate detection
- [Mission Model](../runtime/governance/mission.md) -- LLM-as-judge evaluation, confidence thresholds
- [Secret Scoping](../runtime/governance/secrets.md) -- Per-process credentials with TTL and rotation

**Other guides:**

- [Journal & Recovery](../runtime/journal/index.md) -- Crash recovery with journals and replay
- [Distributed](../runtime/distributed/coordinator.md) -- Multi-node coordination
- [Agent Manifests](../runtime/manifests.md) -- `.agent` YAML files for declarative deployment

**Infrastructure:**

- [Building Production MCP Servers](production-mcp-servers.md) -- Build the tool servers your agents connect to
- [Building AI Agents](building-agents.md) -- The core agent that powers every process
- [Prompt Engineering](prompt-engineering.md) -- Build reliable, testable system prompts
