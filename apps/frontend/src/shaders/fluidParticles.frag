uniform vec3 uPrimary;
uniform vec3 uAccent;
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

  vec3 cCyan   = uPrimary;
  vec3 cIce    = vec3(0.74, 0.92, 1.0);
  vec3 cSilver = vec3(0.58, 0.74, 0.88);
  vec3 cOcean  = vec3(0.06, 0.26, 0.52);
  vec3 cGold   = uAccent;
  vec3 cError  = vec3(0.95, 0.32, 0.16);

  vec3 baseCol = mix(cOcean, cCyan, smoothstep(0.0, 0.52, vTone));
  baseCol = mix(baseCol, cSilver, smoothstep(0.52, 0.76, vTone));
  baseCol = mix(baseCol, cIce, smoothstep(0.76, 0.91, vTone));
  baseCol = mix(baseCol, cGold, smoothstep(0.91, 1.0, vTone));

  vec3 lit = baseCol * (0.45 + diff * 0.85 + vDensityWave * 0.22);
  lit += mix(cIce, cGold, smoothstep(0.88, 1.0, vTone)) * spec * 0.95;
  lit += cCyan * fresnel * 0.38;
  lit += baseCol * vEnergy * 0.5;
  lit = mix(lit, cError, vErrorMix);

  float alpha = clamp(vAlpha * uGlowIntensity * (0.75 + spec * 0.4), 0.0, 0.92);
  gl_FragColor = vec4(lit, alpha);
}
