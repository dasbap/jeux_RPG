"use strict";
(() => {
  function createMapPreview(parent) {
    const canvas = document.createElement("canvas");
    canvas.className = "builder-preview-3d";
    canvas.setAttribute("aria-label", "Aperçu 3D de la carte");
    if (!globalThis.WebGLRenderingContext || !globalThis.RPGModels3D) return null;
    const gl = canvas.getContext("webgl", {alpha: false, antialias: true});
    if (!gl) return null;
    const program = gl.createProgram();
    const shaders = [];
    function shader(type, source) {
      const value = gl.createShader(type);
      shaders.push(value);
      gl.shaderSource(value, source);
      gl.compileShader(value);
      if (!gl.getShaderParameter(value, gl.COMPILE_STATUS)) {
        throw Error(gl.getShaderInfoLog(value));
      }
      gl.attachShader(program, value);
    }
    try {
      shader(gl.VERTEX_SHADER, "attribute vec3 p;attribute vec3 c;uniform vec4 camera;uniform float depth;varying vec3 color;void main(){vec3 v=p-vec3(camera.x,0.0,camera.y);gl_Position=vec4(v.x/camera.z,(-v.z*0.72+v.y*0.78)/camera.w,-(v.z*0.78+v.y*0.72)/depth,1.0);color=c;}");
      shader(gl.FRAGMENT_SHADER, "precision mediump float;varying vec3 color;void main(){gl_FragColor=vec4(color,1.0);}");
      gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
        throw Error(gl.getProgramInfoLog(program));
      }
    } catch (error) {
      for (const value of shaders) gl.deleteShader(value);
      gl.deleteProgram(program);
      return null;
    }
    for (const value of shaders) gl.deleteShader(value);
    const buffer = gl.createBuffer();
    let map, camera, count = 0, geometryKey = "";
    const markers = document.createElement("div");
    markers.className = "builder-preview-markers";
    parent.replaceChildren(canvas, markers);
    const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
    function draw(showMarkers) {
      if (!map || !camera) return;
      const rect = parent.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 1.75);
      canvas.width = Math.round(rect.width * ratio);
      canvas.height = Math.round(rect.height * ratio);
      const halfW = camera.span / 2;
      const halfH = halfW * rect.height / rect.width;
      const terrain = RPGScene3D.terrainWindow({...camera, halfW, halfH});
      const key = JSON.stringify(terrain);
      if (key !== geometryKey) {
        const mesh = new RPGScene3D.Mesh();
        RPGScene3D.scenery(mesh, map, null, terrain);
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(mesh.data), gl.STATIC_DRAW);
        count = mesh.data.length / 6;
        geometryKey = key;
      }
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.enable(gl.DEPTH_TEST);
      gl.clearColor(...rgb(RPGScene3D.environment(map).unknown), 1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(program);
      gl.uniform4f(gl.getUniformLocation(program, "camera"), camera.x, camera.z, halfW, halfH);
      gl.uniform1f(gl.getUniformLocation(program, "depth"), Math.max(128, map.width + map.height + 16));
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      for (const [name, offset] of [["p", 0], ["c", 12]]) {
        const location = gl.getAttribLocation(program, name);
        gl.enableVertexAttribArray(location);
        gl.vertexAttribPointer(location, 3, gl.FLOAT, false, 24, offset);
      }
      gl.drawArrays(gl.TRIANGLES, 0, count);
      markers.replaceChildren();
      if (showMarkers) {
        for (const [field, prefix] of [["sites", "PNJ"], ["exits", "TP"], ["spawns", "Spawn"]]) {
          for (const item of map[field] || []) {
            const position = item.position || item;
            const [x, y] = RPGScene3D.project(position, {...camera, halfW, halfH}, .4);
            if (x < 0 || x > 1 || y < 0 || y > 1) continue;
            const node = document.createElement("span");
            node.textContent = prefix + (item.name ? " · " + item.name : "");
            node.style.left = (x * 100) + "%";
            node.style.top = (y * 100) + "%";
            markers.append(node);
          }
        }
      }
      canvas.dataset.vertices = String(count);
    }
    function reset(next) {
      map = next;
      geometryKey = "";
      const rect = parent.getBoundingClientRect();
      const aspect = rect.width / Math.max(1, rect.height);
      camera = {
        x: (map.width - 1) / 2,
        z: (map.height - 1) / 2 - 1,
        span: Math.max(map.width + 4, (map.height * .72 + 8) * aspect)
      };
    }
    return {
      canvas,
      reset,
      draw,
      zoom(factor) {
        camera.span = Math.max(4, Math.min(512, camera.span * factor));
      },
      pan(dx, dy) {
        const scale = camera.span / Math.max(1, parent.clientWidth);
        camera.x -= dx * scale;
        camera.z -= dy * scale / .72;
      },
      dispose() {
        gl.deleteBuffer(buffer);
        gl.deleteProgram(program);
        canvas.remove();
        markers.remove();
      }
    };
  }
  globalThis.createBuilderMapPreview = createMapPreview;
})();
