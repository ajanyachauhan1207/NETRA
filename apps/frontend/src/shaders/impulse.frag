uniform float uTime;
uniform vec3 uColor;
uniform float uIntensity;
uniform float uProgress;

varying vec2 vUv;

void main() {
  vec2 c = (vUv - 0.5) * 2.0;
  float r = length(c);
  if (r > 1.0) discard;

  float ring = exp(-pow((r - uProgress) * 16.0, 2.0));
  float fade = (1.0 - uProgress) * uIntensity;
  float alpha = ring * fade * 0.85;
  gl_FragColor = vec4(uColor * (1.2 + ring), alpha);
}
