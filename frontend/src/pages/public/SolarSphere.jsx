import { useEffect, useRef, useState } from 'react';

const VERTEX_SHADER = `
  attribute vec2 a_pos;
  varying vec2 v_uv;
  void main() {
    v_uv = a_pos * 0.5 + 0.5;
    gl_Position = vec4(a_pos, 0.0, 1.0);
  }
`;

const FRAGMENT_SHADER = `
  precision highp float;
  varying vec2 v_uv;
  uniform sampler2D u_tex;
  uniform float u_time;

  const float PI = 3.14159265359;
  const float R_DISK = 0.396;
  const float TILT = 0.1265; // ~7.25 deg solar axial tilt

  vec3 samplePhase(float lon, float lat, float flipY) {
    float cl = clamp(lat * flipY, -1.45, 1.45);
    float sx = sin(lon) * cos(cl);
    float sy = sin(cl);
    vec2 suv = vec2(0.5 + R_DISK * sx, 0.5 + R_DISK * sy);
    return texture2D(u_tex, clamp(suv, 0.002, 0.998)).rgb;
  }

  void main() {
    vec2 texUv = vec2(v_uv.x, 1.0 - v_uv.y);
    vec2 p = texUv - vec2(0.5);
    float r = length(p);

    // Base outer corona with ultra-subtle radial shimmer
    float angle = atan(p.y, p.x);
    float shimmer = 0.0025 * sin(angle * 3.0 - u_time * 0.25) * smoothstep(R_DISK * 0.9, R_DISK * 1.25, r);
    vec2 coronaUv = texUv + normalize(p + 1e-5) * shimmer;
    vec3 baseCorona = texture2D(u_tex, clamp(coronaUv, 0.001, 0.999)).rgb;

    if (r >= R_DISK) {
      gl_FragColor = vec4(baseCorona, 1.0);
      return;
    }

    vec2 d = p / R_DISK;
    float r2 = dot(d, d);
    float nz = sqrt(max(0.0, 1.0 - r2));

    // Apply heliographic axial tilt
    float ct = cos(TILT);
    float st = sin(TILT);
    float ty = d.y * ct - nz * st;
    float tz = d.y * st + nz * ct;
    float tx = d.x;

    float lat = asin(clamp(ty, -0.999, 0.999));
    float lon = atan(tx, max(1e-4, tz));

    // Differential rotation: equatorial plasma rotates slightly faster than polar latitudes
    float omega = 0.052 * (1.0 - 0.14 * ty * ty);
    float rot = u_time * omega;

    // Two offset hemispheres crossfade smoothly across the limbs
    float lonA = mod(lon - rot + PI, 2.0 * PI) - PI;
    float lonB = mod(lon - rot + PI + PI, 2.0 * PI) - PI;

    float visA = smoothstep(-0.08, 0.35, cos(lonA));
    float visB = smoothstep(-0.08, 0.35, cos(lonB));
    float wSum = max(0.001, visA + visB);

    vec3 colA = samplePhase(clamp(lonA, -PI * 0.495, PI * 0.495), lat, 1.0);
    vec3 colB = samplePhase(clamp(lonB, -PI * 0.495, PI * 0.495), lat, -0.96);
    vec3 sphereColor = (colA * visA + colB * visB) / wSum;

    // Feather seamlessly into outer SDO corona at the solar limb
    float limbBlend = smoothstep(R_DISK * 0.935, R_DISK, r);
    vec3 finalColor = mix(sphereColor, baseCorona, limbBlend);
    gl_FragColor = vec4(finalColor, 1.0);
  }
`;

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

const FRAME_INTERVAL_MS = 32;

export default function SolarSphere({ src, active }) {
  const canvasRef = useRef(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!active) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const gl = canvas.getContext('webgl', { alpha: true, antialias: false, powerPreference: 'low-power' });
    if (!gl) return;

    const vs = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER);
    if (!vs || !fs) return;

    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;

    const buffer = gl.createBuffer();
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

    const posLoc = gl.getAttribLocation(program, 'a_pos');
    const timeLoc = gl.getUniformLocation(program, 'u_time');
    const texLoc = gl.getUniformLocation(program, 'u_tex');
    gl.enableVertexAttribArray(posLoc);
    gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

    const texture = gl.createTexture();
    let frameId = 0;
    let disposed = false;
    let texLoaded = false;
    let markedReady = false;
    let lastFrame = 0;
    const startTime = performance.now();

    function syncSize() {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const size = Math.min(640, Math.max(256, Math.round((rect.width || 480) * dpr)));
      if (canvas.width !== size || canvas.height !== size) {
        canvas.width = size;
        canvas.height = size;
      }
      gl.viewport(0, 0, canvas.width, canvas.height);
    }

    function render(now) {
      if (disposed || !texLoaded || document.hidden) {
        frameId = 0;
        return;
      }
      frameId = requestAnimationFrame(render);
      if (lastFrame && now - lastFrame < FRAME_INTERVAL_MS) return;
      lastFrame = now;
      gl.uniform1f(timeLoc, (now - startTime) * 0.001);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      if (!markedReady) {
        markedReady = true;
        setReady(true);
      }
    }

    function syncVisibility() {
      if (disposed || !texLoaded) return;
      if (document.hidden) {
        cancelAnimationFrame(frameId);
        frameId = 0;
      } else if (!frameId) {
        lastFrame = 0;
        frameId = requestAnimationFrame(render);
      }
    }

    syncSize();
    const resizeObserver = typeof ResizeObserver === 'function' ? new ResizeObserver(syncSize) : null;
    resizeObserver?.observe(canvas);
    document.addEventListener('visibilitychange', syncVisibility);

    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.src = src;
    img.onload = () => {
      if (disposed) return;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.uniform1i(texLoc, 0);
      texLoaded = true;
      if (!document.hidden) frameId = requestAnimationFrame(render);
    };

    return () => {
      disposed = true;
      setReady(false);
      cancelAnimationFrame(frameId);
      resizeObserver?.disconnect();
      document.removeEventListener('visibilitychange', syncVisibility);
      gl.deleteTexture(texture);
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
      gl.deleteShader(vs);
      gl.deleteShader(fs);
    };
  }, [src, active]);

  if (!active) return null;
  return <canvas ref={canvasRef} className="hero-sun-sphere" data-ready={ready} aria-hidden="true" />;
}
