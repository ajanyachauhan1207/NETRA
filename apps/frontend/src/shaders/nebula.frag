uniform float uTime;
uniform vec2 uPointer;
uniform float uPointerActive;
uniform float uLayerDepth; // 0.0=far, 0.5=mid, 1.0=near
uniform float uReducedMotion;
uniform float uReveal;
uniform float uLuminosity;
uniform float uErrorDisturb;

varying vec2 vUv;

float hashN(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noiseN(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hashN(i), hashN(i + vec2(1.0, 0.0)), u.x),
    mix(hashN(i + vec2(0.0, 1.0)), hashN(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float fbmN(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  mat2 rot = mat2(0.82, 0.57, -0.57, 0.82);
  for (int i = 0; i < 5; i++) {
    v += a * noiseN(p);
    p = rot * p * 2.04;
    a *= 0.5;
  }
  return v;
}

void main() {
  vec2 p = (vUv - 0.5) * vec2(3.6, 2.2);

  // Subtle gravitational bend around the central eye + gentle cursor distortion
  float rEye = length(p * vec2(1.1, 1.0)) + 0.001;
  p += normalize(p) * exp(-rEye * 2.8) * 0.06;
  if (uPointerActive > 0.5) {
    vec2 pNorm = uPointer * 0.14;
    vec2 delta = p - pNorm;
    float d = length(delta) + 0.001;
    p += vec2(-delta.y, delta.x) * exp(-d * 2.0) * (0.025 + uLayerDepth * 0.035);
  }

  float t = uReducedMotion > 0.5 ? 0.0 : uTime * (0.006 + uLayerDepth * 0.004);
  vec2 seedOff = vec2(uLayerDepth * 5.7, uLayerDepth * 9.3);

  // Prominent horizontal Milky Way galactic band with subtle organic tilt
  float bandTilt = p.y - p.x * 0.07 + sin(p.x * 0.7) * 0.06;
  float bandEnv = exp(-pow(bandTilt * 2.35, 2.0));
  float coreEnv = exp(-pow(bandTilt * 4.4, 2.0));

  float q1 = fbmN(vec2(p.x * 1.1 + t, p.y * 2.1 - t * 0.4) + seedOff);
  float q2 = fbmN(vec2(p.x * 1.8 - t * 0.6, p.y * 2.8 + q1 * 1.3) + seedOff * 1.3);
  float fineDust = fbmN(vec2(p.x * 3.4 + q2, p.y * 4.2 - q1));
  float darkRift = smoothstep(0.42, 0.72, fineDust) * coreEnv;

  // Authentic midnight-navy Milky Way palette (no pink, red, orange, or oversaturated purple)
  vec3 cVoid      = vec3(0.010, 0.020, 0.055); // deep blue-black space
  vec3 cMidnight  = vec3(0.028, 0.062, 0.145); // midnight navy
  vec3 cIndigo    = vec3(0.115, 0.185, 0.365); // subtle indigo cloud
  vec3 cIcyBlue   = vec3(0.320, 0.485, 0.720); // icy-blue galactic core
  vec3 cDustViolet= vec3(0.185, 0.195, 0.380); // restrained deep violet-indigo dust

  vec3 col = mix(cVoid, cMidnight, smoothstep(0.18, 0.72, q1 * 0.7 + bandEnv * 0.55));
  col = mix(col, cIndigo, bandEnv * smoothstep(0.35, 0.82, q2) * 0.78);
  col = mix(col, cDustViolet, bandEnv * smoothstep(0.55, 0.88, q1 * (1.0 - q2 * 0.3)) * 0.38);
  col = mix(col, cIcyBlue, coreEnv * smoothstep(0.45, 0.88, q1 * q2 * 1.6) * 0.62 * uLuminosity);

  // Dark interstellar dust rift carving through the horizontal galactic plane
  col = mix(col, cVoid * 0.55, darkRift * 0.72);

  // Restrained localized error disturbance (never recolors entire sky)
  if (uErrorDisturb > 0.01) {
    float errBand = exp(-pow((p.x + 0.8) * 1.8, 2.0)) * bandEnv * smoothstep(0.55, 0.85, q2);
    col += vec3(0.32, 0.07, 0.06) * errBand * uErrorDisturb;
  }

  float centerDist = length(p * vec2(0.75, 1.0));
  float centerCalm = smoothstep(0.16, 0.80, centerDist);
  float layerAlpha = mix(0.78, 0.28, uLayerDepth) * (0.45 + 0.55 * (bandEnv + centerCalm * 0.5)) * uReveal;

  gl_FragColor = vec4(col * (0.62 + 0.38 * centerCalm), clamp(layerAlpha, 0.0, 0.88));
}
