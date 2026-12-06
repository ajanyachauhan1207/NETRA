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
  float seed = vUv.y; // Per-pathway randomized phase offset

  // Controlled randomized electrical pulses along individual pathways
  float pulsePos = fract(uTime * uSpeed * (0.38 + seed * 0.18) + seed * 1.7);
  float pulse = exp(-pow((d - pulsePos) * 10.0, 2.0));

  float sparkPos = fract(uTime * uSpeed * 0.85 + seed * 3.1);
  float spark = exp(-pow((d - sparkPos) * 16.0, 2.0)) * 0.65;

  // Bidirectional wave illumination (inward on request, outward on response)
  float waveTarget = uWaveDirection > 0.0 ? uWaveProgress : (1.0 - uWaveProgress);
  float waveHit = exp(-pow((d - waveTarget) * 8.5, 2.0)) * uWaveIntensity;

  float glow = 0.18 + pulse * (0.72 + uIntensity * 0.65) + spark + waveHit * 1.3;
  vec3 baseCol = mix(uPrimary, nexusCol(vPos), uNexusMix);
  vec3 col = mix(baseCol, uAccent, clamp(pulse * 0.45 + waveHit * 0.7, 0.0, 1.0));

  float edgeFade = smoothstep(0.0, 0.06, d) * smoothstep(1.0, 0.88, d);
  gl_FragColor = vec4(col * glow * 1.3, clamp(glow * edgeFade * uNeuralMix, 0.0, 0.94));
}
