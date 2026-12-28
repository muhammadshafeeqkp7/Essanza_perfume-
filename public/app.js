const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const bag=()=>{try{return JSON.parse(localStorage.bag||'{}')}catch{return{}}};
const count=()=>Object.values(bag()).reduce((x,y)=>x+y,0);
const save=c=>{localStorage.bag=JSON.stringify(c);badge()};
const badge=()=>$$('.ess-bag-n').forEach(n=>n.textContent=count()||'');
function bump(){const b=$('#essBag');if(b){b.classList.remove('bump');void b.offsetWidth;b.classList.add('bump')}}
function toast(m){let t=$('#essToast');if(!t){t=document.createElement('div');t.id='essToast';t.style.cssText='position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:#4b3a32;color:#fff;padding:10px 22px;border-radius:30px;z-index:9999;transition:.3s;opacity:0;pointer-events:none';document.body.append(t)}t.textContent=m;t.style.opacity=1;setTimeout(()=>t.style.opacity=0,3000)}
const ck=()=>(document.cookie.split('; ').find(r=>r.startsWith('csrftoken='))||'').split('=')[1]||'';
let CSRF=null;const getCsrf=force=>(!force&&CSRF)?Promise.resolve(CSRF):fetch('/api/me').then(r=>r.json()).then(m=>CSRF=m.csrf||ck()).catch(()=>ck());
async function api(u,d,retry=1){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':await getCsrf()},body:JSON.stringify(d)}),j=await r.json().catch(()=>({}));
 if(r.status===403&&retry&&/Security check/.test(j.error||'')){await getCsrf(true);return api(u,d,0)}
 if(r.status===401&&j.login){location.href='/login?next='+encodeURIComponent(location.pathname+location.search);throw new Error('Please login to continue')}
 if(!r.ok)throw new Error(j.error||`The server had a problem (HTTP ${r.status}). Please refresh the page and try again.`);return j}
document.addEventListener('click',e=>{const b=e.target.closest('[data-add]');if(!b)return;e.preventDefault();
 if(ME&&!ME.user){sessionStorage.pendingAdd=b.dataset.add;location.href='/login?next='+encodeURIComponent(location.pathname+location.search);return}
 const c=bag(),i=b.dataset.add,lim=Math.min(10,STOCK[i]??10);if((c[i]||0)>=lim){toast(lim<10?'Only '+lim+' available':'Max 10 per item');return}c[i]=(c[i]||0)+1;save(c);bump();toast('Added to bag');
 if(!b.dataset.t){b.dataset.t=b.textContent;b.textContent='Added ✓';b.classList.add('done');setTimeout(()=>{b.textContent=b.dataset.t;b.classList.remove('done');delete b.dataset.t},1300)}});
// scroll reveal
function reveal(){if(matchMedia('(prefers-reduced-motion:reduce)').matches||!('IntersectionObserver'in window))return;
 const io=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;const t=e.target;io.unobserve(t);t.classList.add('in');t.addEventListener('animationend',()=>t.classList.remove('reveal','in'),{once:true})}),{threshold:.1});
 $$('.perfume-card,.collection-card,.entry,.promo-banner,.contact-info-card,.contact-form').forEach((el,i)=>{el.classList.add('reveal');el.style.setProperty('--d',(i%3)*.1+'s');io.observe(el)})}
