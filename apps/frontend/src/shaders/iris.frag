uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uAccent;
uniform vec3 uSilver;
uniform float uIntensity;
uniform float uWaveProgress;
uniform float uWaveIntensity;
uniform float uPupilRadius;
uniform float uErrorMode;
uniform float uNexusMix;
uniform float uNeuralMix;
uniform float uReveal;

varying vec2 vUv;
varying vec3 vPos;
varying vec3 vNormal;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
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

// Organic adaptive multicolour palette for NEXUS mode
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

void main() {
  vec2 centered = (vUv - 0.5) * 2.0;
  float r = length(centered);
  float angle = atan(centered.y, centered.x);

  if (r > 1.0 || r < uPupilRadius * 0.94) {
    discard;
  }

  // Natural anatomical irregularity & angular fibre warping
  float warp = fbm(vec2(cos(angle) * 2.5, sin(angle) * 2.5) + r * 3.4 + uTime * 0.025);
  float warpedAngle = angle + (warp - 0.5) * 0.26;

  // Multi-scale radial iris fibres + deep Fuchs' crypts
  float fibresFine = sin(warpedAngle * 165.0 + fbm(vec2(warpedAngle * 9.0, r * 14.0)) * 5.2);
  float fibresMed  = sin(warpedAngle * 64.0  + warp * 8.0);
  float fibresWide = cos(warpedAngle * 24.0  - r * 7.0 + warp * 3.5);

  float cryptNoise = fbm(vec2(cos(warpedAngle) * 5.4, sin(warpedAngle) * 5.4) * (1.1 + r * 2.4));
  float crypts = smoothstep(0.28, 0.76, cryptNoise);
  float fibreMask = clamp(0.46 + 0.28 * fibresFine + 0.22 * fibresMed + 0.14 * fibresWide, 0.0, 1.0);
  fibreMask *= mix(0.42, 1.32, crypts);

  // Contraction furrows near outer periphery
  float furrows = 0.92 + 0.08 * sin(r * 38.0 + warp * 4.0) * smoothstep(0.55, 0.92, r);

  // Organic wavy collarette ring
  float collaretteRadius = 0.41 + (warp - 0.5) * 0.08 + 0.018 * sin(angle * 11.0 + uTime * 0.3);
  float collarette = exp(-pow((r - collaretteRadius) * 14.0, 2.0));

  // Blend base colour (and NEXUS multicolour when active)
  vec3 effectivePrimary = mix(uPrimary, nexusSectorColor(angle, r, warp), uNexusMix);
  float radialMix = smoothstep(uPupilRadius, 0.92, r);
  vec3 stroma = mix(uSecondary * 0.72, effectivePrimary, radialMix * 0.88);
  stroma = mix(stroma, uSilver, smoothstep(0.68, 0.98, fibreMask) * 0.34);
  stroma = mix(stroma, uAccent, collarette * 0.78);
  stroma *= (0.42 + 0.88 * fibreMask) * furrows;

  // Anatomical ridge highlights (photorealistic even when neural effects are disabled)
  float ridgeHighlight = smoothstep(0.76, 0.99, fibreMask) * (0.28 + uIntensity * 0.25 * uNeuralMix);
  stroma += mix(uSilver, effectivePrimary, 0.55) * ridgeHighlight * 0.45;

  // Neural energy wave modulation (controlled by uNeuralMix)
  float waveRing = exp(-pow((r - uWaveProgress) * 12.0, 2.0)) * uWaveIntensity * uNeuralMix;
  stroma += mix(effectivePrimary, uAccent, 0.45) * waveRing * 1.05;

  // Error flicker modulation
  if (uErrorMode > 0.5) {
    float flicker = 0.74 + 0.26 * sin(uTime * 26.0 + r * 14.0);
    stroma *= flicker;
  }

  // Deep outer limbal ring & inner pupillary ruff shadow
  float limbal = smoothstep(1.0, 0.83, r);
  float innerShadow = smoothstep(uPupilRadius * 0.94, uPupilRadius + 0.06, r);
  stroma *= limbal * mix(0.22, 1.0, innerShadow);

  float alpha = smoothstep(0.0, 0.15, uReveal - r * 0.45);
  gl_FragColor = vec4(stroma * (0.72 + uIntensity * 0.32 * uNeuralMix), alpha);
}
