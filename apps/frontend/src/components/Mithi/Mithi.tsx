import { useEffect, useState } from 'react';
import type { MithiPrefs } from '../../types/mithi';
import { mithiEngine } from './MithiBehaviourEngine';
import { mithiEventBridge } from './MithiEventBridge';
import { MithiSprite } from './MithiSprite';

/**
 * Root mount for MITHI (free-roaming 2D pixel-art companion).
 * Renders no corner dock, no fixed card, and no permanent panel.
 * Companion preferences live inside NETRA's SettingsModal.
 */
export function Mithi() {
  const [prefs, setPrefs] = useState<MithiPrefs>(() => mithiEngine.getPrefs());

  useEffect(() => {
    const unsubPrefs = mithiEngine.subscribePrefs(setPrefs);
    const unsubBridge = mithiEventBridge.connect();
    return () => {
      unsubPrefs();
      unsubBridge();
    };
  }, []);

  if (!prefs.enabled) return null;
  return <MithiSprite />;
}
