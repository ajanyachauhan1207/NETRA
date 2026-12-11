uniform float uTime;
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
uniform float uOrbitalSpeed;
uniform float uOutwardFlow;
uniform float uReveal;
uniform vec4 uPulse0;
uniform vec4 uPulse1;
uniform vec4 uPulse2;
uniform vec4 uPulse3;

attribute vec3 aBasePos;
attribute vec4 aSpecs;   // x=lenScale, y=widScale, z=layer(0|0.5|1), w=tone(0..1)
attribute vec3 aStream;  // x=streamId(0|1|2), y=phase, z=bandOffset

varying vec3 vNormal;
varying vec3 vViewDir;
varying float vAlpha;
varying float vTone;
varying float vEnergy;
varying float vErrorMix;
varying float vDensityWave;

vec2 streamPosition(vec3 base, vec3 streamMeta, float t, out vec2 velOut) {
  float sid = streamMeta.x;
  float phase = streamMeta.y;
  float radialDrift = streamMeta.z;

  // 4-layer orbital velocities & counter-flows: 0=Inner, 1=Primary, 2=Outer, 3=Background Field
  float angSpeed = (sid < 0.5 ? 0.28 : (sid < 1.5 ? 0.18 : (sid < 2.5 ? 0.11 : 0.055))) * (0.45 + uOrbitalSpeed * 0.60);
  float dir = (sid < 1.5 || sid > 2.5) ? 1.0 : -0.82;
  float theta = base.x + t * angSpeed * dir;

  // Elliptical 3D orbital belt + stream crossing + subtle migration between layers
  float eccX = sid < 0.5 ? 1.08 : (sid < 1.5 ? 1.24 : (sid < 2.5 ? 1.34 : 1.48));
  float eccY = sid < 0.5 ? 0.96 : (sid < 1.5 ? 0.88 : (sid < 2.5 ? 0.84 : 0.92));
  float rWave = sin(theta * 3.0 + phase + t * 0.45) * 0.09 + radialDrift * sin(t * 0.38 + phase);
  float r = base.y + rWave + uOutwardFlow * 0.18 * (0.5 + 0.5 * sin(t * 1.4 + phase));
  r = max(2.02, r); // Strict clearance around central iris

  vec2 pos = vec2(cos(theta) * r * eccX, sin(theta) * r * eccY);
  velOut = normalize(vec2(-sin(theta) * eccX * dir, cos(theta) * eccY * dir));
  return pos;
}

vec2 applyPulse(vec2 pos, vec4 pulse, out float energy, out float errMix) {
  energy = 0.0;
  errMix = 0.0;
  if (pulse.z <= 0.0 || pulse.z >= 1.0) return vec2(0.0);

  float prog = pulse.z;
  float kind = pulse.w;
  vec2 delta = pos - pulse.xy;
  float dist = length(delta) + 0.0001;
  vec2 dir = delta / dist;

  if (kind < 0.5 || kind > 3.5) {
    float ringR = prog * 4.2;
    float band = exp(-pow((dist - ringR) * 2.2, 2.0)) * (1.0 - prog);
    energy = band;
    if (kind > 3.5) errMix = band;
    return dir * band * 0.45;
  } else if (kind < 1.5) {
    float band = exp(-dist * 0.8) * (1.0 - prog);
    energy = band * 1.15;
    return -dir * band * 0.42 + normalize(-pos + vec2(0.0001)) * band * 0.26;
  } else if (kind < 2.5) {
    vec2 toIris = normalize(-pulse.xy + vec2(0.0001));
    vec2 waveCenter = mix(pulse.xy, vec2(0.0), prog);
    float dWave = length(pos - waveCenter);
    float band = exp(-dWave * 1.1) * (1.0 - prog * 0.45);
    energy = band * 1.3;
    return toIris * band * 0.58;
  } else {
    float d0 = length(pos);
    float band = exp(-pow((d0 - prog * 4.5) * 1.8, 2.0)) * (1.0 - prog);
    energy = band * 1.3;
    return dir * band * 0.3;
  }
}

