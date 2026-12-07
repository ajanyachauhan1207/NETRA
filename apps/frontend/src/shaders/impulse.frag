uniform float uTime;
uniform vec3 uColor;
uniform float uIntensity;
uniform float uProgress;

varying vec2 vUv;

float hashI(float n) {
  return fract(sin(n * 127.1 + 31.7) * 43758.5453123);
}

void main() {
  vec2 c = (vUv - 0.5) * 2.0;
  float r = length(c);
  if (r > 0.98 || r < 0.25) discard;

  // Radial fibre-aligned volumetric light filaments (replaces concentric ring)
  float angle = atan(c.y, c.x) + sin(r * 5.0 + uTime * 0.25) * 0.12;
  float sectorId = floor((angle + 3.14159265) * 14.0);
  float h = hashI(sectorId * 17.3);
  float gate = smoothstep(0.35, 0.85, h);

  float strand = pow(max(0.0, cos((angle + 3.14159265) * 14.0)), 6.0);
  float localProg = clamp(uProgress + (h - 0.5) * 0.38, 0.0, 1.0);
  float behind = localProg - r;
  float filament = (exp(-pow((r - localProg) * 18.0, 2.0)) + smoothstep(0.24, 0.0, behind) * step(0.0, behind) * 0.45);

  float fade = (1.0 - uProgress) * uIntensity * gate;
  float alpha = strand * filament * fade * 0.52;
  gl_FragColor = vec4(uColor * (1.25 + filament * 0.6), alpha);
}
