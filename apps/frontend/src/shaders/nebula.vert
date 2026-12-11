uniform vec2 uPointer;
uniform float uParallax;

varying vec2 vUv;

void main() {
  vUv = uv;
  vec3 pos = position;
  pos.xy -= uPointer * uParallax;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
}
