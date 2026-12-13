export type MithiAnimState =
  | 'IDLE'
  | 'BLINKING'
  | 'LOOKING_AROUND'
  | 'CURIOUS'
  | 'HAPPY'
  | 'PETTING'
  | 'WALKING'
  | 'HOPPING'
  | 'FLYING'
  | 'GLIDING'
  | 'LANDING'
  | 'PERCHING'
  | 'SLEEPING'
  | 'WAKING'
  | 'PLAYING'
  | 'WORKING'
  | 'CELEBRATING'
  | 'SURPRISED';

export type MithiSpriteTrack =
  | 'idle'
  | 'flying'
  | 'gliding'
  | 'landing'
  | 'perch'
  | 'walking'
  | 'hopping'
  | 'look'
  | 'happy'
  | 'petting'
  | 'sleeping'
  | 'wake'
  | 'play'
  | 'expressions';

export interface MithiPoint {
  x: number;
  y: number;
}

export type MithiAnchorCategory =
  | 'command_bar'
  | 'specialist'
  | 'topbar'
  | 'activity'
  | 'eye_edge'
  | 'viewport';

export interface MithiLandingAnchor {
  id: string;
  label: string;
  category: MithiAnchorCategory;
  x: number;
  y: number;
  walkMinX?: number;
  walkMaxX?: number;
}

export interface MithiPrefs {
  enabled: boolean;
  muted: boolean;
  volume: number;
  reducedMotion: boolean;
  autonomousRoaming: boolean;
}

import type { AtlasFrameDrawSpec } from '../components/Mithi/MithiAnimator';

export interface MithiSpriteFrameView {
  frame: AtlasFrameDrawSpec | null;
  x: number;
  y: number;
  facingLeft: boolean;
  tiltDeg: number;
  scaleY: number;
  bubbleText: string | null;
  expressionBadge: 'heart' | 'curious' | 'surprised' | 'zzz' | null;
}
