// Draws one fragment shader into an image. Shared by stadium.html and pentagon.html.
// The shader supplies vec4 image(vec2 p), with p in pixels from the bottom left.
window.render = (width, height, shader, samples = 9, quality = .86) => {
  const FS = `#version 300 es
precision highp float; out vec4 O; uniform vec2 J; const vec2 R = vec2(${width}., ${height}.);
float hash(vec2 p){p=fract(p*vec2(.1031,.1030));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*noise(p);p=p*2.03+7.;a*=.5;}return s;}
${shader}
void main(){vec4 c=image(gl_FragCoord.xy+J);O=vec4(c.rgb*c.a,c.a)/${samples}.;}`;
  const VS = `#version 300 es
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}`;
  const canvas = Object.assign(document.createElement('canvas'), { width, height });
  const g = canvas.getContext('webgl2', { preserveDrawingBuffer: true, antialias: false });
  g.getExtension('EXT_color_buffer_float');
  const program = g.createProgram();
  for (const [type, source] of [[g.VERTEX_SHADER, VS], [g.FRAGMENT_SHADER, FS]]) {
    const s = g.createShader(type); g.shaderSource(s, source); g.compileShader(s);
    if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(s));
    g.attachShader(program, s);
  }
  g.linkProgram(program); g.useProgram(program);
  // Sum the samples in floating point, then copy, so dark gradients do not band.
  const tex = g.createTexture(), fb = g.createFramebuffer();
  g.bindTexture(g.TEXTURE_2D, tex);
  g.texStorage2D(g.TEXTURE_2D, 1, g.RGBA16F, width, height);
  g.bindFramebuffer(g.FRAMEBUFFER, fb);
  g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, tex, 0);
  g.viewport(0, 0, width, height); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE);
  const n = Math.sqrt(samples);
  for (let i = 0; i < samples; i++) {
    g.uniform2f(g.getUniformLocation(program, 'J'), (i % n + .5) / n - .5, (Math.floor(i / n) + .5) / n - .5);
    g.drawArrays(g.TRIANGLES, 0, 3);
  }
  const px = new Float32Array(width * height * 4);
  g.readPixels(0, 0, width, height, g.RGBA, g.FLOAT, px);
  const out = Object.assign(document.createElement('canvas'), { width, height });
  const c = out.getContext('2d'), im = c.createImageData(width, height);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const a = ((height - 1 - y) * width + x) * 4, b = (y * width + x) * 4, al = px[a + 3] || 1;
    for (let k = 0; k < 3; k++) im.data[b + k] = Math.max(0, Math.min(1, px[a + k] / al)) * 255 + Math.random();
    im.data[b + 3] = px[a + 3] * 255;
  }
  c.putImageData(im, 0, 0);
  const img = new Image(); img.id = 'result'; img.style.maxWidth = '100%';
  img.src = out.toDataURL('image/webp', quality);
  document.body.append(img);
};
