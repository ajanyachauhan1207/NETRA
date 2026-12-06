# NETRA — Immersive Frontend Starter

A cinematic React + TypeScript + Vite frontend prototype for NETRA (Neural Engine for Thinking, Research & Autonomy).

## Run locally

```bash
npm install
npm run dev
```

Open the local URL printed by Vite.

## Current prototype features

- Immersive dark interface with animated CSS iris and responsive layout.
- Adaptive accent colour when selecting one of the eight NETRA specialist agents.
- Navigation for Overview, Agent Field, Workspace, Memory and Systems.
- Task composer and local preview activity feed.
- Reduced-motion support and mobile layout.

## NETRA architecture represented

- NETRA Core: LangGraph orchestration and coordination.
- Research, Code, Data, ML, Evaluation, Vision, Deploy and Security specialists.
- Shared infrastructure: PostgreSQL persistent memory, Qdrant vector retrieval/RAG and NetworkX knowledge graph.
- Backend target: FastAPI.

## Backend integration — important

This starter does **not** pretend to execute real agent tasks. The task composer currently demonstrates the interaction only. The integration boundary is in `src/lib/netra.ts`.

1. Add your real FastAPI base URL to `.env.local`:

```env
VITE_NETRA_API_URL=http://localhost:8000
VITE_NETRA_WS_URL=ws://localhost:8000
```

2. Replace `YOUR_TASK_ENDPOINT` and `YOUR_HEALTH_ENDPOINT` in `src/lib/netra.ts` with the actual routes and response schemas from your backend.
3. Add a WebSocket event adapter using the actual event contract emitted by your LangGraph/FastAPI service. Do not assume event names until the backend contract is defined.
4. Connect agent states, task progress, logs and telemetry to real backend events; remove the local demo timeout in `src/App.tsx`.

## Suggested next implementation milestone

Finalize the FastAPI contract for task submission, task status, agent events, health and streaming updates. Then connect the frontend adapter and replace preview indicators with live state.
