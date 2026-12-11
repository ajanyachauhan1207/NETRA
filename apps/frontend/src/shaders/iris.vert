uniform float uTime;
uniform float uPupilRadius;
uniform float uIntensity;
uniform float uDisplacement;

varying vec2 vUv;
varying vec3 vPos;
varying vec3 vNormal;
varying float vElevation;

float hashV(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noiseV(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hashV(i), hashV(i + vec2(1.0, 0.0)), u.x),
    mix(hashV(i + vec2(0.0, 1.0)), hashV(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

void main() {
  vUv = uv;
  vec3 pos = position;
  vec2 centered = (uv - 0.5) * 2.0;
  float r = length(centered);
  float angle = atan(centered.y, centered.x);

  float warp = noiseV(vec2(cos(angle) * 2.8, sin(angle) * 2.8) + r * 3.2);
  float warpedAngle = angle + (warp - 0.5) * 0.28;

  // Multi-scale irregular biological radial relief
  float wideRidge = sin(warpedAngle * 22.0 + warp * 4.0) * 0.5 + 0.5;
  float radialRidge = sin(warpedAngle * 64.0 + warp * 6.5) * 0.5 + 0.5;
  float fineRidge = sin(warpedAngle * 145.0 + noiseV(vec2(warpedAngle * 8.0, r * 10.0)) * 3.0) * 0.5 + 0.5;
  float collarette = exp(-pow((r - (0.41 + (warp - 0.5) * 0.07)) * 12.5, 2.0));
  float innerSlope = smoothstep(uPupilRadius * 0.88, 0.44, r);
  float outerSlope = smoothstep(1.0, 0.72, r);

  // Radial fibre compression/stretching as the pupil dilates and contracts
  float deformZone = smoothstep(0.95, uPupilRadius, r);
  float dilationDelta = (uPupilRadius - 0.265) * 0.42 * deformZone;
  vec2 radUnit = length(centered) > 0.0001 ? normalize(centered) : vec2(1.0, 0.0);
  pos.xy += radUnit * dilationDelta * 0.65;

  float relief = (wideRidge * 0.024 + radialRidge * 0.040 + fineRidge * 0.018) * innerSlope * outerSlope;
  relief += collarette * 0.052;
  relief -= (1.0 - innerSlope) * 0.052;

  pos.z += relief * uDisplacement * (1.0 + uIntensity * 0.18);

  vPos = pos;
  vElevation = relief;
  vNormal = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
}
