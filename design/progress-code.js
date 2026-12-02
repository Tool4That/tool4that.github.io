/* The Cyber progress code: one text that carries a learner's right and to-retry results from every Cyber tool and,
   per measured item, its mastery steps. Format CY2 is written; CY1 and CY2 are read. Public and data-free; ES5 (var
   only, no code from strings), so the oldest browsers the tools support read it. This file is plain ASCII: characters
   outside it are written as \u escapes.

   Records: { g: "0120..." }, one digit per slot in the tool's registry order: 0 untouched, 1 to retry, 2 right.
   Mastery: { g: [v, v, ...] }, one whole number per slot beside its digit (the step value):
     0                                   not measured
     digit 2:  1 + t + 3c + 9h + 36f     1 to 72: t time step 0..2, c clean repeats 0..2 (2 = two or more), h help
                                         step 0..3 (3 = three or more hints, or any shown answer), f 1 = right first time
     digit 1:  1 + h + 4(n - 1)          1 to 12: h help step 0..3, n tries 1..3 (3 = three or more)
   The writer keeps a value only when it is a whole number in range for its digit, and writes 0 otherwise.

   Code: "CY2-" + body + two check characters, in Crockford base32 (0-9 and A-Z without I, L, O, and U), 5 bits a
   character, most significant bit first. group() shows the first four characters, then groups of ten. With nothing to
   carry the body is empty and the code is "CY2-SZ". Body bits:
     Elias-gamma(S + 1), S the number of sections (1 to 63); then per section, in ascending tag:
       Elias-gamma(tag - previous tag) (the previous tag starts at 0; tags run 1 to 63), Elias-gamma(bits + 1), and that
       many payload bits (0 to 131,070);
     then zero bits to fill the last character (at most 4).
   Tag 1 holds the items; tag 2 holds Placement Check's results; tags 3 to 63 are free for later use. A reader hands
   back the bits of every section after the items in sections[tag], and lists a tag it does not know (3 to 63) in
   skipped, so data can be added later without a version change. Refused as damaged: S of 0 with a body, a section count above the sections present, a
   length that runs past the body, more than 4 padding bits, a 1 among the padding bits, and a tag above 63.

   Section 1, the items: one stream from a binary arithmetic coder (ac: 24-bit low and high, bit-by-bit output, carry
   free). Each decision has its own adaptive model, a pair of counts [c0, c1] that starts at [1, 1], adds 2 to the
   count of the bit seen, and halves both (upward) when their sum passes 128; the chance of a 0 is
   floor(4096 * c0 / (c0 + c1)) in 4096ths, or 2048 for a decision at even odds. items() drives the writer and the
   reader alike. In stream order: d, the detail level (1 time in three steps, 2 time in two steps, 3 time left out, 4
   time and clean repeats left out, and an item to retry carries its tries alone);
   K, the segments; per segment with a mark, in ascending g: Elias-gamma(g - previous g) and Elias-gamma(n), the slots
   carried (1 to 4,095), all at even odds; then per slot: touched, right, measured, and for a measured right slot f,
   the help step, the clean repeats, and the time step (as d allows), or for a measured to-retry slot the tries and the
   help step, each chosen by the context of the slot before it (level 4 reads clean repeats as 2 and the help step of
   an item to retry as 0). The writer builds the code at detail level 1 and steps down to 2, 3, then 4, while it is
   longer than 1,818 characters (1,999 as copied, group spaces included); the codec test proves that level 4 fits for
   every record of up to 1,881 slots with a 125-bit placement section (the writer's largest is 113 bits). The reader encodes what it read again and
   compares, so only a stream a writer can produce reads, and it refuses a stream that carries more than 8,191 slots in
   all, so one read costs little whatever the paste.

   Check characters: over the symbols of "2" + body (the version digit is the seed, so a CY1 body under CY2- fails),
   r = 0, then r = W*r XOR symbol for each symbol, and the check is W*r, in GF(32) with polynomial x^5 + x^2 + 1; W is
   30 for the first character (CY1's own check) and 29 for the second. Every single changed character and every swap
   of two neighbors changes the first; the section lengths make a code cut short, or with a character added or
   dropped, fail.

   Section 2, Placement Check's results (t4t.place.windows, t4t.place.unix, and t4t.place.cisco), most significant bit
   first:
     format              2 bits, 0
     windows entry, unix entry, cisco entry, in that order; each:
       taken             1 bit (1 for a valid record: v 1, k its system, b 0 to 2, r 0 to 4, a a list)
       if taken:         strength 2 bits (0 to 2), area count 3 bits (written 0 to 4; read 0 to 5), and 7 bits per
                         area id (whole numbers 0 to 127, each once, in the record's order)
     then, per entry taken, in the same order: reach, 3 bits (0 to 4)
   At most 2 + 3 x (1 + 2 + 3 + 4 x 7) + 3 x 3 = 113 bits. The section is left out when no system has a result, and a
   code may hold it alone. Its reader takes a format of 0 only and passes over bits after the last reach.

   CY1 (read only): "CY1-" + payload + one check character (W 30 over "1" + payload); the payload holds the segment
   count, then per segment its g gap, its slot count, a mode bit, and its states (dense or runs).

   Two marked parts:
   - encode: the exact text of CODE_ENC in prepare_tool.py, which every Cyber tool page's site bar carries. It defines
     T4T_CODE = { A, mul(x, w), check(symbols, w) -> check character (CY1's when w is left out), trim,
     encode(records, mastery, extra) -> "CY2-..." (extra: {tag: [bits]} for tags 2 to 63), group(code) -> groups of
     ten, rec(key, raw) -> {g, s, k} or null (one t4t.done.<k> value checked), held(raw) -> {g: digits}
     (t4t.done.held), max(a, b) (per-slot maximum), how(g, k, digits, raw) -> [v, ...] (one t4t.mastery.<k> record,
     each entry [n, w, h, r, c, b, t, T, q] packed to its step value; an entry that disagrees with its digit packs to
     0), heldHow(raw) -> {g: [v, ...]} (t4t.mastery.held), collect(storage) -> {rec: {g: digits}, how: {g: [v, ...]},
     clash: bool, place: [bits] or null, placeN} (every valid record with held entries merged in; two keys that claim
     one g are both left out, along with any held entry for that g, and clash is true; place is section 2 and placeN
     the systems it carries), place(storage) -> [bits] or null (section 2 from the t4t.place.<system> records; it reads
     getItem alone), ac and items (the coder and the stream walk, which the decode part reuses) }.
     prepare_tool.py --check-codec confirms the two copies match byte for byte.
   - decode: My Cyber progress carries it after the encode part. T4T_CODE.read(text, known) finds the code inside a
     longer paste: it drops soft hyphens and zero-width characters (U+00AD, U+200B to U+200D, U+2060, U+FEFF) and the
     "> " marks of a quoted email, reads typed dashes as hyphens, O as 0 and I or L as 1, and drops spaces, line
     breaks, and hyphens after the prefix. The run ends where another code begins, so the first of two codes reads
     alone. When the whole run fails, it tries shorter runs that end where a word ends, longest first, and takes the
     first that passes the check characters and the structure (so words after the code, such as a sign-off, read). A
     shorter run never stops between two groups of a grouped code (a word of the group size, five in CY1 and ten in
     CY2, then a word of one to that many code characters, both in one letter case or with digits only on one side),
     so a code with one typo never reads as the start of a code. It gives one of
       {kind: "ok", version: 1, records}                       a valid CY1 code (no mastery key)
       {kind: "ok", version: 2, records, mastery, coarse, detail, sections, skipped}
                                                               a valid CY2 code; detail is the detail level (1 to 4),
                                                               coarse is true for 2 to 4
       {kind: "damaged"}                                       a typo, a missing piece, or a broken structure
       {kind: "newer"}                                         CY3- or later, or a detail level above 4
       {kind: "dl"}                                            a Defense Ladder code (DL1-), and no CY code
       {kind: "other"}                                         any other text
       {kind: "long"}                                          a paste over 20,000 characters
     known (optional): {g: slot count} for the segments the page knows; a code whose n tops a known count by more
     than 256 reads as damaged. T4T_CODE.placeRead(bits) reads section 2 (sections[2]): {windows, unix, cisco}, each
     null (still to take) or {b: strength, r: reach, a: [area ids]}, or null for a section it cannot take (a format
     above 0, a strength of 3, an area count of 6 or 7, or bits that end before every reach); a page that gets null
     treats tag 2 as a part it learns about in a later update. */
