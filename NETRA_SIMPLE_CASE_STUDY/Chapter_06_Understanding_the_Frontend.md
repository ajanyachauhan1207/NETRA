# Chapter 6: Understanding the Frontend

## What is a Frontend?

### 1. What is it?
The **frontend** is everything you see and click in your browser (`apps/frontend/src/`): the command bar, specialist sidebar, output panel, 3D glowing Eye, and the free-roaming 2D pixel-art parrot **MITHI**.

### 2. Why does NETRA need it?
Without a frontend, users would have to type raw `curl` commands in a terminal. NETRA's frontend makes AI orchestration visual, interactive, and alive.

### 3. How does it work?
1. **React UI (`App.tsx`, `components/HUD/*`)**: Draws buttons, inputs, and response panels.
2. **API Client (`apps/frontend/src/lib/netra.ts`)**: Sends `fetch()` requests to FastAPI (`http://127.0.0.1:8000`) and reads live SSE text streams (`streamSearch`, `streamJob`).
3. **Event Bridge (`apps/frontend/src/engine/EventBridge.ts`)**: A central loudspeaker (`netraEventBridge`). Whenever a task starts, thinks, succeeds, or errors, `App.tsx` shouts an event like `AI_PROCESSING` or `AI_SUCCESS`.
4. **3D Eye (`components/Eye/EyeScene.tsx`)**: Listens to `netraEventBridge` and smoothly changes pupil dilation, iris colors, and neural light impulses using Three.js shaders — without making React re-render 60 times a second.
5. **MITHI (`components/Mithi/MithiSprite.tsx`)**: Listens to `MithiEventBridge.ts` and draws the 2D pixel-art parrot onto a transparent full-screen `<canvas>` overlay so MITHI can fly and perch on UI edges without blocking your clicks.

### 4. Real-world example
A car dashboard: React is the buttons/screen, `netra.ts` is the wiring to the engine, and the 3D Eye + MITHI are the animated speedometer and friendly co-pilot reacting to how fast you drive.

### 5. Where is it in my code?
- Main app: [apps/frontend/src/App.tsx](file:///d:/netra/apps/frontend/src/App.tsx)
- Backend API calls: [apps/frontend/src/lib/netra.ts](file:///d:/netra/apps/frontend/src/lib/netra.ts)
- Event bus: [apps/frontend/src/engine/EventBridge.ts](file:///d:/netra/apps/frontend/src/engine/EventBridge.ts)
- 3D Eye & 2D MITHI: `apps/frontend/src/components/Eye/` & `apps/frontend/src/components/Mithi/`

### 6. What should I remember?
- Both the 3D Eye and 2D MITHI run in `requestAnimationFrame` loops outside React state so animations stay smooth (`60 fps`).
- Currently the React UI calls NETRA's v1 routes (`/search/stream`, `/jobs/*`, `/nic/*`); the `/v2/*` and `/rag/*` backend routes are ready for future UI wiring.
