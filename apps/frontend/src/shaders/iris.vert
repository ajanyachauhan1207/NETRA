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

  // 6-layer anatomical 3D relief:
  // 1) recessed inner pupillary contraction zone
  // 2) raised golden collarette ridge (~0.41)
  // 3) radial fibre ridges + crypt troughs across middle & peripheral stroma
  float warp = noiseV(vec2(cos(angle) * 2.5, sin(angle) * 2.5) + r * 3.0);
  float warpedAngle = angle + (warp - 0.5) * 0.24;

  float radialRidge = sin(warpedAngle * 64.0 + warp * 6.0) * 0.5 + 0.5;
  float fineRidge = sin(warpedAngle * 140.0) * 0.5 + 0.5;
  float collarette = exp(-pow((r - (0.41 + (warp - 0.5) * 0.06)) * 13.0, 2.0));
  float innerSlope = smoothstep(uPupilRadius * 0.9, 0.43, r);
  float outerSlope = smoothstep(1.0, 0.72, r);

  float relief = (radialRidge * 0.028 + fineRidge * 0.012) * innerSlope * outerSlope;
  relief += collarette * 0.036;
  relief -= (1.0 - innerSlope) * 0.035;

  pos.z += relief * uDisplacement * (1.0 + uIntensity * 0.15);

  vPos = pos;
  vElevation = relief;
  vNormal = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
}
