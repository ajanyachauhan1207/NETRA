uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uDeepTrough;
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
uniform float uNebulaMix;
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

vec3 aetherNebulaColor(float angle, float r, float warp) {
  float flow = fbm(vec2(cos(angle) * 2.1 + r * 1.5, sin(angle) * 2.1 - warp * 2.2) + uTime * 0.025);
  vec3 cTeal     = vec3(0.027, 0.337, 0.353); // #07565A
  vec3 cCyan     = vec3(0.086, 0.549, 0.604); // #168C9A
  vec3 cSapphire = vec3(0.278, 0.494, 0.682); // #477EAE
  vec3 cLavender = vec3(0.545, 0.475, 0.663); // #8B79A9
  vec3 cRose     = vec3(0.847, 0.475, 0.522); // #D87985
  vec3 cEmber    = vec3(0.780, 0.357, 0.212); // #C75B36

  float s = fract((angle + 3.14159265) / 6.2831853 + warp * 0.45 + flow * 0.35);
  vec3 col = mix(cTeal, cCyan, smoothstep(0.0, 0.28, s));
  col = mix(col, cSapphire, smoothstep(0.24, 0.50, s));
  col = mix(col, cLavender, smoothstep(0.46, 0.72, s));
  col = mix(col, cRose, smoothstep(0.68, 0.86, s) * 0.75);
  col = mix(col, cEmber, smoothstep(0.82, 0.96, s) * 0.65);
  return mix(col, cCyan, smoothstep(0.55, 0.85, flow) * 0.45);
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

// Traceable biological impulse along a single radial fibre:
// returns vec3(leadingCore, softGlowAndTrail, afterglow)
vec3 fibreImpulseDetail(float rNorm, float seed, float speedScale, float actThresh, float dirPref) {
  float h1 = hash1(seed * 13.7 + 1.3);
  float h2 = hash1(seed * 29.3 + 7.1);
  float h3 = hash1(seed * 47.9 + 3.9);

  float dir = dirPref != 0.0 ? dirPref : (h3 > 0.22 ? 1.0 : -1.0);
  float speed = speedScale * (0.26 + h1 * 0.42);
  float cycle = uTime * speed + h2 * 13.3;
  float cycleIdx = floor(cycle);
  float prog = fract(cycle);

  float cycleGate = hash(vec2(seed, cycleIdx));
  float isActive = smoothstep(actThresh - 0.10, actThresh + 0.08, cycleGate);
  if (isActive < 0.01) return vec3(0.0);

  float headPos = dir > 0.0 ? prog : (1.0 - prog);
  float behind = dir > 0.0 ? (headPos - rNorm) : (rNorm - headPos);

  float core = exp(-pow((rNorm - headPos) * 44.0, 2.0));
  float halo = exp(-pow((rNorm - headPos) * 16.0, 2.0)) * 0.55;
  float trail = smoothstep(0.26, 0.0, behind) * step(0.0, behind) * 0.65;
  float afterglow = smoothstep(0.65, 0.0, behind) * step(0.0, behind) * 0.18;
  float edgeEnv = smoothstep(0.0, 0.06, prog) * smoothstep(1.0, 0.86, prog);
  return vec3(core, halo + trail, afterglow) * isActive * edgeEnv;
}

float computeFibreHeight(float warpedAngle, float r, float warp) {
  float fFine = sin(warpedAngle * 165.0 + fbm(vec2(warpedAngle * 9.0, r * 14.0)) * 5.2);
  float fMed  = sin(warpedAngle * 64.0  + warp * 8.0);
  float fWide = cos(warpedAngle * 24.0  - r * 7.0 + warp * 3.5);
  float cryptNoise = fbm(vec2(cos(warpedAngle) * 5.4, sin(warpedAngle) * 5.4) * (1.1 + r * 2.4));
  float crypts = smoothstep(0.25, 0.78, cryptNoise);
  float m = clamp(0.46 + 0.28 * fFine + 0.22 * fMed + 0.14 * fWide, 0.0, 1.0);
  return m * mix(0.36, 1.38, crypts);
}

void main() {
  vec2 centered = (vUv - 0.5) * 2.0;
  float r = length(centered);
  float angle = atan(centered.y, centered.x);

  if (r > 1.0 || r < uPupilRadius * 0.92) {
    discard;
  }

  float warp = fbm(vec2(cos(angle) * 2.5, sin(angle) * 2.5) + r * 3.4 + uTime * 0.02);
  float warpedAngle = angle + (warp - 0.5) * 0.28;

  // Layer A/B/C 3D height & finite-difference normal for raised fibre shadows + specular catchlights
  float hC = computeFibreHeight(warpedAngle, r, warp);
  float hA = computeFibreHeight(warpedAngle + 0.012, r, warp);
  float hR = computeFibreHeight(warpedAngle, r + 0.008, warp);
  float dAng = (hA - hC) * 4.2;
  float dRad = (hR - hC) * 2.5;

  vec2 radDir = normalize(centered + vec2(1e-5));
  vec2 tanDir = vec2(-radDir.y, radDir.x);
  vec3 microNormal = normalize(vNormal - tanDir.x * vec3(dAng, 0.0, 0.0) - vec3(tanDir * dAng + radDir * dRad, 0.0) * 0.45);
  vec3 lightDir = normalize(vec3(0.45, 0.52, 0.85));
  vec3 viewDir = vec3(0.0, 0.0, 1.0);
  vec3 halfVec = normalize(lightDir + viewDir);

  float diffuse = clamp(dot(microNormal, lightDir), 0.35, 1.25);
  float spec = pow(max(dot(microNormal, halfVec), 0.0), 28.0) * 0.34;

  // Deep recessed stroma troughs (Layer C) + raised anterior fibres (Layer A)
  float deepTroughAO = smoothstep(0.15, 0.85, hC);
  float furrows = 0.90 + 0.10 * sin(r * 38.0 + warp * 4.0) * smoothstep(0.55, 0.92, r);
  float collaretteRadius = 0.41 + (warp - 0.5) * 0.08 + 0.018 * sin(angle * 11.0 + uTime * 0.28);
  float collarette = exp(-pow((r - collaretteRadius) * 13.5, 2.0));

  vec3 effectivePrimary = mix(uPrimary, aetherNebulaColor(angle, r, warp), uNebulaMix * 0.92);
  effectivePrimary = mix(effectivePrimary, nexusSectorColor(angle, r, warp), uNexusMix);
  float radialMix = smoothstep(uPupilRadius, 0.90, r);

  vec3 stroma = mix(uSecondary * 0.85, effectivePrimary, radialMix * 0.95);
  stroma = mix(uDeepTrough * 0.85, stroma, deepTroughAO);
  stroma = mix(stroma, uSilver, smoothstep(0.62, 0.96, hC) * 0.44);
  stroma = mix(stroma, uAccent, collarette * 0.94);
  stroma *= (0.36 + 1.06 * hC) * furrows * diffuse;
  stroma *= clamp(0.74 + vElevation * 9.5, 0.44, 1.35);
  stroma += mix(uSilver, effectivePrimary, 0.35) * spec * 1.20 * smoothstep(0.50, 0.95, hC);

  // Layer B + Traceable Neural Impulses
  float rNorm = clamp((r - uPupilRadius) / max(0.05, 0.97 - uPupilRadius), 0.0, 1.0);
  float aNorm = warpedAngle + 3.14159265;
  float fibreId = floor(aNorm * 13.0);
  float clusterId = floor(fibreId / 3.0);
  float subFibreId = floor(aNorm * 32.0);

  float speedScale = max(0.35, uSpeed);
  float actBoost = clamp(uIntensity * 0.34 + uWaveIntensity * 0.30, 0.0, 0.76);
  float actThresh = clamp(0.84 - actBoost, 0.14, 0.88);

  vec3 pMain = fibreImpulseDetail(rNorm, fibreId, speedScale, actThresh, 0.0);
  vec3 pCluster = fibreImpulseDetail(rNorm, clusterId + 100.0, speedScale * 0.85, clamp(actThresh + 0.12, 0.2, 0.92), uWaveDirection) * 0.65;
  vec3 pBranch = fibreImpulseDetail(rNorm, subFibreId + 300.0, speedScale * 1.25, clamp(actThresh + 0.06, 0.18, 0.90), 1.0)
               * smoothstep(0.28, 0.62, rNorm) * 0.78;

  // Triggered event surge staggered along individual fibres
  float surgeGate = smoothstep(0.22, 0.78, hash1(fibreId * 3.7 + floor(uTime * 0.25)));
  float localWave = clamp(uWaveProgress + (hash1(fibreId * 5.1) - 0.5) * 0.36, 0.0, 1.0);
  float waveTarget = uWaveDirection > 0.0 ? localWave : (1.0 - localWave);
  float surgeBehind = uWaveDirection > 0.0 ? (waveTarget - rNorm) : (rNorm - waveTarget);
  float surgeCore = exp(-pow((rNorm - waveTarget) * 32.0, 2.0)) * uWaveIntensity * surgeGate;
  float surgeTrail = smoothstep(0.24, 0.0, surgeBehind) * step(0.0, surgeBehind) * 0.55 * uWaveIntensity * surgeGate;

  // Subtle background dimming around inactive fibres when high-intensity signals fire for readability
  float signalStrength = (pMain.x + pMain.y + pCluster.x + pBranch.x + surgeCore);
  float bgDim = mix(1.0, 0.76, clamp(uIntensity * 0.25, 0.0, 0.24) * (1.0 - clamp(signalStrength, 0.0, 1.0)));
  stroma *= bgDim;

  // Embedded occlusion: neural signals dim slightly when dipping beneath thick anterior ridges
  float fibreConduit = smoothstep(0.38, 0.90, hC);
  float coreSum = (pMain.x + pCluster.x + pBranch.x + surgeCore) * fibreConduit * uNeuralMix;
  float trailSum = (pMain.y + pCluster.y + pBranch.y + surgeTrail) * fibreConduit * uNeuralMix;
  float afterSum = (pMain.z + pCluster.z + pBranch.z) * fibreConduit * uNeuralMix;

  float goldChance = step(0.74, hash1(fibreId * 19.1));
  vec3 coreWhite = vec3(1.0, 0.96, 0.88);
  vec3 glowCol = mix(effectivePrimary, uAccent, goldChance * 0.72);
  if (uErrorMode > 0.5) {
    glowCol = mix(vec3(0.88, 0.32, 0.22), vec3(0.95, 0.62, 0.14), hash1(subFibreId));
    coreWhite = vec3(1.0, 0.86, 0.68);
  }

  stroma += glowCol * (trailSum * 1.35 + afterSum * 0.72);
  stroma += coreWhite * coreSum * 2.15;

  // Layer 5 — Outer iris boundary localized energy fluctuations
  float limbusZone = exp(-pow((r - 0.91) * 18.0, 2.0));
  float limbusFluct = (0.25 + 0.75 * noise(vec2(aNorm * 6.0, uTime * 0.8))) * (coreSum + trailSum);
  stroma += effectivePrimary * limbusZone * limbusFluct * 0.50;

  float limbal = smoothstep(1.0, 0.83, r);
  float innerShadow = smoothstep(uPupilRadius * 0.92, uPupilRadius + 0.065, r);
  stroma *= limbal * mix(0.16, 1.0, innerShadow);

  float alpha = smoothstep(0.0, 0.15, uReveal - r * 0.45);
  gl_FragColor = vec4(stroma * (0.74 + uIntensity * 0.28 * uNeuralMix), alpha);
}
