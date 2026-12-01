/* Native WebGL model is retained as an offline fallback for the Three.js scene. */
function startNativeWebGLScene() {
  const canvas = document.getElementById('space-scene');
  const gl = canvas?.getContext('webgl', { alpha: true, antialias: true });
  if (!canvas || !gl) return;
  canvas.dataset.renderEngine = 'webgl';
  const vertex = `attribute vec3 aPosition; attribute vec4 aColor; uniform mat4 uMvp; uniform float uPointSize; varying vec4 vColor; void main(){gl_Position=uMvp*vec4(aPosition,1.0);gl_PointSize=uPointSize;vColor=aColor;}`;
  const fragment = `precision mediump float; varying vec4 vColor; void main(){if(vColor.a<0.999){vec2 p=gl_PointCoord-vec2(.5);if(dot(p,p)>.25)discard;}gl_FragColor=vColor;}`;
  function shader(type, source) { const out=gl.createShader(type);gl.shaderSource(out,source);gl.compileShader(out);if(!gl.getShaderParameter(out,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(out));return out; }
  const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,vertex));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))return;gl.useProgram(program);
  const verts=[], colors=[];
  const tri=(a,b,c,color)=>{for(const p of [a,b,c]){verts.push(...p);colors.push(...color);}};
  const quad=(a,b,c,d,color)=>{tri(a,b,c,color);tri(a,c,d,color);};
  function box(cx,cy,cz,sx,sy,sz,color){const x=sx/2,y=sy/2,z=sz/2,p=[[-x,-y,-z],[x,-y,-z],[x,y,-z],[-x,y,-z],[-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z]].map(q=>[q[0]+cx,q[1]+cy,q[2]+cz]);for(const f of [[0,1,2,3],[4,7,6,5],[0,4,5,1],[3,2,6,7],[0,3,7,4],[1,5,6,2]])quad(p[f[0]],p[f[1]],p[f[2]],p[f[3]],color);}
  const metal=[.60,.78,.69,1], bright=[.80,.88,.78,1], dark=[.18,.31,.28,1], panel=[.19,.42,.36,1];
  box(0,0,0,.72,.54,.78,metal);box(0,.31,-.05,.42,.12,.42,bright);
  box(-1.08,0,-.02,1.36,.07,.55,panel);box(1.08,0,-.02,1.36,.07,.55,panel);
  for(const x of [-1.6,-1.35,-1.1,-.85,.85,1.1,1.35,1.6])box(x,.041,-.02,.018,.012,.51,[.42,.69,.57,1]);
  // Reflector bowl: triangulated parabolic surface with a thin metallic rim.
  const rings=12,steps=48,depth=.48;
  for(let r=0;r<rings;r++)for(let i=0;i<steps;i++){
    const rad0=.12+.88*r/rings,rad1=.12+.88*(r+1)/rings,a0=i*Math.PI*2/steps,a1=(i+1)*Math.PI*2/steps;
    const point=(rad,a)=>[rad*Math.cos(a),rad*Math.sin(a),1.05+depth*rad*rad];
    const col=r>rings-3?bright:(r%2?metal:[.47,.65,.57,1]);quad(point(rad0,a0),point(rad1,a0),point(rad1,a1),point(rad0,a1),col);
  }
  const rim=.12+.88;
  for(let i=0;i<48;i++){const a=i*Math.PI*2/48,b=(i+1)*Math.PI*2/48;quad([rim*Math.cos(a),rim*Math.sin(a),1.05+depth*rim*rim],[rim*Math.cos(b),rim*Math.sin(b),1.05+depth*rim*rim],[rim*Math.cos(b),rim*Math.sin(b),1.08+depth*rim*rim],[rim*Math.cos(a),rim*Math.sin(a),1.08+depth*rim*rim],bright);}
  // Three braces connect the focal assembly to the reflector.
  for(let i=0;i<3;i++){const a=i*Math.PI*2/3;const p=[.78*Math.cos(a),.78*Math.sin(a),1.05+.48*.78*.78];const q=[.11*Math.cos(a),.11*Math.sin(a),.38];quad(p,[p[0]+.035,p[1],p[2]], [q[0]+.025,q[1],q[2]],[q[0],q[1],q[2]],dark);}
  box(0,0,.31,.28,.28,.22,dark);box(0,0,.20,.22,.22,.12,bright);
  const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.STATIC_DRAW);
  const aPosition=gl.getAttribLocation(program,'aPosition');gl.enableVertexAttribArray(aPosition);gl.vertexAttribPointer(aPosition,3,gl.FLOAT,false,0,0);
  const colorBuffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,colorBuffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(colors),gl.STATIC_DRAW);
  const aColor=gl.getAttribLocation(program,'aColor');gl.enableVertexAttribArray(aColor);gl.vertexAttribPointer(aColor,4,gl.FLOAT,false,0,0);
  const stars=[];for(let i=0;i<300;i++)stars.push((Math.random()-.5)*16,(Math.random()-.5)*10,-3-Math.random()*12);
  const starBuffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,starBuffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(stars),gl.STATIC_DRAW);gl.enableVertexAttribArray(aPosition);gl.vertexAttribPointer(aPosition,3,gl.FLOAT,false,0,0);
  const starColors=[];for(let i=0;i<300;i++){const a=.2+Math.random()*.7;starColors.push(.55,.78,.66,a);}
  const starColorBuffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,starColorBuffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(starColors),gl.STATIC_DRAW);gl.enableVertexAttribArray(aColor);gl.vertexAttribPointer(aColor,4,gl.FLOAT,false,0,0);
  const uMvp=gl.getUniformLocation(program,'uMvp'),uPointSize=gl.getUniformLocation(program,'uPointSize');
  const multiply=(a,b)=>{const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o;};
  function perspective(fov,aspect,near,far){const f=1/Math.tan(fov/2),nf=1/(near-far);return new Float32Array([f/aspect,0,0,0,0,f,0,0,0,0,(far+near)*nf,-1,0,0,2*far*near*nf,0]);}
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;let yaw=.2,pitch=-.2,drag=null;
  function resize(){const rect=canvas.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);canvas.width=Math.max(1,Math.round(rect.width*d));canvas.height=Math.max(1,Math.round(rect.height*d));gl.viewport(0,0,canvas.width,canvas.height);}
  new ResizeObserver(resize).observe(canvas);resize();gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
  function draw(time){const rect=canvas.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);if(canvas.width!==Math.round(rect.width*d)||canvas.height!==Math.round(rect.height*d))resize();gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    const ry=yaw+(reduced?0:Math.sin(time*.0002)*.13),rx=pitch+(reduced?0:Math.cos(time*.00018)*.06),cy=Math.cos(ry),sy=Math.sin(ry),cx=Math.cos(rx),sx=Math.sin(rx);
    const rotY=new Float32Array([cy,0,-sy,0,0,1,0,0,sy,0,cy,0,0,0,0,1]),rotX=new Float32Array([1,0,0,0,0,cx,sx,0,0,-sx,cx,0,0,0,0,1]),view=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,-5.2,1]);
    const mvp=multiply(perspective(.72,canvas.width/canvas.height,.1,40),multiply(view,multiply(rotY,rotX)));gl.uniformMatrix4fv(uMvp,false,mvp);
    gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.vertexAttribPointer(aPosition,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,colorBuffer);gl.vertexAttribPointer(aColor,4,gl.FLOAT,false,0,0);gl.uniform1f(uPointSize,1);gl.drawArrays(gl.TRIANGLES,0,verts.length/3);
    gl.bindBuffer(gl.ARRAY_BUFFER,starBuffer);gl.vertexAttribPointer(aPosition,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,starColorBuffer);gl.vertexAttribPointer(aColor,4,gl.FLOAT,false,0,0);gl.uniform1f(uPointSize,2.4);gl.drawArrays(gl.POINTS,0,stars.length/3);requestAnimationFrame(draw);}
  requestAnimationFrame(draw);
  canvas.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,yaw,pitch};canvas.setPointerCapture(e.pointerId);});
  canvas.addEventListener('pointermove',e=>{if(drag){yaw=drag.yaw+(e.clientX-drag.x)*.008;pitch=Math.max(-1.2,Math.min(1.2,drag.pitch+(e.clientY-drag.y)*.008));}});
  for(const event of ['pointerup','pointercancel'])canvas.addEventListener(event,()=>drag=null);
}

