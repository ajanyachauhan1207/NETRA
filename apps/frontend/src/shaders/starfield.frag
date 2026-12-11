uniform float uErrorDisturb;

varying float vAlpha;
varying float vColorMix;
varying float vLayer;
varying float vHalo;
varying float vTwinkle;

void main() {
  vec2 p = gl_PointCoord - 0.5;
  float r = length(p) * 2.0;
  if (r > 1.0) discard;

  // Layer D: restrained icy-blue/indigo interstellar dust wisps
  if (vLayer > 0.9) {
    float nebula = exp(-r * r * 3.4) * (1.0 - r);
    vec3 dustCol = mix(vec3(0.04, 0.09, 0.22), vec3(0.24, 0.38, 0.64), vColorMix);
    float a = nebula * vAlpha * 0.04;
    if (a < 0.002) discard;
    gl_FragColor = vec4(dustCol, a);
    return;
  }

  // Crisp pinpoint astronomical stars + restrained atmospheric halo (no giant blobs)
  float core = exp(-r * r * 18.0);
  float halo = exp(-r * r * 4.2) * (0.14 + vHalo * 0.36);
  float intensity = core + halo;

  // Natural astronomical blue-white, pale icy-blue, and warm-white starlight
  vec3 cWarmWhite = vec3(0.98, 0.96, 0.92);
  vec3 cIcyBlue   = vec3(0.68, 0.84, 1.00);
  vec3 cIndigoStar= vec3(0.55, 0.65, 0.94);
  vec3 col = mix(cIcyBlue, cWarmWhite, fract(vColorMix * 7.3));
  col = mix(col, cIndigoStar, smoothstep(0.65, 0.98, vColorMix) * 0.45);
  col += cWarmWhite * core * 0.38;

  if (uErrorDisturb > 0.01 && vColorMix > 0.82) {
    col = mix(col, vec3(0.88, 0.28, 0.22), uErrorDisturb * 0.65);
  }

  float alpha = clamp(intensity * vAlpha, 0.0, 0.94);
  if (alpha < 0.004) discard;
  gl_FragColor = vec4(col, alpha);
}