// contact forms -> saved in admin panel, sent to Gmail + WhatsApp
if($('#contactName'))$('.btn-submit').onclick=async()=>{try{await api('/api/contact',{name:$('#contactName').value,email:$('#contactEmail').value,message:'['+$('#contactSubject').value+'] '+$('#contactMessage').value});toast('Message sent. We will reply soon.');waAfter($('.contact-form'),`Hi Essenza, I am ${$('#contactName').value}. ${$('#contactMessage').value}`);$('.contact-form').reset()}catch(x){toast(x.message)}};
const enq=$('form[action*="formspree"]');
if(enq)enq.onsubmit=async e=>{e.preventDefault();const f=Object.fromEntries(new FormData(enq));try{await api('/api/contact',{name:f.name,phone:f.phone,email:f.email,message:`[${f.interest}] ${f.message}`});toast('Message sent. We will reply soon.');waAfter(enq,`Hi Essenza, I am ${f.name}. ${f.message}`);enq.reset()}catch(x){toast(x.message)}};
// cart + checkout
async function cartPage(){const root=$('#cart-root');if(!root)return;
 const [{products,demo},me]=await Promise.all([fetch('/api/products').then(r=>r.json()),fetch('/api/me').then(r=>r.json())]);
 const P=Object.fromEntries(products.map(p=>[p.id,p])),inr=n=>'₹'+n.toLocaleString('en-IN'),back='<a class="ess-btn ghost" href="index.html">← Continue Shopping</a>';
 const draw=()=>{const old=$('#co')?Object.fromEntries(new FormData($('#co'))):{name:me.user||'',email:me.email||'',phone:me.phone||'',method:'online'};
  const c=bag();Object.keys(c).forEach(i=>{if(P[i]&&c[i]>P[i].stock){c[i]=P[i].stock;if(c[i]<1)delete c[i];save(c)}});const ids=Object.keys(c).filter(i=>P[i]),qty=ids.reduce((s,i)=>s+c[i],0),total=ids.reduce((s,i)=>s+P[i].price*c[i],0);
  if(!ids.length){root.innerHTML=`<div class="empty"><div class="empty-ico">🛍️</div><h3>Your bag is empty</h3><p>Find a fragrance that feels like you.</p>${back}</div>`;return}
  root.innerHTML=`<div class="cart-top">${back}<h2>Your Bag <small>${qty} item${qty>1?'s':''}</small></h2></div>
  <div class="row g-4">${ids.map(i=>`<div class="col-12 col-sm-6 col-lg-4"><div class="perfume-card"><div class="perfume-img-wrap"><img src="${P[i].img}" alt="${esc(P[i].name)}" referrerpolicy="no-referrer"></div><div class="perfume-body"><div class="perfume-category">${P[i].cat}</div>${P[i].stock<=5?`<small style="color:#9b2c2c">Only ${P[i].stock} left</small>`:""}<h3 class="perfume-name">${P[i].name}</h3><div class="scent-divider"></div><div class="perfume-footer"><span class="perfume-price">${inr(P[i].price*c[i])}</span><span class="qty"><button class="btn-add" data-q="-1" data-id="${i}">−</button>${c[i]}<button class="btn-add" data-q="1" data-id="${i}">+</button></span></div><button class="rm" data-q="-99" data-id="${i}">Remove</button></div></div></div>`).join('')}</div>
  <div class="checkout"><form id="co" class="co-card"><h3>Delivery details</h3>
   <input name="name" placeholder="Full name" required><input name="phone" type="tel" placeholder="Phone number" required><input name="email" type="email" placeholder="Email (order updates are sent here)"><textarea name="address" rows="3" placeholder="Full delivery address with PIN code" required></textarea>
   ${me.user?'':'<small><a href="/account#login">Login</a> or <a href="/account#register">register</a> to see all your orders in one place.</small>'}
   <h3 style="margin-top:22px">Payment method</h3>
   <label class="pay-opt"><input type="radio" name="method" value="online"><span class="pay-ico">💳</span><span><b>Pay online</b><small>Fast and secure via Razorpay</small><span class="chips"><i>UPI</i><i>Cards</i><i>NetBanking</i><i>Wallets</i></span></span></label>
   <label class="pay-opt"><input type="radio" name="method" value="cod"><span class="pay-ico">💵</span><span><b>Cash on Delivery</b><small>Pay when your order arrives</small></span></label></form>
  <aside class="co-card"><h3>Order summary</h3>${ids.map(i=>`<div class="sum-row"><span>${P[i].name} × ${c[i]}</span><b>${inr(P[i].price*c[i])}</b></div>`).join('')}
   <div class="sum-row"><span>Subtotal (${qty} item${qty>1?'s':''})</span><b>${inr(total)}</b></div><div class="sum-row sum-total"><span>Total</span><b>${inr(total)}</b></div>
   ${demo?'<p class="secure" style="color:#8a4a3f">Demo mode: online payment is not charged.</p>':''}
   <button class="pay-btn" id="pay" form="co"></button><p class="secure">🔒 256-bit secure checkout · Order updates by email</p><div style="text-align:center;margin-top:14px">${back}</div></aside></div>`;
  const f=$('#co');for(const [k,v] of Object.entries(old))if(f.elements[k]&&k!=='method')f.elements[k].value=v;
  const m=old.method==='cod'?'cod':'online';f.querySelector(`[value=${m}]`).checked=true;
  const lab=()=>{$('#pay').textContent=f.method.value==='cod'?`Place order · ${inr(total)}`:`Pay ${inr(total)} securely`};lab();f.onchange=lab;
  f.onsubmit=async e=>{e.preventDefault();const b=$('#pay'),d=Object.fromEntries(new FormData(f));b.disabled=true;b.classList.add('load');const rest=()=>{b.disabled=false;b.classList.remove('load')};
   try{const o=await api('/api/order',{...d,cart:bag()});
    const ok=m=>{save({});root.innerHTML=`<div class="empty"><div class="ok-check">✓</div><h3>${m}</h3><p>${d.email?'We emailed you the details. ':''}You can see where your parcel is any time.</p><a class="ess-btn" href="${o.track}">Track my order</a><a class="ess-btn ghost" href="index.html">Continue Shopping</a></div>`;scrollTo({top:0,behavior:'smooth'})};
    if(!o.rzp_id)return ok(`Order #${o.id} placed`);
    if(!window.Razorpay)await new Promise((r,j)=>{const s=document.createElement('script');s.src='https://checkout.razorpay.com/v1/checkout.js';s.onload=r;s.onerror=j;document.head.append(s)});
    const rz=new Razorpay({key:o.key,order_id:o.rzp_id,name:'Essenza',description:'Order #'+o.id,theme:{color:'#4b3a32'},prefill:{name:d.name,contact:d.phone,email:d.email},modal:{ondismiss:rest},
     handler:async r=>{try{await api('/api/verify',r);ok(`Payment successful · Order #${o.id}`)}catch(x){toast(x.message);rest()}}});
    rz.on('payment.failed',()=>{toast('Payment failed. Please try again.');rest()});rz.open()
   }catch(x){toast(x.message);rest()}}};
 root.onclick=e=>{const {id,q}=e.target.dataset;if(!id)return;const c=bag();c[id]=Math.min(c[id]+ +q,10,P[id].stock);if(c[id]<1)delete c[id];save(c);draw()};draw()}
