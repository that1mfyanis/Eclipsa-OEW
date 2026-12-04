(globalThis.TURBOPACK||(globalThis.TURBOPACK=[])).push(["object"==typeof document?document.currentScript:void 0,31713,a=>{"use strict";var b=a.i(43476),c=a.i(71645),d=a.i(22016),e=a.i(56420);let f={name:"arrow-right",size:24,node:[["path",{d:"M5 12h14",key:"1ays0h"}],["path",{d:"m12 5 7 7-7 7",key:"xquz4c"}]]};f.node;let g=(0,e.f)(f);var h=a.i(89277),i=a.i(51757),j=a.i(834),k=a.i(9584),l=a.i(59502),m=a.i(9642),n=a.i(15331),o=a.i(84263),p=a.i(83902),q=a.i(30721),r=a.i(6315),s=a.i(47163);let t=2*Math.PI,u=`#version 300 es
in vec2 aPosition;
void main() {
  gl_Position = vec4(aPosition, 0.0, 1.0);
}`,v=`#version 300 es
precision highp float;
uniform vec2 uResolution;
uniform float uPhase;
uniform float uClock;
uniform int uCount;
uniform float uFrequency;
uniform float uSpread;
uniform float uTaper;
uniform float uPosition;
uniform float uPinch;
uniform float uNodes;
uniform vec2 uAngle;
uniform float uGlow;
uniform float uFalloff;
uniform float uThickness;
uniform float uBrightness;
uniform float uOpacity;
uniform float uMirror;
uniform float uShimmer;
uniform float uDepth;
uniform float uPulses;
uniform float uFade;
uniform float uGrain;
uniform vec3 uColors[6];
uniform int uColorCount;
uniform vec3 uCore;
uniform vec3 uBackground;
uniform float uOpaque;
uniform float uLight;
uniform vec4 uIntro;
uniform float uFocus[24];
uniform vec2 uFocusState;
uniform vec4 uSurges[3];
out vec4 outColor;

const float PI = 3.14159265;
const float TAU = 6.28318530;

float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

float easeInOut(float t) {
  return t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) * 0.5;
}

vec3 palette(float t) {
  if (uColorCount <= 1) return uColors[0];
  float scaled = clamp(t, 0.0, 1.0) * float(uColorCount - 1);
  int index = int(min(floor(scaled), float(uColorCount - 2)));
  return mix(uColors[index], uColors[index + 1], scaled - float(index));
}

vec2 envelope(float x) {
  float dx = x - uPinch;
  if (uNodes <= 1.0) return vec2(uSpread * abs(dx), uSpread * sign(dx));
  float k = PI * uNodes;
  float c = cos(k * (dx + 0.5));
  return vec2(uSpread * 0.5 * abs(c), -uSpread * 0.5 * k * sin(k * (dx + 0.5)) * sign(c));
}

vec2 space(vec2 p, float aspect) {
  vec2 q = (p - 0.5) * vec2(aspect, 1.0);
  q = vec2(q.x * uAngle.x + q.y * uAngle.y, -q.x * uAngle.y + q.y * uAngle.x);
  return vec2(q.x / aspect + 0.5, q.y + 0.5);
}

float hubAt(float x) {
  if (uNodes <= 1.0) return uPinch;
  float spacing = 1.0 / uNodes;
  return uPinch - 0.5 + (floor((x - uPinch + 0.5) / spacing) + 0.5) * spacing;
}

vec3 thread(float x, float i, float n) {
  float lane = uNodes <= 1.0 ? x - uPinch : (x - uPinch + 0.5) * uNodes - 0.5;
  float side = uMirror > 0.5 ? (mod(floor(lane), 2.0) < 0.5 ? -1.0 : 1.0) : 1.0;
  vec2 env = envelope(x);
  float amp = 1.0 + i * uTaper;
  float shimmer = uShimmer > 0.5 ? sin(uClock * 1.7 + i * 1.3) * 0.35 : 0.0;
  float angle = x * uFrequency + (uPhase + i * TAU / max(n, 1.0)) * side + shimmer;
  float wave = sin(angle);
  float y = uPosition - env.x * amp * wave;
  float slope = -(env.y * amp * wave + env.x * amp * cos(angle) * uFrequency);
  return vec3(y, slope, angle);
}

void main() {
  vec2 p = gl_FragCoord.xy / uResolution;
  float aspect = uResolution.x / uResolution.y;
  vec2 s = space(p, aspect);
  float x = s.x;
  float y = s.y;
  float n = float(uCount);
  float pixel = 1.0 / uResolution.y;
  float hub = hubAt(x);
  float presence = uFocusState.x;
  float settle = uFocusState.y;

  vec3 color = vec3(0.0);
  float energy = 0.0;
  float ink = 0.0;
  vec3 inkColor = vec3(0.0);

  for (int idx = 0; idx < 24; idx++) {
    if (idx >= uCount) break;
    float i = float(idx);
    float ci = n > 1.0 ? i / (n - 1.0) : 0.0;

    float head = 2.0;
    float bead = 0.0;
    float born = 1.0;
    if (uIntro.w > 0.5) {
      float progress = clamp((uIntro.x - i * uIntro.y) / uIntro.z, 0.0, 1.0);
      head = mix(-0.06, 1.06, easeInOut(progress));
      bead = sin(PI * progress);
      born = progress > 0.0 ? smoothstep(-0.05, 0.03, head) : 0.0;
    }
    if (born <= 0.0) continue;

    bool tip = x > head;
    vec3 lead = bead > 0.0 || tip ? thread(head, i, n) : vec3(0.0);
    vec3 t = tip ? lead : thread(x, i, n);

    float focus = uFocus[idx];
    float spot = tip ? head : x;
    float twist = uDepth * smoothstep(0.0, 0.07, abs(spot - hubAt(spot)));
    float depth = 0.5 + 0.5 * cos(t.z);
    float front = mix(1.0, 0.3 + 0.7 * depth, twist);
    float width = uThickness * mix(1.0, 0.55 + 0.7 * depth, twist) * (1.0 + 0.3 * focus * presence);

    float d;
    if (tip) {
      float back = head - 0.02;
      vec2 a = vec2(back * aspect, thread(back, i, n).x);
      vec2 b = vec2(head * aspect, lead.x);
      vec2 pa = vec2(x * aspect, y) - a;
      vec2 ba = b - a;
      d = length(pa - ba * clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0));
    } else {
      float bend = t.y * smoothstep(0.0, 0.04, abs(x - hub));
      d = abs(y - t.x) / sqrt(1.0 + bend * bend / (aspect * aspect));
    }
    float g = uGlow / pow(max(d / width, pixel * 0.35), uFalloff) * front * born;
    float onLine = exp(-d / (width * 0.012));

    if (bead > 0.0) {
      vec2 near = vec2((x - head) * aspect, y - lead.x);
      g *= 1.0 + bead * 1.6 * exp(-dot(near, near) / 0.0025);
    }

    float light = 0.0;
    for (int k = 0; k < 3; k++) {
      vec4 surge = uSurges[k];
      if (surge.w <= 0.0) continue;
      float progress = clamp((surge.y - i * 0.050) / 1.60, 0.0, 1.0);
      if (progress <= 0.0 || progress >= 1.0) continue;
      float lead = mix(surge.x, surge.z > 0.0 ? 1.12 : -0.12, easeInOut(progress));
      float along = (x - lead) * surge.z * aspect;
      float trail = along < 0.0 ? exp(along / 0.24) : exp(-along * along / 0.0009);
      light += trail * sin(PI * progress);
    }
    g *= 1.0 + light * (0.12 + 2.8 * onLine);

    if (uPulses > 0.0) {
      float travel = abs(x - hub);
      float pulse = pow(0.5 + 0.5 * sin(travel * 16.0 + uClock * 2.2 + i * 1.9), 24.0);
      g *= 1.0 + uPulses * 5.0 * pulse * onLine;
    }

    float sheen = pow(0.5 + 0.5 * sin(abs(x - hub) * 11.0 + uClock * 1.4), 10.0);
    float lift = focus * presence;
    g *= (1.0 - settle * (1.0 - focus)) * (1.0 + lift * (0.9 + 1.4 * sheen * onLine));

    vec3 tint = mix(palette(ci), uCore, 0.3 * lift);
    color += g * tint;
    energy += g;
    float stroke = smoothstep(0.45, 1.3, g);
    inkColor += tint * stroke;
    ink += stroke;
  }

  float fade = 1.0;
  if (uFade > 0.0) {
    float edge = min(x, 1.0 - x);
    float f = clamp(edge / max(uFade * 0.5, 0.001), 0.0, 1.0);
    fade = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  }
  float core = smoothstep(0.5, 2.2, energy);
  color = mix(color, uCore * energy, core * 0.5);
  color *= uBrightness * fade;
  float alpha = clamp(energy * fade, 0.0, 1.0) * uOpacity;
  float grain = (hash(gl_FragCoord.xy + fract(uClock) * 97.0) - 0.5) * uGrain;

  if (uLight < 0.5) {
    vec3 rgb = max(color * alpha * (1.0 + grain * 2.0), 0.0);
    if (uOpaque > 0.5) {
      outColor = vec4(min(uBackground * (1.0 - alpha) + rgb, 1.0), 1.0);
    } else {
      outColor = vec4(rgb, alpha);
    }
  } else {
    ink *= fade;
    vec3 hue = ink > 0.0001 ? inkColor / ink : palette(0.5);
    float body = clamp(ink, 0.0, 1.0);
    float haze = clamp(1.0 - exp(-energy * fade * 0.3), 0.0, 1.0) * 0.12;
    float focal = smoothstep(2.0, 9.0, energy * fade) * 0.25;
    float cover = clamp((body * 0.9 + (haze + focal) * (1.0 - body)) * (1.0 + grain * 2.0), 0.0, 0.95) * uOpacity;
    vec3 stroke = hue;
    if (uOpaque > 0.5) {
      outColor = vec4(mix(uBackground, stroke, cover), 1.0);
    } else {
      outColor = vec4(stroke * cover, cover);
    }
  }
}`,w=(a,b,c)=>Math.min(c,Math.max(b,a)),x=null,y=(a,b)=>{if("transparent"===a)return null;if("u"<typeof document||(x||(x=document.createElement("canvas").getContext("2d")),!x))return b;x.fillStyle="#000000",x.fillStyle=a;let c=x.fillStyle;if(c.startsWith("#")){let a=parseInt(c.slice(1),16);return[(a>>16&255)/255,(a>>8&255)/255,(255&a)/255]}let d=/rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?/.exec(c);return d?void 0!==d[4]&&0===Number(d[4])?null:[Number(d[1])/255,Number(d[2])/255,Number(d[3])/255]:b},z=a=>Math.min(.12,.9/Math.max(a-1,1)),A=(a,b,c)=>{let d=(a[0]-.5)*b,e=.5-a[1],f=Math.cos(c),g=Math.sin(c);return[(d*f+e*g)/b+.5,-d*g+e*f+.5]},B=(a,b,c,d,e)=>{let f=a.nodes<=1?b-a.pinch:(b-a.pinch+.5)*a.nodes-.5,g=a.mirror&&.5>(Math.floor(f)%2+2)%2?-1:1,h=b-a.pinch,i=a.nodes<=1?a.spread*Math.abs(h):.5*a.spread*Math.abs(Math.cos(Math.PI*a.nodes*(h+.5))),j=a.shimmer?.35*Math.sin(1.7*e+1.3*c):0,k=b*a.frequency+(d+c*t/Math.max(a.count,1))*g+j;return a.position-i*(1+c*a.taper)*Math.sin(k)},C=(a,b,c)=>{let d=a.createShader(b);return d?(a.shaderSource(d,c),a.compileShader(d),a.getShaderParameter(d,a.COMPILE_STATUS))?d:(a.deleteShader(d),null):null},D=()=>window.matchMedia?.("(prefers-reduced-motion: reduce)").matches??!1;function E({colors:a=["#5227FF","#FF9FFC"],coreColor:d="#FFFFFF",backgroundColor:e="transparent",lightMode:f=!1,threadCount:g=6,speed:h=.2,frequency:i=5,spread:j=.18,taper:k=1,position:l=.5,pinch:m=.5,nodes:n=1,angle:o=0,glow:p=.02,falloff:q=.6,thickness:r=1.1,brightness:s=.6,opacity:t=1,depth:x=0,pulses:F=0,mirror:G=!0,shimmer:H=!1,fade:I=0,grain:J=.05,intro:K=!0,mouseInteraction:L=!0,mouseStrength:M=.5,pulseOnClick:N=!0,paused:O=!1,dpr:P=2,className:Q="",style:R}){let S=(0,c.useRef)(null),T=a.join("|"),U=(0,c.useMemo)(()=>T.split("|").slice(0,6).map(a=>y(a,[1,1,1])??[1,1,1]),[T]),V=(0,c.useMemo)(()=>y(d,[1,1,1])??[1,1,1],[d]),W=(0,c.useMemo)(()=>y(e,null),[e]),X=(0,c.useMemo)(()=>({palette:U.length?U:[[1,1,1]],core:V,paper:W,lightMode:f,count:w(Math.round(g),1,24),speed:h,frequency:i,spread:j,taper:k,position:l,pinch:m,nodes:w(Math.round(n),1,6),angle:o*Math.PI/180,glow:Math.max(0,p),falloff:Math.max(.05,q),thickness:Math.max(.05,r),brightness:Math.max(0,s),opacity:w(t,0,1),depth:w(x,0,1),pulses:Math.max(0,F),mirror:G,shimmer:H,fade:w(I,0,1),grain:"number"==typeof J?Math.max(0,J):.05*!!J,intro:K,mouseInteraction:L,mouseStrength:w(M,0,1),pulseOnClick:N,paused:O,dpr:Math.max(.5,P)}),[U,V,W,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,x,F,G,H,I,J,K,L,M,N,O,P]),Y=(0,c.useRef)(X);return(0,c.useEffect)(()=>{Y.current=X},[X]),(0,c.useEffect)(()=>{let a=S.current;if(!a)return;let b=document.createElement("canvas");b.className="web-threads-canvas",a.appendChild(b);let c=b.getContext("webgl2",{alpha:!0,antialias:!1,depth:!1,stencil:!1,premultipliedAlpha:!0,powerPreference:"high-performance"});if(!c)return void b.remove();let d=C(c,c.VERTEX_SHADER,u),e=C(c,c.FRAGMENT_SHADER,v),f=c.createProgram();if(!d||!e||!f)return void b.remove();if(c.attachShader(f,d),c.attachShader(f,e),c.bindAttribLocation(f,0,"aPosition"),c.linkProgram(f),c.deleteShader(d),c.deleteShader(e),!c.getProgramParameter(f,c.LINK_STATUS)){c.deleteProgram(f),b.remove();return}let g={};["uResolution","uPhase","uClock","uCount","uFrequency","uSpread","uTaper","uPosition","uPinch","uNodes","uAngle","uGlow","uFalloff","uThickness","uBrightness","uOpacity","uMirror","uShimmer","uDepth","uPulses","uFade","uGrain","uColors","uColorCount","uCore","uBackground","uOpaque","uLight","uIntro","uFocus","uFocusState","uSurges"].forEach(a=>{g[a]=c.getUniformLocation(f,a)});let h=c.createVertexArray();c.bindVertexArray(h);let i=c.createBuffer();c.bindBuffer(c.ARRAY_BUFFER,i),c.bufferData(c.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),c.STATIC_DRAW),c.enableVertexAttribArray(0),c.vertexAttribPointer(0,2,c.FLOAT,!1,0,0),c.useProgram(f);let j=new Float32Array(18),k=new Float32Array(12),l=new Float32Array(24),m={width:1,height:1,phase:0,clock:0,last:0,raf:0,visible:!1,introAt:-1,pointer:[.5,.5],inside:!1,presence:0,settle:0,target:-1,surges:[],quiet:0,seen:null},n=()=>{let c=Y.current,d=Math.min(window.devicePixelRatio||1,c.dpr),e=Math.max(1,Math.round(a.clientWidth*d)),f=Math.max(1,Math.round(a.clientHeight*d));(e!==m.width||f!==m.height)&&(m.quiet=0,m.width=e,m.height=f,b.width=e,b.height=f)},o=a=>(a.count-1)*z(a.count)+1.25,p=a=>{if(m.raf=requestAnimationFrame(p),!m.visible||document.hidden){m.last=a;return}let b=Y.current,d=m.last?Math.min((a-m.last)/1e3,.1):1/60;m.last=a;let e=D();m.clock+=d,m.introAt<0&&(m.introAt=m.clock),b.paused||e||(m.phase+=d*b.speed);let f=((a,b,c)=>{let d=a.mouseInteraction&&m.inside;if(d){let b=m.width/Math.max(m.height,1),[d,e]=A(m.pointer,b,a.angle),f=-1,g=1/0;for(let b=0;b<a.count;b++){let h=Math.abs(B(a,d,b,m.phase,c?0:m.clock)-e);h<(b===m.target?.11:.085)&&h<g&&(f=b,g=h)}m.target=f}else m.target=-1;let e=1-Math.exp(-b/.22),f=0;for(let a=0;a<24;a++){let b=+(a===m.target);l[a]+=(b-l[a])*e,f=Math.max(f,l[a])}m.presence+=(!!d-m.presence)*(1-Math.exp(-b/.3));let g=.65*a.mouseStrength*f*m.presence;return m.settle+=(g-m.settle)*(1-Math.exp(-b/.3)),f>.002||m.presence>.002||m.settle>.002})(b,d,e);m.surges=m.surges.filter(a=>m.clock-a.at<1.6+(b.count-1)*.05);let h=b.paused||e,i=m.surges.length>0||b.intro&&!e&&m.clock-m.introAt<o(b)||f;if(m.seen!==b||i||!h?m.quiet=0:m.quiet+=1,m.seen=b,!(m.quiet>3)){let a,b,d,f;n(),a=Y.current,b=m.introAt<0?0:m.clock-m.introAt,d=a.intro&&!e&&b<o(a),c.viewport(0,0,m.width,m.height),c.uniform2f(g.uResolution,m.width,m.height),c.uniform1f(g.uPhase,m.phase),c.uniform1f(g.uClock,e?0:m.clock),c.uniform1i(g.uCount,a.count),c.uniform1f(g.uFrequency,a.frequency),c.uniform1f(g.uSpread,a.spread),c.uniform1f(g.uTaper,a.taper),c.uniform1f(g.uPosition,a.position),c.uniform1f(g.uPinch,a.pinch),c.uniform1f(g.uNodes,a.nodes),c.uniform2f(g.uAngle,Math.cos(a.angle),Math.sin(a.angle)),c.uniform1f(g.uGlow,a.glow*Math.sqrt(6/Math.max(a.count,6))),c.uniform1f(g.uFalloff,a.falloff),c.uniform1f(g.uThickness,a.thickness),c.uniform1f(g.uBrightness,a.brightness),c.uniform1f(g.uOpacity,a.opacity),c.uniform1f(g.uMirror,+!!a.mirror),c.uniform1f(g.uShimmer,a.shimmer&&!e?1:0),c.uniform1f(g.uDepth,a.depth),c.uniform1f(g.uPulses,a.pulses),c.uniform1f(g.uFade,a.fade),c.uniform1f(g.uGrain,a.grain),j.fill(0),a.palette.slice(0,6).forEach((a,b)=>j.set(a,3*b)),c.uniform3fv(g.uColors,j),c.uniform1i(g.uColorCount,Math.min(a.palette.length,6)),c.uniform3f(g.uCore,a.core[0],a.core[1],a.core[2]),f=a.paper??[0,0,0],c.uniform3f(g.uBackground,f[0],f[1],f[2]),c.uniform1f(g.uOpaque,+!!a.paper),c.uniform1f(g.uLight,+!!a.lightMode),c.uniform4f(g.uIntro,b,z(a.count),1.25,+!!d),c.uniform1fv(g.uFocus,l),c.uniform2f(g.uFocusState,m.presence*(.4+.6*a.mouseStrength),m.settle),k.fill(0),m.surges.slice(-3).forEach((a,b)=>{k.set([a.x,m.clock-a.at,a.direction,1],4*b)}),c.uniform4fv(g.uSurges,k),c.bindFramebuffer(c.FRAMEBUFFER,null),c.clearColor(0,0,0,0),c.clear(c.COLOR_BUFFER_BIT),c.drawArrays(c.TRIANGLES,0,3)}},q=b=>{let c=a.getBoundingClientRect();return{x:(b.clientX-c.left)/Math.max(c.width,1),y:(b.clientY-c.top)/Math.max(c.height,1),inside:b.clientX>=c.left&&b.clientX<=c.right&&b.clientY>=c.top&&b.clientY<=c.bottom}},r=a=>{let b=q(a);m.inside=b.inside,b.inside&&(m.pointer=[b.x,b.y])},s=()=>{m.inside=!1},t=a=>{let b=Y.current;if(!b.pulseOnClick||0!==a.button||D()||a.target instanceof Element&&a.target.closest('a, button, input, textarea, select, label, [role="button"]'))return;let c=q(a);if(!c.inside)return;let d=m.width/Math.max(m.height,1),[e]=A([c.x,c.y],d,b.angle),f=e<=b.pinch?1:-1;m.surges.push({x:e,direction:f,at:m.clock}),m.surges.length>3&&m.surges.shift()},w=new IntersectionObserver(a=>{m.visible=a.some(a=>a.isIntersecting)});w.observe(a);let x=new ResizeObserver(()=>{m.quiet=0});return x.observe(a),n(),window.addEventListener("pointermove",r,{passive:!0}),window.addEventListener("pointerdown",t),document.documentElement.addEventListener("pointerleave",s),m.raf=requestAnimationFrame(p),()=>{cancelAnimationFrame(m.raf),w.disconnect(),x.disconnect(),window.removeEventListener("pointermove",r),window.removeEventListener("pointerdown",t),document.documentElement.removeEventListener("pointerleave",s),c.deleteProgram(f),c.deleteBuffer(i),c.deleteVertexArray(h),c.getExtension("WEBGL_lose_context")?.loseContext(),b.remove()}},[]),(0,b.jsx)("div",{ref:S,className:["web-threads-container",Q].filter(Boolean).join(" "),style:R})}var F=a.i(37328);a.s(["default",0,function(){let[a,e]=(0,c.useState)("fr"),f=r.f[a],[t,u]=(0,c.useState)(null),[v,w]=(0,c.useState)(null),[x,y]=(0,c.useState)(2);return(0,c.useEffect)(()=>{let a=!1;return fetch("/backend/health").then(b=>{a||u(b.ok)}).catch(()=>{a||u(!1)}),F.f.health().then(()=>(a||w(!0),F.f.listDepots())).then(b=>{!a&&b.length>0&&y(b.length)}).catch(()=>{a||w(!1)}),()=>{a=!0}},[]),(0,b.jsxs)("div",{lang:a,dir:"ar"===a?"rtl":"ltr",className:"relative min-h-screen overflow-x-clip text-[#E2E8F0]",children:[(0,b.jsxs)("div",{"aria-hidden":"true",className:"pointer-events-none fixed inset-0 z-0 bg-[#04060E]",children:[(0,b.jsx)(E,{colors:["#E5B84B","#F6D583","#38BDF8","#818CF8","#B8861D"],coreColor:"#FFFBEB",backgroundColor:"transparent",threadCount:7,spread:.22,speed:.18,frequency:4.6,glow:.028,brightness:.72,opacity:.9,depth:.35,pulses:.25,shimmer:!0,mouseInteraction:!0,mouseStrength:.6,pulseOnClick:!0,intro:!0}),(0,b.jsx)("div",{className:"absolute inset-0",style:{background:"radial-gradient(ellipse 80% 55% at 50% 0%, rgba(229, 184, 75, 0.08), transparent 65%), radial-gradient(circle at 20% 80%, rgba(56, 189, 248, 0.07), transparent 55%), linear-gradient(180deg, rgba(4, 6, 14, 0.25) 0%, rgba(4, 6, 14, 0.55) 100%)"}})]}),(0,b.jsxs)("div",{className:"relative z-10 min-h-screen",children:[(0,b.jsx)("header",{className:"astro-nav sticky top-0 z-30 border-b",children:(0,b.jsxs)("div",{className:"mx-auto flex max-w-7xl items-center justify-between px-5 py-3.5",children:[(0,b.jsxs)("div",{className:"flex items-center gap-3",children:[(0,b.jsx)("div",{className:"flex h-9 w-9 items-center justify-center rounded-lg border border-[#E5B84B]/40 bg-[#0D1426]/65 text-[#F6D583] shadow-[inset_0_1px_0_rgba(246,213,131,0.22),0_0_14px_rgba(229,184,75,0.18)]",children:(0,b.jsx)(o.f,{className:"h-4.5 w-4.5"})}),(0,b.jsxs)("div",{children:[(0,b.jsxs)("div",{className:"flex items-center gap-2",children:[(0,b.jsx)("span",{className:"font-display text-[18px] font-semibold tracking-[0.06em] text-[#F8FAFC]",children:"OEW"}),(0,b.jsx)("span",{className:"text-[12px] text-[#E5B84B]/45",children:"|"}),(0,b.jsx)("span",{className:"text-[13px] font-medium text-[#CBD5E1]",children:f.brandTitle})]}),(0,b.jsx)("p",{className:"font-mono text-[10px] uppercase tracking-[0.14em] text-[#F6D583]/70",children:"ECLIPSA OBSERVATORY • TELL ATLAS SECTOR"})]})]}),(0,b.jsxs)("div",{className:"flex items-center gap-2.5",children:[(0,b.jsx)("div",{className:"astro-well flex items-center rounded-lg p-0.5 font-mono text-[11px]",children:["fr","ar","en"].map(c=>(0,b.jsx)("button",{type:"button",onClick:()=>e(c),className:(0,s.c)("rounded-md px-2 py-1 uppercase transition-colors",a===c?"border border-[#E5B84B]/35 bg-[#E5B84B]/20 font-medium text-[#F6D583]":"text-[#94A3B8] hover:text-[#E2E8F0]"),children:c},c))}),(0,b.jsxs)(d.default,{href:"/cockpit",className:"astro-btn-gold inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-[12px] font-semibold",children:[(0,b.jsx)("span",{children:f.landing.enterCockpit}),(0,b.jsx)(g,{className:"h-3.5 w-3.5"})]})]})]})}),(0,b.jsxs)("main",{className:"mx-auto max-w-7xl px-5 py-12 lg:py-16",children:[(0,b.jsxs)("div",{className:"grid grid-cols-1 items-center gap-10 lg:grid-cols-12",children:[(0,b.jsxs)("div",{className:"cosmic-enter space-y-6 lg:col-span-7",style:{"--stagger":0},children:[(0,b.jsxs)("div",{className:"astro-well inline-flex items-center gap-2 rounded-lg px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-[#F6D583]",children:[(0,b.jsx)(n.f,{className:"h-3.5 w-3.5 text-[#E5B84B]"}),(0,b.jsx)("span",{children:f.landing.badge})]}),(0,b.jsx)("h1",{className:"font-display text-[34px] font-medium leading-[1.1] tracking-[-0.03em] text-[#F8FAFC] sm:text-[46px]",children:f.landing.headline}),(0,b.jsx)("p",{className:"max-w-2xl text-[15px] leading-relaxed text-[#CBD5E1]/90",children:f.landing.subhead}),(0,b.jsxs)("div",{className:"flex flex-wrap items-center gap-3 pt-1",children:[(0,b.jsxs)(d.default,{href:"/cockpit",className:"astro-btn-gold inline-flex items-center gap-2 rounded-xl px-5 py-3 text-[13px] font-semibold",children:[(0,b.jsx)(j.f,{className:"h-4 w-4"}),(0,b.jsx)("span",{children:f.landing.enterCockpit}),(0,b.jsx)(g,{className:"h-4 w-4"})]}),(0,b.jsxs)(d.default,{href:"/workspace",className:"astro-glass astro-hover inline-flex items-center gap-2 rounded-xl px-5 py-3 text-[13px] font-medium text-[#E2E8F0]",children:[(0,b.jsx)(m.f,{className:"h-4 w-4 text-[#E5B84B]"}),(0,b.jsx)("span",{children:f.landing.openAnalytics})]})]}),(0,b.jsxs)("div",{className:"grid grid-cols-1 gap-3 pt-2 sm:grid-cols-3",children:[(0,b.jsxs)("div",{className:"astro-glass rounded-xl px-3.5 py-3",children:[(0,b.jsxs)("div",{className:"flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]",children:[(0,b.jsx)("span",{children:"P2/P3 Wildfire API"}),(0,b.jsx)("span",{className:(0,s.c)("h-2 w-2 rounded-full",t?"bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]":"bg-[#E5B84B]")})]}),(0,b.jsx)("p",{className:"mt-1.5 font-mono text-[12px] font-medium text-[#E2E8F0] tabular-nums",children:t?"ONLINE (:8000)":"DEMO READY"})]}),(0,b.jsxs)("div",{className:"astro-glass rounded-xl px-3.5 py-3",children:[(0,b.jsxs)("div",{className:"flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]",children:[(0,b.jsx)("span",{children:"UAV Ops M8–M11"}),(0,b.jsx)("span",{className:(0,s.c)("h-2 w-2 rounded-full",v?"bg-[#22C55E] shadow-[0_0_8px_rgba(34,197,94,0.7)]":"bg-[#E5B84B]")})]}),(0,b.jsx)("p",{className:"mt-1.5 font-mono text-[12px] font-medium text-[#E2E8F0] tabular-nums",children:v?`ONLINE (${x} DEPOTS)`:"STANDBY"})]}),(0,b.jsxs)("div",{className:"astro-glass rounded-xl px-3.5 py-3",children:[(0,b.jsxs)("div",{className:"flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.08em] text-[#94A3B8]",children:[(0,b.jsx)("span",{children:"M0 Snapshot B"}),(0,b.jsx)(i.f,{className:"h-3.5 w-3.5 text-[#E5B84B]"})]}),(0,b.jsx)("p",{className:"mt-1.5 font-mono text-[12px] font-medium text-[#F6D583] tabular-nums",children:"81/81 VERIFIED"})]})]})]}),(0,b.jsx)("div",{className:"cosmic-enter lg:col-span-5",style:{"--stagger":2},children:(0,b.jsxs)("div",{className:"astro-glass-elevated rounded-2xl p-5",children:[(0,b.jsxs)("div",{className:"flex items-center justify-between border-b border-[#E5B84B]/18 pb-3.5",children:[(0,b.jsxs)("div",{className:"flex items-center gap-2.5",children:[(0,b.jsx)("span",{className:"h-2.5 w-2.5 rounded-full bg-[#EF4444] shadow-[0_0_10px_rgba(239,68,68,0.65)]"}),(0,b.jsx)("span",{className:"font-display text-[15px] font-medium text-[#F8FAFC]",children:"Incident KAB-0412 — Kabylie"})]}),(0,b.jsx)("span",{className:"rounded-md border border-[#E5B84B]/35 bg-[#E5B84B]/15 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-[#F6D583]",children:"SIMULATION"})]}),(0,b.jsxs)("div",{className:"mt-4 space-y-2.5 text-[12px]",children:[(0,b.jsxs)("div",{className:"astro-well flex items-center justify-between rounded-xl p-3",children:[(0,b.jsxs)("span",{className:"flex items-center gap-2 text-[#CBD5E1]",children:[(0,b.jsx)(l.f,{className:"h-4 w-4 text-[#F6D583]"}),"Détections FIRMS + EONET"]}),(0,b.jsx)("span",{className:"font-mono font-medium text-[#F6D583] tabular-nums",children:"96 MW Peak"})]}),(0,b.jsxs)("div",{className:"astro-well flex items-center justify-between rounded-xl p-3",children:[(0,b.jsxs)("span",{className:"flex items-center gap-2 text-[#CBD5E1]",children:[(0,b.jsx)(q.f,{className:"h-4 w-4 text-[#38BDF8]"}),"Propagation +1h / +3h / +6h"]}),(0,b.jsx)("span",{className:"font-mono text-[#38BDF8] tabular-nums",children:"28 km/h NO"})]}),(0,b.jsxs)("div",{className:"astro-well flex items-center justify-between rounded-xl p-3",children:[(0,b.jsxs)("span",{className:"flex items-center gap-2 text-[#CBD5E1]",children:[(0,b.jsx)(p.f,{className:"h-4 w-4 text-[#EF4444]"}),"GF-02 Hôpital Azazga"]}),(0,b.jsx)("span",{className:"rounded-md border border-[#EF4444]/35 bg-[#EF4444]/15 px-2 py-0.5 font-mono text-[10px] font-medium text-[#FCA5A5] tabular-nums",children:"ETI 1h 50m"})]}),(0,b.jsxs)("div",{className:"astro-well rounded-xl border-[#E5B84B]/30 p-3.5",children:[(0,b.jsxs)("div",{className:"flex items-center justify-between",children:[(0,b.jsxs)("span",{className:"flex items-center gap-1.5 font-medium text-[#F6D583]",children:[(0,b.jsx)(h.f,{className:"h-4 w-4 text-[#E5B84B]"}),"Atlas-Recon-X1 • DEPOT-TIZI"]}),(0,b.jsx)("span",{className:"rounded-md border border-[#22C55E]/40 bg-[#22C55E]/20 px-2 py-0.5 font-mono text-[10px] font-medium text-[#4ADE80]",children:"GO (simulé)"})]}),(0,b.jsxs)("div",{className:"mt-2.5 grid grid-cols-2 gap-2 font-mono text-[11px] text-[#CBD5E1] tabular-nums",children:[(0,b.jsx)("div",{children:"Couverture: 96 %"}),(0,b.jsx)("div",{className:"text-right text-[#4ADE80]",children:"Batterie retour: 24 %"})]})]})]}),(0,b.jsx)("div",{className:"mt-4 pt-1",children:(0,b.jsxs)(d.default,{href:"/cockpit",className:"astro-well astro-hover flex w-full items-center justify-center gap-2 rounded-xl py-2.5 font-mono text-[11px] font-medium uppercase tracking-wider text-[#F6D583]",children:[(0,b.jsx)("span",{children:"Entrer dans le Cockpit Interactif"}),(0,b.jsx)(g,{className:"h-3.5 w-3.5"})]})})]})})]}),(0,b.jsx)("section",{className:"mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4",children:[{step:"M0",title:"Ingestion Déterministe",desc:"15 000 détections FIRMS, 5 773 grilles vent/pente, 4 géofences protégées et 2 dépôts UAV vérifiés par manifeste SHA-256.",icon:k.f,accent:"text-[#F6D583]"},{step:"P2 / P3",title:"Propagation & Alertes",desc:"Front de feu anisotrope (+1h/+3h/+6h), intersections Shapely ETI, score pondéré et journal d'audit des alertes.",icon:l.f,accent:"text-[#E5B84B]"},{step:"M8 – M11",title:"Faisabilité & Batterie UAV",desc:"Vérification vent/rafales, planification lawnmower multi-sorties, réserve retour 20 %, fenêtres de lancement et RTB.",icon:h.f,accent:"text-[#38BDF8]"},{step:"UI / WS",title:"Cockpit Temps Réel",desc:"Lecture WebSocket télémétrie drone, injection d'événements scénario Avant/Après, export PDF et bascule FR / AR / EN.",icon:o.f,accent:"text-[#F6D583]"}].map((a,c)=>{let d=a.icon;return(0,b.jsxs)("div",{className:"astro-glass astro-hover cosmic-enter rounded-xl p-4.5",style:{"--stagger":c+3},children:[(0,b.jsxs)("div",{className:"flex items-center justify-between",children:[(0,b.jsxs)("span",{className:"font-mono text-[10px] font-medium uppercase tracking-[0.12em] text-[#F6D583]/70",children:["MODULE ",a.step]}),(0,b.jsx)(d,{className:(0,s.c)("h-4 w-4",a.accent)})]}),(0,b.jsx)("h2",{className:"mt-2.5 font-display text-[15px] font-medium text-[#F8FAFC]",children:a.title}),(0,b.jsx)("p",{className:"mt-1.5 text-[12px] leading-relaxed text-[#CBD5E1]/80",children:a.desc})]},a.step)})}),(0,b.jsx)("footer",{className:"mt-12 border-t border-[#E5B84B]/18 pt-5 text-center font-mono text-[11px] text-[#94A3B8]",children:f.landing.disclaimer})]})]})]})}],31713)}]);