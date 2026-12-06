uniform float uTime;
uniform float uPixelRatio;
uniform float uParticleSize;
uniform vec2 uPointer;
uniform vec2 uPointerVel;
uniform float uPointerSpeed;
uniform float uPointerActive;
uniform float uInteractionRadius;
uniform float uAttractStrength;
uniform float uRepulseStrength;
uniform float uFlowIntensity;
uniform float uTurbulence;
uniform float uVortexStrength;
uniform float uNeuralIntensity;
uniform float uReveal;
uniform vec4 uPulse0;
uniform vec4 uPulse1;
uniform vec4 uPulse2;
uniform vec4 uPulse3;

attribute float aSize;
attribute float aSeed;
attribute float aLayer; // 0.0 = bg, 0.5 = mid, 1.0 = fg
attribute float aTone;  // 0..1 colour variation (cyan/ice/ocean/white/gold)

varying float vAngle;
varying float vAlpha;
varying float vTone;
varying float vEnergy;
varying float vErrorMix;

// Smooth 2D curl-like flow field
vec2 flowField(vec2 p, float t, float seed) {
  float a = sin(p.x * 0.85 + t * 0.24 + seed * 0.7) + cos(p.y * 0.92 - t * 0.19);
  float b = cos(p.x * 0.78 - t * 0.21) - sin(p.y * 0.88 + t * 0.26 + seed * 0.5);
  return vec2(a, b) * 0.5;
}

vec2 applyPulse(vec2 pos, vec4 pulse, out float energy, out float errMix) {
  energy = 0.0;
  errMix = 0.0;
  if (pulse.z <= 0.0 || pulse.z >= 1.0) return vec2(0.0);

  float prog = pulse.z;
  float kind = pulse.w; // 0=radial, 1=attract, 2=stream->iris, 3=sync, 4=error
  vec2 delta = pos - pulse.xy;
  float dist = length(delta) + 0.0001;
  vec2 dir = delta / dist;

  if (kind < 0.5 || kind > 3.5) {
    // Radial or Error ripple
    float ringR = prog * 3.8;
    float band = exp(-pow((dist - ringR) * 2.4, 2.0)) * (1.0 - prog);
    energy = band;
    if (kind > 3.5) errMix = band;
    return dir * band * 0.42;
  } else if (kind < 1.5) {
    // Model click attraction + gentle pull toward origin
    float band = exp(-dist * 0.85) * (1.0 - prog);
    energy = band * 1.1;
    return -dir * band * 0.45 + normalize(-pos + vec2(0.0001)) * band * 0.25;
  } else if (kind < 2.5) {
    // Directional stream from CommandBar/Sidebar toward central iris (0,0)
    vec2 toIris = normalize(-pulse.xy + vec2(0.0001));
    vec2 waveCenter = mix(pulse.xy, vec2(0.0), prog);
    float dWave = length(pos - waveCenter);
    float band = exp(-dWave * 1.15) * (1.0 - prog * 0.5);
    energy = band * 1.25;
    return toIris * band * 0.55;
  } else {
    // Synchronized completion pulse radiating from central iris
    float d0 = length(pos);
    float band = exp(-pow((d0 - prog * 4.2) * 1.9, 2.0)) * (1.0 - prog);
    energy = band * 1.3;
    return dir * band * 0.28;
  }
}

void main() {
  vec3 pos = position;
  float layerScale = mix(0.45, 1.35, aLayer);
  float t = uTime * mix(0.45, 1.05, aLayer);

  // Autonomous fluid currents + subtle vortex around central iris
  vec2 flow = flowField(pos.xy, t, aSeed) * uFlowIntensity;
  float rCenter = length(pos.xy) + 0.001;
  vec2 tangent = vec2(-pos.y, pos.x) / rCenter;
  vec2 vortex = tangent * (uVortexStrength / (0.6 + rCenter * 0.45));
  vec2 turb = vec2(sin(t * 1.7 + aSeed * 12.0), cos(t * 1.5 + aSeed * 9.0)) * uTurbulence * 0.14;

  vec2 disp = (flow + vortex + turb) * layerScale;

  // Cursor fluid physics: slow = gentle attraction + wake, fast = smooth repulsion wave
  float cursorEnergy = 0.0;
  if (uPointerActive > 0.5) {
    vec2 toP = uPointer - pos.xy;
    float d = length(toP) + 0.0001;
    float radius = uInteractionRadius * mix(0.7, 1.3, aLayer) * (1.0 + min(1.0, uPointerSpeed * 0.12));
    if (d < radius) {
      float falloff = smoothstep(radius, 0.0, d);
      vec2 dir = toP / d;
      float fastMix = smoothstep(1.2, 4.8, uPointerSpeed);
      vec2 attract = dir * uAttractStrength * falloff * (1.0 - fastMix);
      vec2 repulse = -dir * uRepulseStrength * falloff * fastMix * (0.6 + min(1.4, uPointerSpeed * 0.22));
      vec2 wake = clamp(uPointerVel * 0.045, vec2(-0.55), vec2(0.55)) * falloff;
      disp += (attract + repulse + wake) * layerScale;
      cursorEnergy = falloff * (0.45 + fastMix * 0.85);
    }
  }

  // Interactive click / model / command pulses
  float e0, e1, e2, e3;
  float err0, err1, err2, err3;
  disp += applyPulse(pos.xy, uPulse0, e0, err0);
  disp += applyPulse(pos.xy, uPulse1, e1, err1);
  disp += applyPulse(pos.xy, uPulse2, e2, err2);
  disp += applyPulse(pos.xy, uPulse3, e3, err3);

  pos.xy += disp;

  // Keep central iris interior uncluttered so particles frame & connect with the eye
  float rAfter = length(pos.xy);
  if (rAfter < 1.56) {
    pos.xy = normalize(pos.xy + vec2(0.0001)) * 1.56;
  }

  // Subtle 3D cursor parallax per depth layer
  pos.xy += uPointer * (0.04 * (aLayer - 0.35));

  vAngle = atan(disp.y + 0.0001, disp.x + 0.0001);
  vTone = aTone;
  vEnergy = clamp(cursorEnergy + e0 + e1 + e2 + e3 + uNeuralIntensity * 0.15, 0.0, 1.5);
  vErrorMix = clamp(err0 + err1 + err2 + err3, 0.0, 1.0);

  float depthAlpha = mix(0.24, 0.72, aLayer);
  vAlpha = depthAlpha * (0.75 + vEnergy * 0.5) * uReveal;

  vec4 mvPosition = modelViewMatrix * vec4(pos, 1.0);
  gl_PointSize = aSize * uParticleSize * layerScale * uPixelRatio * (1.0 + vEnergy * 0.45) * (4.6 / max(1.0, -mvPosition.z));
  gl_Position = projectionMatrix * mvPosition;
}
