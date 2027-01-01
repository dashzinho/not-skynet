// Grains of light: thousands of small round ones a frame, drawn by the graphics card in one go. Each only adds light, so
// they are gathered while the brain is drawn and laid over it at the end.
const FIELDS = 7, MOST = 36000, all = new Float32Array(MOST * FIELDS), cv = document.createElement('canvas');
let gl = null, size = null, count = 0;

function ready() {
  gl = cv.getContext('webgl', { antialias: false, depth: false }); if (!gl) return;
  const p = gl.createProgram(), part = (kind, text) => { const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(p, s); };
  part(gl.VERTEX_SHADER, `attribute vec3 at; attribute vec4 ink; uniform vec2 size; varying vec4 v;
    void main() { v = ink; gl_Position = vec4(at.xy / size * vec2(2, -2) + vec2(-1, 1), 0, 1); gl_PointSize = at.z; }`);
  part(gl.FRAGMENT_SHADER, `precision mediump float; varying vec4 v;
    void main() { float d = min(1., length(gl_PointCoord - .5) * 2.), f = (exp(-d * d * 7.) + .22 * (1. - d) * (1. - d)) * v.a; gl_FragColor = vec4(mix(v.rgb, vec3(1), .5 * exp(-d * d * 22.)) * f, f); }`);
  gl.linkProgram(p); gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  for (const [name, n, from] of [['at', 3, 0], ['ink', 4, 3]]) { const a = gl.getAttribLocation(p, name); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, n, gl.FLOAT, false, FIELDS * 4, from * 4); }
  size = gl.getUniformLocation(p, 'size'); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
}
cv.addEventListener('webglcontextlost', (e) => { e.preventDefault(); gl = null; }); cv.addEventListener('webglcontextrestored', ready); ready();

// (written one by one: a list made for each of them was half the work of a picture)
export function grain(x, y, across, ink, a) {
  if (count >= MOST || a < .004) return; let i = count++ * FIELDS;
  all[i++] = x; all[i++] = y; all[i++] = across; all[i++] = ink[0] / 255; all[i++] = ink[1] / 255; all[i++] = ink[2] / 255; all[i] = a;
}
// k: how many of its dots a unit of the picture is
export function lay(g, k) {
  const n = count, { width, height } = g.canvas; count = 0; if (!gl || !n) return;
  if (cv.width !== width || cv.height !== height) { cv.width = width; cv.height = height; }
  for (let i = 0; i < n * FIELDS; i += FIELDS) { all[i] *= k; all[i + 1] *= k; all[i + 2] = Math.max(1.5, all[i + 2] * k); }
  gl.viewport(0, 0, width, height); gl.uniform2f(size, width, height); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.bufferData(gl.ARRAY_BUFFER, all.subarray(0, n * FIELDS), gl.STREAM_DRAW); gl.drawArrays(gl.POINTS, 0, n);
  g.globalAlpha = 1; g.drawImage(cv, 0, 0, width / k, height / k);
}
