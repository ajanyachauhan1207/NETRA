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

  // Inner Layer 1: intricate golden/obsidian radial pupillary ruff filaments at boundary
  float ruffNoise = noiseP(vec2(cos(angle) * 6.0, sin(angle) * 6.0) + r * 4.0);
  float filaments = sin(angle * 78.0 + ruffNoise * 5.0) * 0.5 + 0.5;
  float boundaryBand = smoothstep(0.76, 0.99, r) * smoothstep(1.0, 0.93, r);
  vec3 ruffCol = mix(vec3(0.02, 0.02, 0.03), uAccent * 0.65, filaments * boundaryBand * 0.72);

  // Inner Layer 2: recessed concave bowl with AO & subtle boundary specular reflection
  float bowlAO = smoothstep(1.0, 0.35, r);
  vec3 bowlCol = mix(vec3(0.02, 0.03, 0.05), vec3(0.004, 0.006, 0.012), bowlAO);
  float rimRefl = exp(-pow((r - 0.90) * 18.0, 2.0)) * (0.3 + 0.7 * max(0.0, sin(angle - 0.8))) * 0.12;

  // Inner Layer 3: deep central abyss with faint blue-violet internal reflections & incoming/outgoing sparks
  float abyssDark = smoothstep(0.65, 0.05, rDeep);
  vec3 internalRefl = mix(uPrimary, vec3(0.42, 0.28, 0.85), 0.55) * exp(-pow((rDeep - 0.38) * 5.0, 2.0)) * (0.04 + uIntensity * 0.04);
  float gatewayPulse = smoothstep(0.72, 0.98, r) * pow(max(0.0, sin(angle * 12.0 - uTime * 1.8)), 8.0) * (0.12 + uIntensity * 0.20);

  vec3 col = bowlCol + ruffCol + internalRefl + uPrimary * (rimRefl + gatewayPulse * 0.35);
  col *= mix(1.0, 0.25, abyssDark);

  gl_FragColor = vec4(col, 1.0);
}
