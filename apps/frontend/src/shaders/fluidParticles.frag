uniform vec3 uPrimary;
uniform vec3 uSecondary;
uniform vec3 uAccent;
uniform vec3 uSilver;
uniform float uGlowIntensity;

varying vec3 vNormal;
varying vec3 vViewDir;
varying float vAlpha;
varying float vTone;
varying float vEnergy;
varying float vErrorMix;
varying float vDensityWave;

void main() {
  vec3 N = normalize(vNormal);
  vec3 V = normalize(vViewDir);
  vec3 L1 = normalize(vec3(0.45, 0.75, 0.85));
  vec3 L2 = normalize(vec3(-0.6, -0.4, 0.7));

  // Anisotropic-like metallic specular highlights as nanostructures rotate
  vec3 H1 = normalize(L1 + V);
  float diff = max(dot(N, L1), 0.0) * 0.65 + max(dot(N, L2), 0.0) * 0.35;
  float spec = pow(max(dot(N, H1), 0.0), 18.0);
  float fresnel = pow(1.0 - max(dot(N, V), 0.0), 2.2);

  // Subtle Milky Way particle palette: deep navy, icy blue, warm starlight & gentle mode accent
  vec3 cPrimary   = mix(vec3(0.45, 0.68, 0.96), uPrimary, 0.35);
  vec3 cSecondary = mix(vec3(0.05, 0.12, 0.28), uSecondary, 0.30);
  vec3 cSilver    = mix(vec3(0.88, 0.93, 1.00), uSilver, 0.35);
  vec3 cAccent    = mix(vec3(0.65, 0.78, 0.98), uAccent, 0.30);
  vec3 cError     = vec3(0.85, 0.28, 0.20);

  vec3 baseCol = mix(cSecondary * 1.25, cPrimary, smoothstep(0.0, 0.55, vTone));
  baseCol = mix(baseCol, cSilver, smoothstep(0.55, 0.85, vTone));
  baseCol = mix(baseCol, cAccent, smoothstep(0.85, 1.0, vTone));

  // Restrained luminosity so particles complement the Milky Way and central iris
  float glint = smoothstep(0.76, 1.0, vTone) * spec;
  vec3 lit = baseCol * (0.32 + diff * 0.62 + vDensityWave * 0.18);
  lit += mix(cSilver, cAccent, smoothstep(0.86, 1.0, vTone)) * glint * 0.95;
  lit += cPrimary * fresnel * 0.24;
  lit += baseCol * vEnergy * 0.52;
  lit = mix(lit, cError, vErrorMix);

  float alpha = clamp(vAlpha * uGlowIntensity * (0.44 + glint * 0.50), 0.0, 0.72);
  gl_FragColor = vec4(lit, alpha);
}