const STOCK={};let PR;const loadP=()=>PR||(PR=fetch('/api/products').then(r=>r.json()));
function quick(p){let m=$('#qv');if(m)m.remove();m=document.createElement('div');m.id='qv';m.className='qv';
 m.innerHTML=`<div class="qv-box"><button class="qv-x" aria-label="Close">×</button><img src="${esc(p.img)}" alt="${esc(p.name)}" referrerpolicy="no-referrer"><div class="qv-info"><small>${esc(p.cat)}</small><h3>${esc(p.name)}</h3><p class="qv-notes"><b>Notes:</b> ${esc(p.notes)}</p><p>${esc(p.description)}</p><div class="qv-row"><b>₹${p.price.toLocaleString('en-IN')}</b><span class="qv-stock ${p.stock<=5?'low':''}">${p.stock?(p.stock<=5?'Only '+p.stock+' left':'In stock'):'Sold out'}</span></div><button class="ess-btn" ${p.stock?`data-add="${p.id}"`:'disabled'}>${p.stock?'Add to Bag':'Sold out'}</button></div></div>`;
 const close=()=>{m.classList.remove('show');setTimeout(()=>m.remove(),250)};m.onclick=e=>{if(e.target===m||e.target.className==='qv-x')close()};
 document.body.append(m);requestAnimationFrame(()=>m.classList.add('show'));document.addEventListener('keydown',function k(e){if(e.key==='Escape'){close();document.removeEventListener('keydown',k)}})}
// stock tags, sold-out buttons and click-for-fragrance-details on every product card
async function shopExtras(){if(!$('[data-add]')||$('#cart-root'))return;
 const {products}=await loadP(),P=Object.fromEntries(products.map(p=>[p.id,p]));products.forEach(p=>STOCK[p.id]=p.stock);
 $$('[data-add]').forEach(b=>{const p=P[b.dataset.add];if(!p)return;const card=b.closest('.perfume-card');
  if(p.stock<=0){b.classList.add('soldout');b.textContent='Sold out';b.removeAttribute('data-add');b.disabled=true}
  if(card){const w=$('.perfume-img-wrap',card);if(p.stock<=5&&w){const t=document.createElement('span');t.className='stock-tag';t.textContent=p.stock?`Only ${p.stock} left`:'Sold out';w.append(t)}
   for(const sel of ['.perfume-img-wrap','.perfume-name']){const el=$(sel,card);if(el){el.classList.add('qv-open');el.title='View fragrance details';el.onclick=()=>quick(p)}}}})}