window.startSpaceScene = async function startSpaceScene() {
  const canvas = document.getElementById('space-scene');
  if (!canvas) return;
  try {
    const THREE = await import('https://cdn.jsdelivr.net/npm/three@0.180.0/build/three.module.js');
    const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    canvas.dataset.renderEngine = 'threejs-webgl';

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
    camera.position.set(0, 1.35, 8.6);
    const root = new THREE.Group(); scene.add(root);
    scene.add(new THREE.AmbientLight(0x9bbda7, 1.7));
    const key = new THREE.DirectionalLight(0xe2f2e7, 3.1); key.position.set(-4, 6, 7); scene.add(key);
    const rimLight = new THREE.PointLight(0x78b8a1, 14, 18); rimLight.position.set(4, -1, -2); scene.add(rimLight);

    const metal = new THREE.MeshStandardMaterial({ color: 0xc2d1c7, metalness: 0.86, roughness: 0.26, side: THREE.DoubleSide });
    const frame = new THREE.MeshStandardMaterial({ color: 0x577567, metalness: 0.68, roughness: 0.35 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x273c35, metalness: 0.34, roughness: 0.42 });
    const panelMaterial = new THREE.MeshStandardMaterial({ color: 0x42765f, metalness: 0.45, roughness: 0.34, side: THREE.DoubleSide });
    const body = new THREE.Mesh(new THREE.BoxGeometry(1.12, .74, .92), frame); root.add(body);
    const instrument = new THREE.Mesh(new THREE.BoxGeometry(.52, .38, .48), dark); instrument.position.set(0, -.12, -.74); root.add(instrument);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(.72, .14, .62), metal); deck.position.set(0, -.42, -.22); root.add(deck);

    // Ribbed reflective sun shield and central telescope aperture.
    const dishGeometry = new THREE.BufferGeometry(); const dishPositions = [], dishNormals = [], dishIndices = [];
    const radial = 22, around = 80;
    for (let r = 0; r <= radial; r++) {
      const radius = .24 + 1.52 * r / radial;
      for (let i = 0; i <= around; i++) {
        const a = Math.PI * 2 * i / around;
        dishPositions.push(radius * Math.cos(a), radius * Math.sin(a), 1.02 + .52 * (radius / 1.76) ** 2);
        dishNormals.push(Math.cos(a) * .7, Math.sin(a) * .7, -.72);
      }
    }
    for (let r = 0; r < radial; r++) for (let i = 0; i < around; i++) {
      const a = r * (around + 1) + i, b = a + around + 1;
      dishIndices.push(a, b, a + 1, b, b + 1, a + 1);
    }
    dishGeometry.setAttribute('position', new THREE.Float32BufferAttribute(dishPositions, 3));
    dishGeometry.setAttribute('normal', new THREE.Float32BufferAttribute(dishNormals, 3));
    dishGeometry.setIndex(dishIndices);
    const dish = new THREE.Mesh(dishGeometry, metal); root.add(dish);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(1.76, .055, 10, 96), metal); rim.position.z = 1.54; root.add(rim);
    const aperture = new THREE.Mesh(new THREE.CylinderGeometry(.28, .36, .22, 32), dark); aperture.rotation.x = Math.PI / 2; aperture.position.set(0, 0, 1.18); root.add(aperture);
    const braces = new THREE.Group();
    for (let i = 0; i < 4; i++) {
      const angle = i * Math.PI / 2 + Math.PI / 4;
      const start = new THREE.Vector3(Math.cos(angle) * 1.38, Math.sin(angle) * 1.38, 1.47);
      const end = new THREE.Vector3(Math.cos(angle) * .22, Math.sin(angle) * .22, .08);
      const delta = new THREE.Vector3().subVectors(end, start);
      const bar = new THREE.Mesh(new THREE.CylinderGeometry(.025, .035, delta.length(), 8), frame);
      bar.position.copy(start).add(end).multiplyScalar(.5); bar.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize()); braces.add(bar);
    }
    root.add(braces);

    for (const sign of [-1, 1]) {
      const solar = new THREE.Mesh(new THREE.BoxGeometry(1.55, .045, .72), panelMaterial);
      solar.position.set(sign * 1.42, -.38, -.23); root.add(solar);
      for (let i = 0; i < 6; i++) {
        const rib = new THREE.Mesh(new THREE.BoxGeometry(.012, .012, .66), metal);
        rib.position.set(sign * (0.82 + i * .24), -.348, -.23); root.add(rib);
      }
      const arm = new THREE.Mesh(new THREE.CylinderGeometry(.035, .035, .78, 8), frame);
      arm.rotation.z = Math.PI / 2; arm.position.set(sign * .98, -.1, -.22); root.add(arm);
    }

    const starCount = 1100, starPositions = new Float32Array(starCount * 3), starColors = new Float32Array(starCount * 3), starSizes = new Float32Array(starCount);
    for (let i = 0; i < starCount; i++) {
      starPositions[i * 3] = (Math.random() - .5) * 38;
      starPositions[i * 3 + 1] = (Math.random() - .5) * 24;
      starPositions[i * 3 + 2] = -2 - Math.random() * 35;
      const tint = .48 + Math.random() * .42;
      starColors.set([tint * .78, tint, tint * .88], i * 3);
      starSizes[i] = .7 + Math.random() * 2.4;
    }
    const starGeometry = new THREE.BufferGeometry();
    starGeometry.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
    starGeometry.setAttribute('color', new THREE.BufferAttribute(starColors, 3));
    starGeometry.setAttribute('size', new THREE.BufferAttribute(starSizes, 1));
    const stars = new THREE.Points(starGeometry, new THREE.PointsMaterial({ size: .025, vertexColors: true, transparent: true, opacity: .86, sizeAttenuation: true }));
    scene.add(stars);

    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let yaw = -.16, pitch = -.12, drag = null;
    const resize = () => { const box = canvas.getBoundingClientRect(); const w = Math.max(1, box.width), h = Math.max(1, box.height); renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); };
    new ResizeObserver(resize).observe(canvas); resize();
    const animate = (time) => {
      if (!reduced && !drag) root.rotation.y = yaw + Math.sin(time * .00018) * .08;
      else root.rotation.y = yaw;
      root.rotation.x = pitch + (!reduced && !drag ? Math.sin(time * .00013) * .025 : 0);
      stars.rotation.z = time * .000004;
      renderer.render(scene, camera); requestAnimationFrame(animate);
    };
    requestAnimationFrame(animate);
    canvas.addEventListener('pointerdown', event => { drag = { x: event.clientX, y: event.clientY, yaw, pitch }; canvas.setPointerCapture(event.pointerId); });
    canvas.addEventListener('pointermove', event => { if (!drag) return; yaw = drag.yaw + (event.clientX - drag.x) * .006; pitch = Math.max(-.72, Math.min(.72, drag.pitch + (event.clientY - drag.y) * .006)); });
    for (const type of ['pointerup', 'pointercancel']) canvas.addEventListener(type, () => drag = null);
    canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); canvas.dataset.renderEngine = 'threejs-context-lost'; }, false);
  } catch (error) {
    console.warn('Three.js could not be loaded; using the built-in WebGL scene.', error);
    startNativeWebGLScene();
  }
};
