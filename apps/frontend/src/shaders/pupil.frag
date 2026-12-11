uniform float uTime;
uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uIntensity;
uniform vec2 uGaze;

varying vec2 vUv;

float hashP(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noiseP(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hashP(i), hashP(i + vec2(1.0, 0.0)), u.x),
    mix(hashP(i + vec2(0.0, 1.0)), hashP(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

void main() {
  // Subtle parallax shift for optical aperture depth
  vec2 c = (vUv - 0.5) * 2.0;
  float r = length(c);
  if (r > 1.0) discard;

  float angle = atan(c.y, c.x);
  vec2 deepC = c - uGaze * 0.14 * (1.0 - r);
  float rDeep = length(deepC);

  // Inner Layer 1: organic irregular golden/amber radial pupillary ruff filaments at boundary
  float ruffNoise = noiseP(vec2(cos(angle) * 6.0, sin(angle) * 6.0) + r * 4.0);
  float microEdge = (ruffNoise - 0.5) * 0.028;
  float filaments = sin(angle * 82.0 + ruffNoise * 5.6) * 0.5 + 0.5;
  float boundaryBand = smoothstep(0.74 + microEdge, 0.99, r) * smoothstep(1.0, 0.92, r);
  vec3 warmHoney = mix(uAccent, vec3(0.92, 0.68, 0.28), 0.45);
  vec3 ruffCol = mix(vec3(0.02, 0.02, 0.03), warmHoney * (0.72 + uIntensity * 0.25), filaments * boundaryBand * 0.78);

  // Inner Layer 2: recessed concave bowl with AO & subtle boundary specular reflection
  float bowlAO = smoothstep(1.0, 0.35, r);
  vec3 bowlCol = mix(vec3(0.02, 0.03, 0.045), vec3(0.004, 0.006, 0.01), bowlAO);
  float rimRefl = exp(-pow((r - 0.90) * 18.0, 2.0)) * (0.3 + 0.7 * max(0.0, sin(angle - 0.8))) * 0.14;

  // Inner Layer 3: deep central abyss with faint warm-teal & amber internal reflections
  float abyssDark = smoothstep(0.65, 0.05, rDeep);
  vec3 internalRefl = mix(uPrimary, warmHoney, 0.38) * exp(-pow((rDeep - 0.38) * 5.0, 2.0)) * (0.045 + uIntensity * 0.045);
  float gatewayPulse = smoothstep(0.72, 0.98, r) * pow(max(0.0, sin(angle * 12.0 - uTime * 1.6)), 8.0) * (0.14 + uIntensity * 0.22);

  vec3 col = bowlCol + ruffCol + internalRefl + mix(uPrimary, warmHoney, 0.35) * (rimRefl + gatewayPulse * 0.38);
  col *= mix(1.0, 0.25, abyssDark);

  gl_FragColor = vec4(col, 1.0);
}