// ---- who is logged in + shared header ----
let ME=null;const meP=fetch('/api/me').then(r=>r.json()).catch(()=>({user:null}));
function waAfter(form,text){let o=$('.ess-wa');if(o)o.remove();const w=document.createElement('a');w.className='ess-wa';w.target='_blank';w.rel='noopener';w.href='https://wa.me/917592926221?text='+encodeURIComponent(text);w.textContent='💬 Also send this on WhatsApp';form.insertAdjacentElement('afterend',w)}
function header(me){const onAuth=['/login','/register'].includes(location.pathname),here=onAuth?(new URLSearchParams(location.search).get('next')||'/'):location.pathname+location.search,next=encodeURIComponent(here),B=document.body;
 B.classList.add('ess-hdr');
 const auth=me.user?`<a href="/account">👤 ${esc(me.user)}</a>${me.staff?'<a class="et-btn fill" href="/admin">Admin Panel</a>':''}<a href="#" id="essOut">Logout</a>`:`<a href="/login?next=${next}">Login</a><a class="et-btn fill" href="/register?next=${next}">Register</a>`;
 const top=document.createElement('div');top.id='essTop';
 top.innerHTML=`<div class="et-in"><span class="et-tag">Small-batch fragrances, finished by hand</span><span class="et-act"><span class="et-auth">${auth}</span><a class="et-btn" href="/contact.html">Enquire Now</a><a class="et-bag" id="essBag" href="/cart.html">🛒 Bag<b class="ess-bag-n"></b></a></span></div>`;
 B.prepend(top);
 if(!$('nav.navbar')){B.classList.add('ess-t-light');const n=document.createElement('nav');n.id='essNav2';const p=location.pathname,L=[['Home','/'],['About','/#about'],['Journal','/#journal'],['Contact','/#contact']];
  n.innerHTML='<a class="brand" href="/">Essenza</a>'+L.map(([t,h])=>`<a href="${h}"${h===p?' class="active"':''}>${t}</a>`).join('');top.after(n)}
 if(me.staff){const ul=$('nav.navbar .navbar-nav');if(ul){const a0=$('.nav-link',ul),st=a0&&a0.getAttribute('style');const li=document.createElement('li');li.className='nav-item';li.innerHTML=`<a class="nav-link${location.pathname==='/admin'?' active':''}" href="/admin"${st?` style="${st}"`:''}><b>Admin Panel</b></a>`;ul.append(li)}
  const n2=$('#essNav2');if(n2){const l=document.createElement('a');l.href='/admin';l.innerHTML='<b>Admin Panel</b>';if(location.pathname==='/admin')l.className='active';n2.append(l)}}
 const o=$('#essOut');if(o)o.onclick=async e=>{e.preventDefault();await api('/api/logout',{});location.href='/'};badge()}
meP.then(me=>{ME=me;header(me);
 if(me.user){$$('#contactName,#essFormName').forEach(i=>i.value=i.value||me.user);$$('#contactEmail,form[action*=formspree] [name=email]').forEach(i=>i.value=i.value||me.email);$$('form[action*=formspree] [name=name]').forEach(i=>i.value=i.value||me.user);$$('form[action*=formspree] [name=phone]').forEach(i=>i.value=i.value||me.phone);
  const id=sessionStorage.pendingAdd;if(id){delete sessionStorage.pendingAdd;const c=bag();c[id]=Math.min((c[id]||0)+1,10);save(c);toast('Added to bag')}}});
// buttons that wrap a link: make the whole button clickable and hover as one
$$('button').forEach(b=>{if(b.querySelector(':scope>a[href]'))b.classList.add('has-a')});
// fragrance filter chips (home page) + chips for Men / Women / Unisex pages
function filterCards(bar,f){let n=bar.nextElementSibling;while(n&&!n.querySelector('.perfume-card'))n=n.nextElementSibling;if(!n)return;
 $$('.perfume-card',n).forEach(c=>{const col=c.closest('[class*=col-]')||c;col.style.display=(f==='all'||$('.perfume-category',c).textContent.trim().toLowerCase()===f.toLowerCase())?'':'none'})}
document.addEventListener('click',e=>{const ch=e.target.closest('.first[data-f]');if(!ch)return;const bar=ch.parentNode;$$('.first',bar).forEach(x=>x.classList.remove('still'));ch.classList.add('still');filterCards(bar,ch.dataset.f)});
(function(){const row=$('#collection .row');if(!row||$('.cart-head'))return;const fam=[...new Set($$('.perfume-category',row).map(c=>c.textContent.trim()))];if(fam.length<2)return;
 const bar=document.createElement('div');bar.className='ess-chips';bar.innerHTML=['all',...fam].map((f,i)=>`<span class="first${i?'':' still'}" data-f="${f}">${f}</span>`).join('');row.parentNode.insertBefore(bar,row)})();
badge();cartPage();shopExtras();if(!$('#cart-root'))reveal();
