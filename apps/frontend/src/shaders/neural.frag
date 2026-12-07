uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform float uSpeed;
uniform float uWaveProgress;
uniform float uWaveIntensity;
uniform float uWaveDirection;
uniform float uNexusMix;
uniform float uNeuralMix;

varying vec2 vUv;
varying vec3 vPos;

float hashN(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float hash1N(float n) {
  return fract(sin(n * 127.1 + 31.7) * 43758.5453123);
}

vec3 nexusCol(vec3 p) {
  float ang = atan(p.y, p.x);
  float s = fract((ang + uTime * 0.22) / 6.2831853);
  vec3 cCyan   = vec3(0.05, 0.85, 1.0);
  vec3 cViolet = vec3(0.65, 0.32, 0.98);
  vec3 cGold   = vec3(0.98, 0.74, 0.25);
  vec3 cEmer   = vec3(0.18, 0.88, 0.54);
  if (s < 0.25) return mix(cCyan, cViolet, s * 4.0);
  if (s < 0.50) return mix(cViolet, cGold, (s - 0.25) * 4.0);
  if (s < 0.75) return mix(cGold, cEmer, (s - 0.50) * 4.0);
  return mix(cEmer, cCyan, (s - 0.75) * 4.0);
}

void main() {
  if (uNeuralMix < 0.02) discard;

  float d = vUv.x;
  float seed = vUv.y;
  float h1 = hash1N(seed * 73.1 + 2.3);
  float h2 = hash1N(seed * 137.9 + 5.7);
  float h3 = hash1N(seed * 211.3 + 9.1);

  // Bidirectional per-pathway propagation (~25% inward, ~75% outward)
  float dir = h3 > 0.25 ? 1.0 : -1.0;
  float speed = max(0.3, uSpeed) * (0.30 + h1 * 0.45);
  float cycle = uTime * speed + h2 * 13.4;
  float cycleIdx = floor(cycle);
  float prog = fract(cycle);

  // Sparse activation gating scaled by NETRA neural intensity
  float actThresh = clamp(0.78 - uIntensity * 0.36 - uWaveIntensity * 0.28, 0.14, 0.85);
  float isActive = smoothstep(actThresh - 0.12, actThresh + 0.08, hashN(vec2(seed * 50.0, cycleIdx)));

  float headPos = dir > 0.0 ? prog : (1.0 - prog);
  float behind = dir > 0.0 ? (headPos - d) : (d - headPos);
  float lead = exp(-pow((d - headPos) * 26.0, 2.0));
  float trail = smoothstep(0.28, 0.0, behind) * step(0.0, behind) * 0.62;
  float pulse = (lead + trail) * isActive;

  // Secondary micro-spark on branches
  float sparkCycle = uTime * speed * 1.45 + h1 * 19.7;
  float sparkProg = fract(sparkCycle);
  float sparkHead = dir > 0.0 ? sparkProg : (1.0 - sparkProg);
  float spark = exp(-pow((d - sparkHead) * 32.0, 2.0)) * 0.55 * step(0.55, hashN(vec2(seed * 91.0, floor(sparkCycle))));

  // Asynchronous staggered event burst (NO uniform circular wave across pathways)
  float surgeGate = smoothstep(0.22, 0.78, h2);
  float localWave = clamp(uWaveProgress + (h1 - 0.5) * 0.42, 0.0, 1.0);
  float waveTarget = uWaveDirection > 0.0 ? localWave : (1.0 - localWave);
  float surgeBehind = uWaveDirection > 0.0 ? (waveTarget - d) : (d - waveTarget);
  float waveHit = (exp(-pow((d - waveTarget) * 20.0, 2.0)) + smoothstep(0.25, 0.0, surgeBehind) * step(0.0, surgeBehind) * 0.55)
                * uWaveIntensity * surgeGate * 1.15;

  float glow = 0.10 + pulse * (0.78 + uIntensity * 0.60) + spark + waveHit;
  vec3 baseCol = mix(uPrimary, nexusCol(vPos), uNexusMix);
  vec3 whiteBlue = vec3(0.90, 0.97, 1.0);
  vec3 col = mix(baseCol, whiteBlue, clamp(lead * isActive * 0.65, 0.0, 0.8));
  col = mix(col, uAccent, clamp((step(0.72, h1) * pulse * 0.7) + waveHit * 0.45, 0.0, 0.85));

  float edgeFade = smoothstep(0.0, 0.06, d) * smoothstep(1.0, 0.88, d);
  gl_FragColor = vec4(col * glow * 1.25, clamp(glow * edgeFade * uNeuralMix, 0.0, 0.92));
}