/*@encode*/
var T4T_CODE=(function(){var A='0123456789ABCDEFGHJKMNPQRSTVWXYZ',has=Object.prototype.hasOwnProperty;
function mul(x,y){var r=0;y=y||30;while(y){if(y&1)r^=x;y>>=1;x<<=1;if(x&32)x^=37;}return r;}
function check(s,w){var r=0,i;for(i=0;i<s.length;i++)r=mul(r,w)^A.indexOf(s.charAt(i));return A.charAt(mul(r,w));}
function trim(s){return String(s).replace(/0+$/,'');}
function seg(g,s){return typeof g==='number'&&g===Math.floor(g)&&g>=1&&g<=63&&typeof s==='string'&&/^[012]*$/.test(s)&&trim(s).length<=4095;}
function gam(b,v){var s=v.toString(2),i;for(i=1;i<s.length;i++)b.push(0);for(i=0;i<s.length;i++)b.push(s.charAt(i)==='1'?1:0);}
function ac(src,at,len){var lo=0,hi=16777215,pend=0,out=[],v=0,p=0,i,io;
function nx(){return p++<len?src[at+p-1]:0;}
function put(b){out.push(b);for(;pend;pend--)out.push(1-b);}
if(src)for(i=0;i<24;i++)v=v*2+nx();
io={b:function(m,b){var q=m?Math.floor(4096*m[0]/(m[0]+m[1])):2048,mid=lo+Math.floor((hi-lo+1)*q/4096)-1;
if(src)b=v>mid?1:0;
if(b)lo=mid+1;else hi=mid;
if(m){m[b]+=2;if(m[0]+m[1]>128){m[0]=(m[0]+1)>>1;m[1]=(m[1]+1)>>1;}}
for(;;){if(hi<8388608){if(!src)put(0);}else if(lo>=8388608){if(!src)put(1);lo-=8388608;hi-=8388608;v-=8388608;}
else if(lo>=4194304&&hi<12582912){pend++;lo-=4194304;hi-=4194304;v-=4194304;}else break;
lo*=2;hi=hi*2+1;if(src)v=v*2+nx();}
return b;},
n:function(x,top){var z=0,y=1,s,i;
if(src){while(!io.b(null,0))if(++z>12)throw 0;while(z--)y=y*2+io.b(null,0);if(y>top)throw 0;return y;}
s=x.toString(2);for(i=1;i<s.length;i++)io.b(null,0);for(i=0;i<s.length;i++)io.b(null,+s.charAt(i));return x;},
end:function(){pend++;put(lo<4194304?0:1);return out;}};
return io;}
function mk(n){var a=[];while(n--)a.push([1,1]);return a;}
function items(io,segs,d,known){var T=mk(3),R=mk(3),Me=mk(2),F=mk(2),H=mk(12),Cl=mk(6),B=mk(6),N=mk(6),Hr=mk(12),K,j,g=0,n,i,s,x,sg,dg,hw,ps,pm,pf,ph,pc,pb,pn,pq,t,c,h,f,z=!segs.length,u=0;
d=io.n(d,63);if(d>4)throw 1;
K=io.n(segs.length,63);
for(j=0;j<K;j++){sg=segs[j]||[0,'',[]];g+=io.n(sg[0]-g,63);if(g>63)throw 0;
n=io.n(sg[1].length,4095);if(known&&has.call(known,g)&&n>known[g]+256||z&&(u+=n)>8191)throw 0;
dg='';hw=[];ps=0;pm=1;pf=1;ph=0;pc=0;pb=0;pn=0;pq=0;
for(i=0;i<n;i++){s=+sg[1].charAt(i)||0;x=sg[2][i];
s=io.b(T[ps],s?1:0)?(io.b(R[ps],s>1?1:0)?2:1):0;ps=s;dg+=s;
if(!s){hw.push(0);continue;}
x=typeof x==='number'&&x===Math.floor(x)&&x>0&&x<=(s>1?72:12)?x:0;
if(!io.b(Me[pm],x?1:0)){pm=0;hw.push(0);continue;}
pm=1;x-=1;
if(s>1){t=x%3;c=(x-t)/3%3;h=(x-x%9)/9%4;f=x<36?0:1;
f=io.b(F[pf],f);pf=f;
h=io.b(H[ph],h?1:0)?(io.b(H[4+ph],h>1?1:0)?(io.b(H[8+ph],h>2?1:0)?3:2):1):0;ph=h;
c=d>3?2:io.b(Cl[pc],c?1:0)?(io.b(Cl[3+pc],c>1?1:0)?2:1):0;pc=c;
t=d<3&&io.b(B[pb],t?1:0)?(d<2&&io.b(B[3+pb],t>1?1:0)?2:1):0;pb=t;
hw.push(1+t+3*c+9*h+36*f);}
else{h=x%4;c=(x-h)/4;
c=io.b(N[pn],c?1:0)?(io.b(N[3+pn],c>1?1:0)?2:1):0;pn=c;
h=d<4&&io.b(Hr[pq],h?1:0)?(io.b(Hr[4+pq],h>1?1:0)?(io.b(Hr[8+pq],h>2?1:0)?3:2):1):0;pq=h;
hw.push(1+h+4*c);}}
if(!/[12]$/.test(dg))throw 0;
segs[j]=[g,dg,hw];}
return d;}
function build(rec,how,extra,d){var b=[],gs=[],ss=[],segs=[],k,i,io,p=0,o='',u=0;
for(k in rec)if(has.call(rec,k)&&/^[1-9]\d?$/.test(k)&&seg(+k,rec[k])&&trim(rec[k]))gs.push(+k);
gs.sort(function(x,y){return x-y;});
for(i=0;i<gs.length&&(u+=trim(rec[gs[i]]).length)<8192;i++)segs.push([gs[i],trim(rec[gs[i]]),how&&has.call(how,gs[i])&&how[gs[i]]||[]]);
if(segs.length){io=ac();items(io,segs,d);ss.push([1,io.end()]);}
for(k in extra)if(has.call(extra,k)&&/^[1-9]\d?$/.test(k)&&+k>1&&+k<64&&extra[k]&&extra[k].length<131071)ss.push([+k,extra[k]]);
ss.sort(function(x,y){return x[0]-y[0];});
if(ss.length)gam(b,ss.length+1);
for(i=0;i<ss.length;i++){gam(b,ss[i][0]-p);p=ss[i][0];gam(b,ss[i][1].length+1);b=b.concat(ss[i][1]);}
while(b.length%5)b.push(0);
for(i=0;i<b.length;i+=5)o+=A.charAt(b[i]*16+b[i+1]*8+b[i+2]*4+b[i+3]*2+b[i+4]);
return 'CY2-'+o+check('2'+o)+check('2'+o,29);}
function encode(rec,how,extra){var d=1,c=build(rec,how,extra,d);while(c.length>1818&&d<4)c=build(rec,how,extra,++d);return c;}
function group(c){return c.slice(0,4)+c.slice(4).replace(/(.{10})(?=.)/g,'$1 ');}
function rec(key,raw){var o;try{o=JSON.parse(raw);}catch(e){return null;}
return o&&o.v===1&&typeof o.k==='string'&&'t4t.done.'+o.k===key&&seg(o.g,o.s)?{g:o.g,s:trim(o.s),k:o.k}:null;}
function held(raw){var o,h,k,out={};try{o=JSON.parse(raw);}catch(e){return out;}h=o&&o.v===1?o.held:null;
if(h&&typeof h==='object')for(k in h)if(has.call(h,k)&&/^[1-9]\d?$/.test(k)&&seg(+k,h[k])&&trim(h[k]))out[k]=trim(h[k]);return out;}
function max(a,b){var o='',i,x,y,n=Math.max(a.length,b.length);for(i=0;i<n;i++){x=a.charAt(i)||'0';y=b.charAt(i)||'0';o+=x>y?x:y;}return trim(o);}
function cap(x,top){return typeof x==='number'&&x>=0&&x===Math.floor(x)?(x>top?top:x):-1;}
function pack(s,e){var n,w,h,c,t;if(!e||typeof e!=='object')return 0;
n=cap(e[0],3);w=cap(e[1],2);h=cap(e[2],3);c=cap(e[4],2);t=cap(e[5],2);
if(n<0||w<0||h<0||c<0||t<0||cap(e[3],1)<0)return 0;
if(e[3])h=3;
return s==='2'?(w?1+t+3*c+9*h+(w<2?36:0):0):s==='1'&&!w&&n?1+h+4*(n-1):0;}
function how(g,k,d,raw){var o,m,out=[],i;try{o=JSON.parse(raw);}catch(e){return out;}
m=o&&o.v===1&&o.g===g&&o.k===k?o.m:null;
if(m&&typeof m==='object')for(i=0;i<d.length;i++)out.push(has.call(m,i)?pack(d.charAt(i),m[i]):0);
return out;}
function heldHow(raw){var o,h,k,out={};try{o=JSON.parse(raw);}catch(e){return out;}h=o&&o.v===1?o.held:null;
if(h&&typeof h==='object')for(k in h)if(has.call(h,k)&&/^[1-9]\d?$/.test(k)&&h[k]&&typeof h[k].length==='number')out[k]=h[k];return out;}
function collect(ls){var r={},by={},bad={},hw={},clash=false,i,k,v,h,hh,g,raw,p,n=ls.length;
for(i=0;i<n;i++){k=ls.key(i);if(k==null||k==='t4t.done.held'||!/^t4t\.done\.[a-z0-9.-]+$/.test(k))continue;v=rec(k,ls.getItem(k));if(!v)continue;
if(has.call(by,v.g)){clash=true;bad[v.g]=1;}else{by[v.g]=v.k;r[v.g]=v.s;}}
for(g in bad)if(has.call(bad,g)){delete r[g];delete by[g];}
h=held(ls.getItem('t4t.done.held'));hh=heldHow(ls.getItem('t4t.mastery.held'));
for(g in h)if(has.call(h,g)&&!has.call(bad,g)){if(has.call(r,g))r[g]=max(r[g],h[g]);else{r[g]=h[g];if(has.call(hh,g))hw[g]=hh[g];}}
for(g in by)if(has.call(by,g)){raw=ls.getItem('t4t.mastery.'+by[g]);if(raw!=null)hw[g]=how(+g,by[g],r[g],raw);}
p=pl(ls);return {rec:r,how:hw,clash:clash,place:p?p.bits:null,placeN:p?p.n:0};}
function pl(ls){var K=['windows','unix','cisco'],b=[0,0],t=[],n=0,i,j,o,a,x;
function put(v,w){for(var k=w-1;k>=0;k--)b.push(v>>k&1);}
for(i=0;i<3;i++){o=null;try{o=JSON.parse(ls.getItem('t4t.place.'+K[i]));}catch(e){}
if(!o||o.v!==1||o.k!==K[i]||!(o.b===0||o.b===1||o.b===2)||!(o.r===0||o.r===1||o.r===2||o.r===3||o.r===4)||!(o.a instanceof Array)){b.push(0);continue;}
a=[];for(j=0;j<o.a.length&&a.length<4;j++){x=o.a[j];if(typeof x==='number'&&x===Math.floor(x)&&x>=0&&x<=127&&a.indexOf(x)<0)a.push(x);}
b.push(1);put(o.b,2);put(a.length,3);for(j=0;j<a.length;j++)put(a[j],7);t.push(o.r);n++;}
for(i=0;i<t.length;i++)put(t[i],3);return n?{bits:b,n:n}:null;}
function place(ls){var p=pl(ls);return p?p.bits:null;}
return {A:A,mul:mul,check:check,trim:trim,encode:encode,group:group,rec:rec,held:held,max:max,how:how,heldHow:heldHow,collect:collect,place:place,ac:ac,items:items};})();
/*@/encode*/
/*@decode*/
(function(C){
var A=C.A,mul=C.mul,has=Object.prototype.hasOwnProperty;
// CY1: the records a payload holds, or null when its structure is broken (unchanged from the CY1 release)
function parse(pay,known){
  var nb=pay.length*5,i,j,k,p=0,g=0,n,s,c,q,L,out={};
  function rd(){if(p>=nb)throw 0;var x=A.indexOf(pay.charAt((p-p%5)/5)),y=(x>>(4-p%5))&1;p++;return y;}
  function gm(top){var z=0,y=1;while(!rd())if(++z>12)throw 0;while(z--)y=y*2+rd();if(y>top)throw 0;return y;}
  try{
    if(pay){
      k=gm(64)-1;if(k<1)throw 0;
      for(j=0;j<k;j++){
        g+=gm(63);if(g>63)throw 0;
        n=gm(4095);if(known&&has.call(known,g)&&n>known[g]+256)throw 0;
        s='';
        if(!rd()){while(s.length<n)s+=rd()?(rd()?'2':'1'):'0';}
        else{q=-1;while(s.length<n){if(q<0){c=rd()*2+rd();if(c>2)throw 0;}else c=rd()?(q===2?1:2):(q===0?1:0);L=gm(4095);if(s.length+L>n)throw 0;for(i=0;i<L;i++)s+=c;q=c;}}
        if(!/[12]/.test(s)||/0$/.test(s))throw 0;
        out[g]=s;
      }
      if(nb-p>4)throw 0;
      while(p<nb)if(rd())throw 0;
    }
  }catch(e){return null;}
  return {kind:'ok',version:1,records:out};
}
// CY2: {kind:'ok', version:2, records, mastery, coarse, detail, sections, skipped}, {kind:'newer'} for a detail level this
// reader does not know, or null when the structure is broken. b holds the bits of the whole run after CY2- and nb how
// many of them form the body tried, so each shorter run reuses them. The framing (every section's tag and length, and
// the padding) is read first, so a run of the wrong length costs no decoding. The items section must equal, bit for
// bit, what the writer makes from the data read, so only text a writer can produce reads.
function parse2(b,nb,known){
  var i,j,p=0,S,tag=0,len,io,segs,d,again,at=[],out={kind:'ok',version:2,records:{},mastery:{},coarse:false,detail:1,sections:{},skipped:[]};
  function rd(){if(p>=nb)throw 0;return b[p++];}
  function gm(top,zs){var z=0,y=1;while(!rd())if(++z>zs)throw 0;while(z--)y=y*2+rd();if(y>top)throw 0;return y;}
  try{
    if(nb){
      S=gm(64,6)-1;if(S<1)throw 0;
      for(j=0;j<S;j++){
        tag+=gm(63,5);if(tag>63)throw 0;
        len=gm(131071,16)-1;if(p+len>nb)throw 0;
        at.push([tag,p,len]);p+=len;
      }
      if(nb-p>4)throw 0;
      while(p<nb)if(rd())throw 0;
      for(j=0;j<S;j++){
        tag=at[j][0];p=at[j][1];len=at[j][2];
        if(tag===1){
          segs=[];io=C.ac(b,p,len);d=C.items(io,segs,0,known);
          again=C.ac();C.items(again,segs,d);again=again.end();
          if(again.length!==len)throw 0;
          for(i=0;i<len;i++)if(again[i]!==b[p+i])throw 0;
          for(i=0;i<segs.length;i++){out.records[segs[i][0]]=segs[i][1];out.mastery[segs[i][0]]=segs[i][2];}
          out.coarse=d>1;out.detail=d;
        }else{out.sections[tag]=b.slice(p,p+len);if(tag!==2)out.skipped.push(tag);}
      }
    }
  }catch(e){return e===1?{kind:'newer'}:null;}
  return out;
}
// tag 2, Placement Check's results: {windows, unix, cisco}, each null or {b, r, a}, or null for the whole section when
// it is one this reader cannot take (a format above 0, a strength of 3, an area count of 6 or 7, or bits that end before
// every entry taken has its reach); bits past the last reach are passed over
C.placeRead=function(bits){var K=['windows','unix','cisco'],p=0,out={},got=[],i,j,n,e;
function take(w){var v=0,k;if(p+w>bits.length){p=-1;return 0;}for(k=0;k<w;k++)v=v*2+bits[p++];return v;}
if(!bits||take(2)!==0||p<0)return null;
for(i=0;i<3;i++){out[K[i]]=null;if(!take(1)){if(p<0)return null;continue;}
e={b:take(2),r:0,a:[]};n=take(3);if(p<0||e.b>2||n>5)return null;
for(j=0;j<n;j++){e.a.push(take(7));if(p<0)return null;}out[K[i]]=e;got.push(e);}
for(i=0;i<got.length;i++){got[i].r=take(3);if(p<0||got[i].r>4)return null;}
return out;};
// a word's letter case: 0 digits only, 1 upper case only, 2 lower case only, 3 both (a name such as Kate, never a group)
function kase(s){var up=/[A-Z]/.test(s),lo=/[a-z]/.test(s);return up?(lo?3:1):lo?2:0;}
// may a shorter run stop between word a and the next word b? Not when they look like two groups of one code: a has
// G characters (5 in CY1, 10 in CY2) and b one to G code characters, in the same letter case or with digits only on one side
function stop(a,b,G){if(a.length!==G||b.length>G||!/^[0-9A-HJKMNP-TV-Z]+$/i.test(b))return true;var x=kase(a),y=kase(b);return y===3||x+y===3&&x!==3&&x*y>0;}
// the last run that passed the check characters and failed its structure, with the known it was read with: a run
// fails the same way every time, so a caller that reads a growing text (the class view joins a code's lines one at a
// time) never decodes that run twice
var last={run:null,known:null};
C.read=function(text,known){
  var t=text==null?'':String(text),u,m,v,w,ws=[],body='',ends=[],bad=-1,P,Q,G,b=[],i,j,x,out,run;
  if(t.length>20000)return {kind:'long'};
  u=t.replace(/[\u00ad\u200b-\u200d\u2060\ufeff]/g,'').replace(/(^|[\r\n])[ \t]*(?:>[ \t]?)+/g,'$1').replace(/[\u2010-\u2015\u2212]/g,'-');
  m=/(^|[^0-9A-Z.])CY[ \t]*([0-9OIL]+)[ \t]*-/i.exec(u);
  if(!m)return /(^|[^0-9A-Z.])DL\d+-/i.test(u)?{kind:'dl'}:{kind:'other'};
  v=+m[2].toUpperCase().replace(/O/g,'0').replace(/[IL]/g,'1');
  if(v!==1&&v!==2)return {kind:v>2?'newer':'damaged'};
  G=v>1?10:5;P=[v];Q=[v];
  w=/^[0-9A-Z\s-]*/i.exec(u.slice(m.index+m[0].length))[0].split(/\s+/);
  // the run ends where another code begins (CY and digits, then a hyphen), so the first of two codes reads alone
  for(i=0;i<w.length&&!/^CY[0-9OIL]+-/i.test(w[i]);i++){x=w[i].replace(/-+/g,'');if(x){ws.push(x);body+=x.toUpperCase().replace(/O/g,'0').replace(/[IL]/g,'1');ends.push(body.length);}}
  if(body.length<v)return {kind:'damaged'};
  // P[i], Q[i]: the two checks' running values over the version digit and the first i characters; b: the run's bits
  // (CY2), read once for every shorter run
  for(i=0;i<body.length;i++){x=A.indexOf(body.charAt(i));if(x<0){bad=i;break;}P.push(mul(P[i])^x);Q.push(mul(Q[i],29)^x);
    if(v>1)for(j=4;j>=0;j--)b.push((x>>j)&1);}
  for(j=ends.length-1;j>=0;j--){
    i=ends[j];
    if(bad>=0&&i>bad||i<v)continue;
    if(j<ends.length-1&&!stop(ws[j],ws[j+1],G))continue;
    if(v<2){if(A.charAt(mul(P[i-1]))!==body.charAt(i-1))continue;}
    else if(A.charAt(mul(P[i-2]))!==body.charAt(i-2)||A.charAt(mul(Q[i-2],29))!==body.charAt(i-1))continue;
    run=v+body.slice(0,i);
    if(run===last.run&&known===last.known)continue;
    out=v<2?parse(body.slice(0,i-1),known):parse2(b,(i-2)*5,known);
    if(out)return out;
    last.run=run;last.known=known;
  }
  return {kind:'damaged'};
};
})(T4T_CODE);
/*@/decode*/
if(typeof module!=='undefined')module.exports=T4T_CODE;
