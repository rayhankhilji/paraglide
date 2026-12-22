// The light of a horizon seen from above, in two places: along the foot of
// the bar while it listens or works, and as the whole sky of the first run.
const QUAD = "#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}";
const HEAD = `#version 300 es
precision highp float;
uniform vec2 res; uniform float t;
out vec4 o;
const vec3 BLUE=vec3(.118,.533,.992), GREEN=vec3(.306,.8,.329), SUN=vec3(1.,.682,.098);
float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
`;

/** A canvas that draws one shader. `set` gives it numbers; nothing without WebGL. */
class Light {
  #at = {};
  constructor(canvas, shader) {
    const gl = (this.gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false }));
    this.canvas = canvas;
    if (!gl) return;
    const program = (this.program = gl.createProgram());
    for (const [kind, source] of [[gl.VERTEX_SHADER, QUAD], [gl.FRAGMENT_SHADER, HEAD + shader]]) {
      const s = gl.createShader(kind);
      gl.shaderSource(s, source);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(program, s);
    }
    gl.linkProgram(program);
    gl.useProgram(program);
  }
  #where(name) {
    return (this.#at[name] ??= this.gl.getUniformLocation(this.program, name));
  }
  image(name, unit, img) {
    const { gl } = this;
    if (!gl) return;
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
    gl.generateMipmap(gl.TEXTURE_2D);
    for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
    gl.uniform1i(this.#where(name), unit);
  }
  draw(width, height, values) {
    const { gl, canvas } = this;
    if (!gl) return;
    const [w, h] = [Math.round(width * devicePixelRatio), Math.round(height * devicePixelRatio)];
    if (canvas.width !== w || canvas.height !== h) Object.assign(canvas, { width: w, height: h });
    gl.viewport(0, 0, w, h);
    gl.uniform2f(this.#where("res"), w, h);
    for (const [name, v] of Object.entries(values)) gl.uniform1f(this.#where(name), v);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}

// power: how much light there is. level: how loud it is. gold: the sun, up.
export const barLight = (canvas) => new Light(canvas, `
uniform float power, level, gold, dark, scale;
void main(){
  vec2 px=gl_FragCoord.xy/scale; float w=res.x/scale; float x=px.x-w*.5;
  float bend=x*x/(w*3.2);
  float d=px.y-(1.+level*30.-bend);
  float sun=sin(t*2.1)*w*.34*(1.-gold)*(1.-level*.6);
  float near=exp(-pow((x-sun)/(w*.2+level*w*.16),2.));
  float air=d>0.?exp(-d/(5.+level*17.+gold*9.)):exp(d/60.);
  float veil=noise(vec2(x*.022+t*.7,t*.5))*noise(vec2(x*.05-t*.5,t*.9+4.));
  float curtain=d>0.?veil*exp(-d/(14.+level*52.))*level*1.1:0.;
  float line=exp(-d*d/2.2);
  float n=noise(vec2(x*.012+t*.35,t*.25));
  vec3 c=mix(BLUE,GREEN,smoothstep(.42,.85,n)*(.35+level*.5));
  c=mix(c,SUN,clamp(gold*(.35+near*.9),0.,1.));
  c=mix(c,vec3(1),line*near*(.25+dark*.65));
  float a=clamp((air*(.22+near*.75)+curtain+line*(.3+near*.7))*power,0.,1.);
  o=vec4(c*a,a);
}`);

// dawn: 0 is night, 1 is day. rise: how far up the camera is. mx, my: the pointer.
export const skyLight = (canvas) => new Light(canvas, `
uniform sampler2D night, day; uniform float dawn, rise, mx, my, warp;
vec3 look(sampler2D s, vec2 uv){ return texture(s,uv).rgb; }
void main(){
  vec2 uv=gl_FragCoord.xy/res; float a=res.x/res.y;
  // Cover the window with a 16:9 picture, a little larger than needed.
  float zoom=1.12-rise*.05+warp*.06;
  vec2 p=(uv-.5)/zoom; p.x*=a/(16./9.); if(a>16./9.){p.y*=(16./9.)/a; p.x/=a/(16./9.);}
  p+=vec2(mx*.006,my*.004)+.5;
  float drift=t*.0011;
  float limb=.535-pow(uv.x-.5,2.)*.42-rise*.03+my*.004;
  float h=uv.y-limb;
  // Clouds turn slowly under us; the edge of the world stays still.
  float turn=smoothstep(.02,-.35,h);
  vec2 q=p+vec2(drift*turn*8.,0.)+.0016*turn*vec2(noise(p*30.+t*.05),noise(p*26.-t*.04));
  vec3 n=look(night,q+vec2(0.,.215+rise*.02));
  vec3 e=look(day,q+vec2(0.,-.06+rise*.02));
  // Stars, only where the picture has none of its own; they go as day comes.
  vec2 g=floor(gl_FragCoord.xy/3.); float star=step(.9985,hash(g))*(.35+.65*hash(g+7.))*(.6+.4*sin(t*1.6+hash(g+3.)*40.));
  n+=star*smoothstep(.04,.22,h)*.75*(1.-smoothstep(.15,.5,dawn));
  float sx=mix(.08,.7,smoothstep(0.,1.,dawn)); vec2 sd=vec2((uv.x-sx)*a,h*(h>0.?1.:2.4)-.006); float r=length(sd);
  float low=smoothstep(.02,.4,dawn)*(1.-smoothstep(.6,.98,dawn));
  float side=exp(-abs(uv.x-sx)*2.1);
  // The colours of first light, from the limb up to the dark.
  float up=max(h,0.);
  vec3 air=mix(vec3(1.,.64,.34),vec3(.93,.72,.66),smoothstep(0.,.07,up));
  air=mix(air,vec3(.42,.63,.93),smoothstep(.03,.2,up)); air=mix(air,vec3(.07,.2,.52),smoothstep(.14,.62,up));
  air=mix(mix(vec3(.2,.42,.86),air,.35+.65*side)*(1.-up*.55),air,smoothstep(.3,.6,dawn));
  vec3 noon=vec3(1);
  float full=smoothstep(.5,1.,dawn);
  // Day comes in as the light does: a tint first, then all of it.
  vec3 tint=h>0.?mix(air,noon,full):mix(mix(vec3(.1,.24,.5),vec3(.95,.72,.6),side*.55*smoothstep(.2,.55,dawn)),noon,full);
  float front=smoothstep(.06,.62,dawn+(side-.5)*.28*(1.-dawn));
  vec3 c=mix(n,e*tint,h>0.?mix(front,1.,full)*mix(1.,.0,(1.-full)*smoothstep(.1,.75,up)*(1.-dawn)):front);
  c+=BLUE*exp(-abs(h)*(h>0.?26.:60.))*(.32+.5*low)*(1.-smoothstep(.45,.9,dawn));
  vec3 warm=mix(vec3(1.,.5,.2),vec3(1.,.86,.62),smoothstep(.35,0.,r));
  c+=warm*(exp(-r*9.)*.6+exp(-r*42.)*1.5)*low;
  c+=vec3(1.,.95,.85)*exp(-r*r*900.)*smoothstep(.05,.3,dawn)*(1.-smoothstep(.75,1.,dawn));
  c+=(hash(gl_FragCoord.xy+fract(t))-.5)*.012;
  o=vec4(clamp(c,0.,1.),1);
}`);
