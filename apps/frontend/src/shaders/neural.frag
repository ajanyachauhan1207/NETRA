uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform float uSpeed;
uniform float uWaveProgress;
uniform float uWaveIntensity;

varying vec2 vUv;

void main() {
  // vUv.x = normalized distance along dendrite branch (0 = root near pupil, 1 = tip)
  float d = vUv.x;

  // Directional electrical pulse travelling from root -> tip
  float pulsePos = fract(uTime * uSpeed * 0.45 - d * 0.35);
  float pulse = exp(-pow((d - pulsePos) * 9.5, 2.0));

  // Secondary rapid micro-spark
  float sparkPos = fract(uTime * uSpeed * 0.9 + 0.37);
  float spark = exp(-pow((d - sparkPos) * 15.0, 2.0)) * 0.7;

  // External wave surge illumination
  float waveHit = exp(-pow((d - uWaveProgress) * 8.0, 2.0)) * uWaveIntensity;

  float glow = 0.22 + pulse * (0.75 + uIntensity * 0.65) + spark + waveHit * 1.25;
  vec3 col = mix(uPrimary, uAccent, clamp(pulse * 0.55 + waveHit * 0.7, 0.0, 1.0));

  float edgeFade = smoothstep(0.0, 0.06, d) * smoothstep(1.0, 0.88, d);
  gl_FragColor = vec4(col * glow * 1.35, clamp(glow * edgeFade, 0.08, 0.95));
}
