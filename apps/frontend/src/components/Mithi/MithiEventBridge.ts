import { netraEventBridge, type NetraEvent } from '../../engine/EventBridge';
import { mithiEngine } from './MithiBehaviourEngine';

/**
 * Connects MITHI to NETRA's existing netraEventBridge without duplicating
 * any event infrastructure or coupling MITHI to individual agents.
 */
export class MithiEventBridge {
  private unsub: (() => void) | null = null;

  public connect(): () => void {
    if (this.unsub) return this.unsub;

    this.unsub = netraEventBridge.subscribe((ev: NetraEvent) => {
      switch (ev.type) {
        case 'AI_LISTENING':
          mithiEngine.reactToSearchStarted();
          break;
        case 'AI_PROCESSING':
        case 'AI_ANALYZING':
        case 'AI_EXECUTING':
          mithiEngine.reactToProcessing();
          break;
        case 'AI_SUCCESS':
          mithiEngine.reactToSuccess();
          break;
        case 'AI_ERROR':
          mithiEngine.reactToError();
          break;
        case 'IMPULSE_SURGE':
          if (ev.message && ev.message.includes('Iris Design')) {
            mithiEngine.setState('CURIOUS', 1600);
          }
          break;
        default:
          break;
      }
    });

    return () => {
      this.unsub?.();
      this.unsub = null;
    };
  }
}

export const mithiEventBridge = new MithiEventBridge();
