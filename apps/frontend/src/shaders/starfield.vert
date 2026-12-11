uniform float uTime;
uniform float uPixelRatio;
uniform float uSizeScale;
uniform vec2 uPointer;
uniform vec2 uPointerVel;
uniform float uPointerSpeed;
uniform float uPointerActive;
uniform float uInteractionRadius;
uniform float uNeuralIntensity;
uniform float uLuminosity;
uniform float uDriftSpeed;
uniform float uTrailStreak;
uniform float uSuccessWave;
uniform float uReducedMotion;
uniform float uReveal;

attribute vec4 aMeta;     // x=baseSize, y=layer(0=distant, 0.35=mid, 0.7=fg, 1.0=dust), z=brightness, w=colorMix(0..1)
attribute vec4 aTwinkle;  // x=freq, y=phase, z=amp, w=seed

varying float vAlpha;
varying float vColorMix;
varying float vLayer;
varying float vHalo;
varying float vTwinkle;

void main() {
  float baseSize = aMeta.x;
  float layer = aMeta.y;
  float brightness = aMeta.z;
  float cMix = aMeta.w;

  float freq = aTwinkle.x;
  float phase = aTwinkle.y;
  float amp = aTwinkle.z;
  float seed = aTwinkle.w;

  // Independent multi-harmonic smooth twinkling
  float tw = uReducedMotion > 0.5
    ? 1.0
    : 1.0 + amp * (0.65 * sin(uTime * freq + phase) + 0.35 * cos(uTime * freq * 1.63 + seed * 6.283));
  tw = clamp(tw, 0.35, 1.55);

  vec3 pos = position;

  // Subtle organic drift along the horizontal Milky Way band
  if (uReducedMotion < 0.5) {
    float driftRate = layer > 0.9 ? 0.045 : mix(0.004, 0.018, layer) * uDriftSpeed;
    pos.x += sin(uTime * driftRate + phase) * (layer > 0.9 ? 0.22 : 0.035) + uTrailStreak * layer * 0.08;
    pos.y += cos(uTime * driftRate * 0.8 + seed * 6.28) * (layer > 0.9 ? 0.14 : 0.025);
  }

  // Multi-layer 3D cursor parallax: distant stars barely move, foreground stars respond strongly
  float parallaxWeight = layer > 0.9 ? 0.06 : mix(0.035, 0.32, smoothstep(0.0, 0.75, layer));
  pos.xy -= uPointer * parallaxWeight;

  // Interactive cursor fluid displacement for nearby mid/foreground stars
  if (uPointerActive > 0.5 && layer > 0.2 && layer < 0.9) {
    vec2 toP = pos.xy - uPointer;
    float d = length(toP) + 0.001;
    float rad = uInteractionRadius * (0.85 + layer * 0.65);
    if (d < rad) {
      float falloff = smoothstep(rad, 0.0, d);
      vec2 dir = toP / d;
      vec2 swirl = vec2(-dir.y, dir.x);
      float push = (0.14 + min(0.28, uPointerSpeed * 0.035)) * falloff * layer;
      pos.xy += dir * push + swirl * push * 0.35 + clamp(uPointerVel * 0.02, vec2(-0.2), vec2(0.2)) * falloff;
    }
  }

  vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
  float dist = max(1.0, -mvPos.z);

  // Perspective-scaled point size with subtle twinkle micro-scale
  float ptSize = baseSize * uSizeScale * uPixelRatio * (7.2 / dist) * (0.92 + 0.08 * tw);
  gl_PointSize = clamp(ptSize, 0.75, layer > 0.9 ? 110.0 : 28.0);

  // Success ripple spreading outward through nearby stars
  float radialDist = length(pos.xy);
  float ripple = uSuccessWave > 0.01
    ? exp(-pow((radialDist - (1.0 - uSuccessWave) * 7.5) * 1.4, 2.0)) * uSuccessWave * 0.65
    : 0.0;

  vAlpha = brightness * tw * uReveal * (uLuminosity + uNeuralIntensity * 0.12 + ripple);
  vColorMix = cMix;
  vLayer = layer;
  vHalo = smoothstep(2.6, 5.2, baseSize);
  vTwinkle = tw;

  gl_Position = projectionMatrix * mvPos;
}
