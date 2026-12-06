uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform float uWaveProgress;
uniform float uWaveIntensity;
uniform float uPupilRadius;
uniform float uErrorMode;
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

void main() {
  vec2 centered = (vUv - 0.5) * 2.0;
  float r = length(centered);
  float angle = atan(centered.y, centered.x);

  // Outside iris disc or inside dynamic pupil
  if (r > 1.0 || r < uPupilRadius * 0.94) {
    discard;
  }

  // Irregular organic angular warping so fibres never look mechanical/symmetric
  float warp = fbm(vec2(cos(angle) * 2.4, sin(angle) * 2.4) + r * 3.1 + uTime * 0.03);
  float warpedAngle = angle + (warp - 0.5) * 0.24;

  // Hundreds of multi-scale radial iris fibres + crypt grooves
  float fibresFine = sin(warpedAngle * 145.0 + fbm(vec2(warpedAngle * 8.0, r * 12.0)) * 5.0);
  float fibresMed  = sin(warpedAngle * 58.0  + warp * 7.5);
  float fibresWide = cos(warpedAngle * 22.0  - r * 6.0 + warp * 3.0);

  float crypts = smoothstep(0.32, 0.78, fbm(vec2(cos(warpedAngle) * 5.0, sin(warpedAngle) * 5.0) * (1.2 + r * 2.2)));
  float fibreMask = clamp(0.45 + 0.28 * fibresFine + 0.22 * fibresMed + 0.14 * fibresWide, 0.0, 1.0);
  fibreMask *= mix(0.55, 1.25, crypts);

  // Organic wavy collarette ring around ~0.43 radius
  float collaretteRadius = 0.41 + (warp - 0.5) * 0.075 + 0.018 * sin(angle * 11.0 + uTime * 0.4);
  float collarette = exp(-pow((r - collaretteRadius) * 14.0, 2.0));

  // Inner stroma vs outer stroma colour blending
  float radialMix = smoothstep(uPupilRadius, 0.92, r);
  vec3 baseIris = mix(uSecondary * 0.65, uPrimary, radialMix * 0.85);
  baseIris = mix(baseIris, uAccent, collarette * 0.72);
  baseIris *= (0.45 + 0.85 * fibreMask);

  // Subtle specular highlights on raised fibre ridges
  float ridgeHighlight = smoothstep(0.75, 0.98, fibreMask) * (0.25 + uIntensity * 0.35);
  baseIris += uPrimary * ridgeHighlight * 0.55;

  // Travelling radial impulse wave
  float waveRing = exp(-pow((r - uWaveProgress) * 12.0, 2.0)) * uWaveIntensity;
  baseIris += mix(uPrimary, uAccent, 0.45) * waveRing * 1.1;

  // Error flicker modulation
  if (uErrorMode > 0.5) {
    float flicker = 0.7 + 0.3 * sin(uTime * 28.0 + r * 14.0);
    baseIris *= flicker;
  }

  // Deep limbal ring at outer edge + inner pupil border shadow
  float limbal = smoothstep(1.0, 0.84, r);
  float innerShadow = smoothstep(uPupilRadius * 0.94, uPupilRadius + 0.06, r);
  baseIris *= limbal * mix(0.25, 1.0, innerShadow);

  // Startup reveal mask
  float alpha = smoothstep(0.0, 0.15, uReveal - r * 0.45);
  gl_FragColor = vec4(baseIris * (0.65 + uIntensity * 0.45), alpha);
}
