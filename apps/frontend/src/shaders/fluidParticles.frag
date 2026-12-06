uniform vec3 uPrimary;
uniform vec3 uAccent;
uniform float uGlowIntensity;

varying float vAngle;
varying float vAlpha;
varying float vTone;
varying float vEnergy;
varying float vErrorMix;

void main() {
  // Rotate UV around center by particle velocity angle for elongated sand-grain orientation
  vec2 p = gl_PointCoord - 0.5;
  float c = cos(-vAngle);
  float s = sin(-vAngle);
  vec2 rp = vec2(p.x * c - p.y * s, p.x * s + p.y * c);

  // Irregular elongated crystalline sand grain (not a round dot)
  float grainShape = length(vec2(rp.x * 0.72, rp.y * 1.45));
  float facet = 1.0 - smoothstep(0.18, 0.48, grainShape);
  if (facet <= 0.01) discard;

  vec3 cCyan  = uPrimary;
  vec3 cIce   = vec3(0.72, 0.92, 1.0);
  vec3 cOcean = vec3(0.08, 0.34, 0.62);
  vec3 cGold  = uAccent;
  vec3 cError = vec3(0.95, 0.34, 0.18);

  vec3 col = mix(cOcean, cCyan, smoothstep(0.0, 0.6, vTone));
  col = mix(col, cIce, smoothstep(0.6, 0.88, vTone));
  col = mix(col, cGold, smoothstep(0.88, 1.0, vTone));
  col = mix(col, cIce, vEnergy * 0.35);
  col = mix(col, cError, vErrorMix);

  float coreGlint = smoothstep(0.28, 0.0, grainShape) * 0.45;
  float alpha = facet * vAlpha * uGlowIntensity;
  gl_FragColor = vec4(col * (0.85 + coreGlint + vEnergy * 0.45), clamp(alpha, 0.0, 0.9));
}
