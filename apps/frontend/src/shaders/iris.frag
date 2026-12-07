uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uAccent;
uniform vec3 uSilver;
uniform float uIntensity;
uniform float uSpeed;
uniform float uWaveProgress;
uniform float uWaveIntensity;
uniform float uWaveDirection;
uniform float uPupilRadius;
uniform float uErrorMode;
uniform float uNexusMix;
uniform float uNeuralMix;
uniform float uReveal;

varying vec2 vUv;
varying vec3 vPos;
varying vec3 vNormal;
varying float vElevation;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float hash1(float n) {
  return fract(sin(n * 127.1 + 31.7) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  for (int i = 0; i < 4; i++) {
    v += a * noise(p);
    p *= 2.05;
    a *= 0.5;
  }
  return v;
}

vec3 nexusSectorColor(float angle, float r, float warp) {
  float phase = angle + warp * 1.4 + r * 0.65 + uTime * 0.18;
  vec3 cCyan   = vec3(0.05, 0.85, 1.0);
  vec3 cViolet = vec3(0.62, 0.30, 0.98);
  vec3 cGold   = vec3(0.98, 0.72, 0.22);
  vec3 cEmer   = vec3(0.16, 0.86, 0.52);

  float s = fract(phase / 6.2831853);
  if (s < 0.25) return mix(cCyan, cViolet, smoothstep(0.0, 0.25, s));
  if (s < 0.50) return mix(cViolet, cGold, smoothstep(0.25, 0.50, s));
  if (s < 0.75) return mix(cGold, cEmer, smoothstep(0.50, 0.75, s));
  return mix(cEmer, cCyan, smoothstep(0.75, 1.0, s));
}

// Evaluate an asymmetric neural impulse (bright leading point + fading tail) along one fibre
float fibreImpulse(float rNorm, float seed, float speedScale, float actThresh, float dirPref) {
  float h1 = hash1(seed * 13.7 + 1.3);
  float h2 = hash1(seed * 29.3 + 7.1);
  float h3 = hash1(seed * 47.9 + 3.9);

  float dir = dirPref != 0.0 ? dirPref : (h3 > 0.24 ? 1.0 : -1.0);
  float speed = speedScale * (0.28 + h1 * 0.44);
  float cycle = uTime * speed + h2 * 11.7;
  float cycleIdx = floor(cycle);
  float prog = fract(cycle);

  // Per-cycle stochastic gating so not all fibres fire simultaneously
  float cycleGate = hash(vec2(seed, cycleIdx));
  float isActive = smoothstep(actThresh - 0.12, actThresh + 0.08, cycleGate);
  if (isActive < 0.01) return 0.0;

  float headPos = dir > 0.0 ? prog : (1.0 - prog);
  float behind = dir > 0.0 ? (headPos - rNorm) : (rNorm - headPos);

  float head = exp(-pow((rNorm - headPos) * 34.0, 2.0));
  float trail = smoothstep(0.24, 0.0, behind) * step(0.0, behind) * 0.58;
  float edgeEnv = smoothstep(0.0, 0.07, prog) * smoothstep(1.0, 0.85, prog);
  return (head + trail) * isActive * edgeEnv;
}

void main() {
  vec2 centered = (vUv - 0.5) * 2.0;
  float r = length(centered);
  float angle = atan(centered.y, centered.x);

  if (r > 1.0 || r < uPupilRadius * 0.94) {
    discard;
  }

  float warp = fbm(vec2(cos(angle) * 2.5, sin(angle) * 2.5) + r * 3.4 + uTime * 0.025);
  float warpedAngle = angle + (warp - 0.5) * 0.26;

  // Layer 1 & 2 — Fine radial fibres + secondary branching stroma
  float fibresFine = sin(warpedAngle * 165.0 + fbm(vec2(warpedAngle * 9.0, r * 14.0)) * 5.2);
  float fibresMed  = sin(warpedAngle * 64.0  + warp * 8.0);
  float fibresWide = cos(warpedAngle * 24.0  - r * 7.0 + warp * 3.5);

  float cryptNoise = fbm(vec2(cos(warpedAngle) * 5.4, sin(warpedAngle) * 5.4) * (1.1 + r * 2.4));
  float crypts = smoothstep(0.28, 0.76, cryptNoise);
  float fibreMask = clamp(0.46 + 0.28 * fibresFine + 0.22 * fibresMed + 0.14 * fibresWide, 0.0, 1.0);
  fibreMask *= mix(0.42, 1.32, crypts);

  float furrows = 0.92 + 0.08 * sin(r * 38.0 + warp * 4.0) * smoothstep(0.55, 0.92, r);
  float collaretteRadius = 0.41 + (warp - 0.5) * 0.08 + 0.018 * sin(angle * 11.0 + uTime * 0.3);
  float collarette = exp(-pow((r - collaretteRadius) * 14.0, 2.0));

  vec3 effectivePrimary = mix(uPrimary, nexusSectorColor(angle, r, warp), uNexusMix);
  float radialMix = smoothstep(uPupilRadius, 0.92, r);

  // Layer 4 — Subtle blue & soft violet subsurface illumination for depth
  vec3 deepViolet = vec3(0.14, 0.16, 0.44);
  vec3 stroma = mix(uSecondary * 0.72, effectivePrimary, radialMix * 0.88);
  stroma = mix(stroma, deepViolet, (1.0 - crypts) * 0.28 * (0.6 + 0.4 * uIntensity));
  stroma = mix(stroma, uSilver, smoothstep(0.68, 0.98, fibreMask) * 0.34);
  stroma = mix(stroma, uAccent, collarette * 0.78);
  stroma *= (0.42 + 0.88 * fibreMask) * furrows;

  float ao = clamp(0.75 + vElevation * 8.5, 0.45, 1.25);
  stroma *= ao;

  float ridgeHighlight = smoothstep(0.76, 0.99, fibreMask) * (0.28 + uIntensity * 0.24 * uNeuralMix);
  stroma += mix(uSilver, effectivePrimary, 0.55) * ridgeHighlight * 0.42;

  // Layer 3 — Biological radial fibre-following neural impulses (NO circular rings)
  float rNorm = clamp((r - uPupilRadius) / max(0.05, 0.97 - uPupilRadius), 0.0, 1.0);
  float aNorm = warpedAngle + 3.14159265;
  float fibreId = floor(aNorm * 14.0);        // ~88 primary radial fibre pathways
  float clusterId = floor(fibreId / 3.0);      // Neighboring synchronized clusters
  float subFibreId = floor(aNorm * 34.0);      // ~213 secondary branching strands

  float speedScale = max(0.35, uSpeed);
  float actBoost = clamp(uIntensity * 0.36 + uWaveIntensity * 0.32, 0.0, 0.78);
  float actThresh = clamp(0.84 - actBoost, 0.14, 0.88);

  // Primary fibre pulse + occasional synchronized cluster pulse + outer branching spark
  float pMain = fibreImpulse(rNorm, fibreId, speedScale, actThresh, 0.0);
  float pCluster = fibreImpulse(rNorm, clusterId + 100.0, speedScale * 0.85, clamp(actThresh + 0.12, 0.2, 0.92), uWaveDirection) * 0.65;
  float pBranch = fibreImpulse(rNorm, subFibreId + 300.0, speedScale * 1.25, clamp(actThresh + 0.06, 0.18, 0.90), 1.0)
                * smoothstep(0.28, 0.62, rNorm) * 0.75;

  // Triggered event surge travels asynchronously along individual fibres (staggered by fibre hash)
  float surgeGate = smoothstep(0.20, 0.75, hash1(fibreId * 3.7 + floor(uTime * 0.25)));
  float localWave = clamp(uWaveProgress + (hash1(fibreId * 5.1) - 0.5) * 0.36, 0.0, 1.0);
  float waveTarget = uWaveDirection > 0.0 ? localWave : (1.0 - localWave);
  float surgeBehind = uWaveDirection > 0.0 ? (waveTarget - rNorm) : (rNorm - waveTarget);
  float surgePulse = (exp(-pow((rNorm - waveTarget) * 24.0, 2.0)) + smoothstep(0.22, 0.0, surgeBehind) * step(0.0, surgeBehind) * 0.55)
                   * uWaveIntensity * surgeGate * 0.95;

  // Lock all light strictly onto the curved radial iris fibre conduits
  float fibreConduit = smoothstep(0.42, 0.90, fibreMask);
  float totalImpulse = (pMain + pCluster + pBranch + surgePulse) * fibreConduit * uNeuralMix;

  float goldChance = step(0.76, hash1(fibreId * 19.1));
  vec3 impulseColor = mix(mix(effectivePrimary, vec3(0.88, 0.96, 1.0), 0.45), uAccent, goldChance * 0.75);
  if (uErrorMode > 0.5) {
    // Localized amber/red sparks along fibre pathways instead of full-iris ring flicker
    impulseColor = mix(vec3(0.98, 0.24, 0.14), vec3(0.98, 0.62, 0.16), hash1(subFibreId));
  }
  stroma += impulseColor * totalImpulse * 1.25;

  // Layer 5 — Outer iris boundary localized energy fluctuations responding to fibre activity
  float limbusZone = exp(-pow((r - 0.91) * 18.0, 2.0));
  float limbusFluct = (0.25 + 0.75 * noise(vec2(aNorm * 6.0, uTime * 0.8))) * (pMain + pBranch + surgePulse);
  stroma += effectivePrimary * limbusZone * limbusFluct * 0.55 * uNeuralMix;

  float limbal = smoothstep(1.0, 0.83, r);
  float innerShadow = smoothstep(uPupilRadius * 0.94, uPupilRadius + 0.06, r);
  stroma *= limbal * mix(0.20, 1.0, innerShadow);

  float alpha = smoothstep(0.0, 0.15, uReveal - r * 0.45);
  gl_FragColor = vec4(stroma * (0.72 + uIntensity * 0.30 * uNeuralMix), alpha);
}
