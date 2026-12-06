import type { NetraAnimState } from './ColorController';
import type { ModuleId } from './StateManager';

export type NetraEvent = {
  type:
    | 'AI_IDLE'
    | 'AI_LISTENING'
    | 'AI_PROCESSING'
    | 'AI_ANALYZING'
    | 'AI_EXECUTING'
    | 'AI_SUCCESS'
    | 'AI_ERROR'
    | 'AI_OFFLINE'
    | 'IMPULSE_SURGE';
  module?: ModuleId | string;
  intensity?: number;
  irisColor?: string;
  message?: string;
  timestamp: string;
};

type Listener = (ev: NetraEvent) => void;

export function mapEventToState(type: NetraEvent['type']): NetraAnimState | null {
  switch (type) {
    case 'AI_IDLE':
      return 'idle';
    case 'AI_LISTENING':
      return 'listening';
    case 'AI_PROCESSING':
      return 'processing';
    case 'AI_ANALYZING':
      return 'analyzing';
    case 'AI_EXECUTING':
      return 'executing';
    case 'AI_SUCCESS':
      return 'success';
    case 'AI_ERROR':
      return 'error';
    case 'AI_OFFLINE':
      return 'offline';
    default:
      return null;
  }
}

export class EventBridge {
  private listeners = new Set<Listener>();

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  emit(ev: Omit<NetraEvent, 'timestamp'>): void {
    const full: NetraEvent = {
      ...ev,
      timestamp: new Date().toISOString(),
    };
    this.listeners.forEach((fn) => fn(full));
  }
}

export const netraEventBridge = new EventBridge();
