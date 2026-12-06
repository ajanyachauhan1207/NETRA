uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform float uSpeed;
uniform float uWaveProgress;
uniform float uWaveIntensity;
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
  float pulsePos = fract(uTime * uSpeed * 0.45 - d * 0.35);
  float pulse = exp(-pow((d - pulsePos) * 9.5, 2.0));

  float sparkPos = fract(uTime * uSpeed * 0.9 + 0.37);
  float spark = exp(-pow((d - sparkPos) * 15.0, 2.0)) * 0.65;

  float waveHit = exp(-pow((d - uWaveProgress) * 8.0, 2.0)) * uWaveIntensity;

  float glow = 0.20 + pulse * (0.72 + uIntensity * 0.62) + spark + waveHit * 1.2;
  vec3 baseCol = mix(uPrimary, nexusCol(vPos), uNexusMix);
  vec3 col = mix(baseCol, uAccent, clamp(pulse * 0.48 + waveHit * 0.65, 0.0, 1.0));

  float edgeFade = smoothstep(0.0, 0.06, d) * smoothstep(1.0, 0.88, d);
  gl_FragColor = vec4(col * glow * 1.3, clamp(glow * edgeFade * uNeuralMix, 0.0, 0.92));
}