void main() {
  float lenScale = aSpecs.x;
  float widScale = aSpecs.y;
  float layer = aSpecs.z; // 0=bg, 0.5=mid, 1=fg
  float layerScale = mix(0.55, 1.35, layer);
  float t = uTime * mix(0.65, 1.1, layer);

  vec2 streamVel;
  vec2 p2 = streamPosition(aBasePos, aStream, t, streamVel);

  // Subtle local turbulence + density wave
  float densityWave = 0.5 + 0.5 * sin(p2.x * 1.35 - t * 1.45 + aStream.y * 0.3);
  vec2 turb = vec2(sin(t * 1.6 + aStream.y * 8.0), cos(t * 1.4 + aStream.y * 6.0)) * uTurbulence * 0.09;
  vec2 disp = turb;
  vec2 flowDir = streamVel;

  // Coordinated perimeter bending around NETRA's central iris (r ~ 1.65)
  float rIris = length(p2) + 0.0001;
  if (rIris < 2.15) {
    float push = smoothstep(2.15, 1.45, rIris);
    vec2 radial = p2 / rIris;
    vec2 tangent = vec2(-radial.y, radial.x);
    p2 += radial * push * 0.48;
    flowDir = normalize(mix(flowDir, tangent * sign(flowDir.x * tangent.x + 0.01), push * 0.85));
  }

  // Cursor interaction: slow=bend & curve around, fast=repulsion wave, stationary=circulate
  float cursorEnergy = 0.0;
  if (uPointerActive > 0.5) {
    vec2 toP = uPointer - p2;
    float d = length(toP) + 0.0001;
    float radius = uInteractionRadius * mix(0.75, 1.3, layer) * (1.0 + min(1.0, uPointerSpeed * 0.1));
    if (d < radius) {
      float falloff = smoothstep(radius, 0.0, d);
      vec2 dir = toP / d;
      vec2 circ = vec2(-dir.y, dir.x);
      float fastMix = smoothstep(1.3, 4.8, uPointerSpeed);
      float slowMix = 1.0 - fastMix;
      vec2 wake = clamp(uPointerVel * 0.045, vec2(-0.5), vec2(0.5)) * falloff;

      vec2 force = dir * uAttractStrength * falloff * slowMix * 0.55
                 + circ * uVortexStrength * falloff * 0.9
                 - dir * uRepulseStrength * falloff * fastMix * (0.65 + min(1.2, uPointerSpeed * 0.2))
                 + wake;

      disp += force * layerScale;
      flowDir = normalize(flowDir + force * 1.8);
      cursorEnergy = falloff * (0.45 + fastMix * 0.85);
    }
  }

  // Application & click pulses
  float e0, e1, e2, e3;
  float err0, err1, err2, err3;
  vec2 pForce = applyPulse(p2, uPulse0, e0, err0)
              + applyPulse(p2, uPulse1, e1, err1)
              + applyPulse(p2, uPulse2, e2, err2)
              + applyPulse(p2, uPulse3, e3, err3);
  disp += pForce;
  flowDir = normalize(flowDir + pForce * 1.6);

  vec3 worldCenter = vec3(p2 + disp, aBasePos.z);
  // Subtle 3D parallax
  worldCenter.xy += uPointer * (0.045 * (layer - 0.35));

  // Orient 3D nanotech shard along its instantaneous 3D flow vector
  vec3 upAxis = normalize(vec3(flowDir.x, flowDir.y, sin(p2.x * 0.8 + t) * 0.18));
  vec3 refVec = abs(upAxis.z) < 0.9 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
  vec3 rightAxis = normalize(cross(refVec, upAxis));
  vec3 fwdAxis = cross(upAxis, rightAxis);

  vec3 localPos = vec3(
    position.x * widScale * uParticleSize * layerScale,
    position.y * lenScale * uParticleSize * layerScale * (1.0 + cursorEnergy * 0.35),
    position.z * widScale * uParticleSize * layerScale
  );

  vec3 rotatedPos = rightAxis * localPos.x + upAxis * localPos.y + fwdAxis * localPos.z;
  vec3 finalWorld = worldCenter + rotatedPos;

  vec3 rotatedNorm = normalize(rightAxis * normal.x + upAxis * normal.y + fwdAxis * normal.z);
  vNormal = normalize(normalMatrix * rotatedNorm);

  vec4 mvPos = modelViewMatrix * vec4(finalWorld, 1.0);
  vViewDir = normalize(-mvPos.xyz);
  vTone = aSpecs.w;
  vDensityWave = densityWave;
  vEnergy = clamp(cursorEnergy + e0 + e1 + e2 + e3 + uNeuralIntensity * 0.16, 0.0, 1.5);
  vErrorMix = clamp(err0 + err1 + err2 + err3, 0.0, 1.0);

  float depthAlpha = mix(0.28, 0.86, layer);
  vAlpha = depthAlpha * (0.68 + densityWave * 0.25 + vEnergy * 0.45) * uReveal;

  gl_Position = projectionMatrix * mvPos;
}
