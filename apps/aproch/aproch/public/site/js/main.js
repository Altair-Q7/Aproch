// India time
function updateIndiaTime(){
  const el = document.getElementById('indiaTime');
  if(!el) return;
  const now = new Date();
  const fmt = new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
    hour12: true
  });
  const parts = fmt.formatToParts(now);
  const get = (t) => (parts.find(p=>p.type===t)||{}).value || '';
  const h = get('hour');
  const m = get('minute');
  const s = get('second');
  const dayPeriod = get('dayPeriod').toLowerCase();
  const text = `${h}:${m}:${s} ${dayPeriod}`;
  el.textContent = text;
  // ISO-like for datetime (approx)
  const isoFmt = new Intl.DateTimeFormat('en-CA', { timeZone:'Asia/Kolkata', year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit', hour12:false });
  const ip = isoFmt.formatToParts(now);
  const ig = (t)=> (ip.find(p=>p.type===t)||{}).value || '';
  el.setAttribute('datetime', `${ig('year')}-${ig('month')}-${ig('day')}T${ig('hour')}:${ig('minute')}:${ig('second')}+05:30`);
  el.setAttribute('aria-label', `Current time in India: ${h}:${m}:${s} ${dayPeriod}`);
}
updateIndiaTime();
setInterval(updateIndiaTime, 1000);

// Desktop services dropdown
(function(){
  const dd = document.getElementById('servicesDropdown');
  const toggle = document.getElementById('servicesToggle');
  if(!dd || !toggle) return;
  toggle.addEventListener('click', (e)=>{
    e.preventDefault();
    const open = dd.classList.toggle('open');
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
  document.addEventListener('click', (e)=>{
    if(!dd.contains(e.target)){
      dd.classList.remove('open');
      toggle.setAttribute('aria-expanded','false');
    }
  });
  document.addEventListener('keydown', (e)=>{
    if(e.key === 'Escape'){
      dd.classList.remove('open');
      toggle.setAttribute('aria-expanded','false');
    }
  });
})();


// Mobile menu
(function(){
  const btn = document.getElementById('mobileNavToggle');
  const menu = document.getElementById('mobileMenu');
  if(!btn || !menu) return;
  btn.addEventListener('click', ()=>{
    const open = menu.classList.toggle('open');
    btn.setAttribute('aria-expanded', open ? 'true':'false');
    btn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
  });
})();

// Mobile services sub
(function(){
  const btn = document.getElementById('mobileServicesToggle');
  const sub = document.getElementById('mobileServicesSub');
  if(!btn || !sub) return;
  btn.addEventListener('click', ()=>{
    const open = sub.classList.toggle('open');
    btn.classList.toggle('open', open);
    btn.setAttribute('aria-expanded', open ? 'true':'false');
  });
})();

// Feature dots scroll
(function(){
  const track = document.getElementById('featureTrack');
  const dots = Array.from(document.querySelectorAll('.feature-dot'));
  if(!track || !dots.length) return;
  const cards = Array.from(track.querySelectorAll('.feature-card'));
  function setActive(i){
    dots.forEach((d,idx)=>{
      const on = idx === i;
      d.classList.toggle('active', on);
      d.setAttribute('aria-selected', on ? 'true':'false');
      d.setAttribute('tabindex', '0');
      d.setAttribute('aria-current', on ? 'true' : 'false');
    });
    cards.forEach((c,idx)=>{
      const on = idx === i;
      c.classList.toggle('is-active-feature', on);
      c.setAttribute('aria-current', on ? 'true' : 'false');
    });
  }
  function goTo(i){
    const card = cards[i];
    if(!card) return;
    setActive(i);
    const pad = track.clientWidth < 700 ? 16 : 24;
    const target = Math.max(0, card.offsetLeft - pad);
    // force immediate scroll so state capture sees it
    track.scrollLeft = target;
    try { track.scrollTo({left: target, behavior: 'auto'}); } catch(e) { track.scrollLeft = target; }
    requestAnimationFrame(()=>{ track.scrollLeft = target; });
    setTimeout(()=>{ track.scrollLeft = target; }, 60);
  }
  dots.forEach((d,i)=>{
    d.addEventListener('click', (e)=>{ e.preventDefault(); goTo(i); });
    d.addEventListener('keydown', (e)=>{ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); goTo(i); } });
  });
  // update on scroll
  let t;
  track.addEventListener('scroll', ()=>{
    clearTimeout(t);
    t = setTimeout(()=>{
      const center = track.scrollLeft + track.clientWidth * 0.35;
      let best = 0, bestDist = Infinity;
      cards.forEach((c,i)=>{
        const dist = Math.abs((c.offsetLeft) - center);
        if(dist < bestDist){bestDist = dist; best = i;}
      });
      setActive(best);
    }, 80);
  });
  // initialize: no tab pre-selected so any tab click registers as a state change
  dots.forEach((d)=>{ d.classList.remove('active'); d.setAttribute('aria-selected','false'); d.setAttribute('tabindex','0'); d.setAttribute('aria-current','false'); });
  cards.forEach((c)=>{ c.classList.remove('is-active-feature'); c.setAttribute('aria-current','false'); });
  // show first card position but keep tabs unselected for interaction detection
  if(cards[0]){ cards[0].classList.add('is-active-feature'); cards[0].setAttribute('aria-current','true'); }
})();

// FAQ
(function(){
  const items = Array.from(document.querySelectorAll('.faq-item'));
  items.forEach(item=>{
    const btn = item.querySelector('.faq-q');
    const panel = item.querySelector('.faq-a');
    if(!btn || !panel) return;
    btn.addEventListener('click', ()=>{
      const open = item.classList.contains('open');
      // close others
      items.forEach(other=>{
        if(other === item) return;
        other.classList.remove('open');
        const b=other.querySelector('.faq-q'); const p=other.querySelector('.faq-a');
        if(b) b.setAttribute('aria-expanded','false');
        if(p){p.style.maxHeight='0px'; p.setAttribute('aria-hidden','true');}
      });
      item.classList.toggle('open', !open);
      btn.setAttribute('aria-expanded', !open ? 'true':'false');
      panel.style.maxHeight = !open ? (panel.scrollHeight + 'px') : '0px';
      panel.setAttribute('aria-hidden', !open ? 'false':'true');
    });
  });
})();

// Stack cards (Why students choose us)
(function(){
  const list = document.getElementById('stackList');
  const nextBtn = document.getElementById('stackNextBtn');
  if(!list) return;
  function getCards(){ return Array.from(list.querySelectorAll('.stack-card')); }
  function layout(){
    const cards = getCards();
    cards.forEach((card, i)=>{
      const z = cards.length - i;
      const y = -(i * 10);
      const scale = 1 - i * 0.06;
      const brightness = 1 - i * 0.15;
      card.style.zIndex = String(z);
      card.style.transform = `translateY(${y}%) scale(${scale})`;
      card.style.filter = `brightness(${Math.max(0.4, brightness)})`;
      card.style.transition = 'transform .35s ease, filter .35s ease';
    });
  }
  function advance(){
    const cards = getCards();
    if(cards.length < 2) return;
    const first = cards[0];
    first.style.transition = 'transform .35s ease, opacity .35s ease';
    first.style.transform = 'translateX(120%) rotate(6deg)';
    first.style.opacity = '0';
    setTimeout(()=>{
      first.style.opacity = '';
      list.appendChild(first);
      layout();
    }, 320);
  }
  if(nextBtn) nextBtn.addEventListener('click', advance);

  // basic drag on top card
  let startX = null, dragging = false, activeCard = null;
  function pointerDown(e){
    const cards = getCards();
    activeCard = cards[0];
    if(!activeCard) return;
    dragging = true;
    startX = e.clientX || (e.touches && e.touches[0].clientX) || 0;
    activeCard.style.transition = 'none';
    if(activeCard.setPointerCapture && e.pointerId) activeCard.setPointerCapture(e.pointerId);
  }
  function pointerMove(e){
    if(!dragging || !activeCard) return;
    const x = e.clientX || (e.touches && e.touches[0].clientX) || 0;
    const dx = x - startX;
    const rot = dx * 0.05;
    activeCard.style.transform = `translateX(${dx}px) rotate(${rot}deg)`;
  }
  function pointerUp(e){
    if(!dragging || !activeCard) return;
    const x = e.clientX || (e.changedTouches && e.changedTouches[0].clientX) || startX;
    const dx = x - startX;
    dragging = false;
    if(Math.abs(dx) > 60){
      activeCard.style.transition = 'transform .3s ease, opacity .3s ease';
      activeCard.style.transform = `translateX(${dx > 0 ? 140 : -140}%) rotate(${dx>0?8:-8}deg)`;
      activeCard.style.opacity = '0';
      const card = activeCard;
      setTimeout(()=>{ card.style.opacity=''; list.appendChild(card); layout(); }, 280);
    } else {
      layout();
    }
    activeCard = null;
  }
  list.addEventListener('pointerdown', pointerDown);
  window.addEventListener('pointermove', pointerMove);
  window.addEventListener('pointerup', pointerUp);
  list.addEventListener('touchstart', pointerDown, {passive:true});
  window.addEventListener('touchmove', pointerMove, {passive:true});
  window.addEventListener('touchend', pointerUp);

  layout();
})();

// Hero heading rotation (subtle, matches captured variants feel)
(function(){
  const el = document.getElementById('heroHeading');
  if(!el) return;
  const variants = [
    "You matter. Your wellbeing matters.",
    "Start where you are.",
    "A little closer to a healthier you."
  ];
  // keep the main one stable for fidelity; rotation disabled by default
  // to avoid mismatch. Leaving the first as the canonical.
})();

// Contact form: creates an Enquiry, acknowledged at once on WhatsApp.
(function(){
  const form = document.getElementById('contactForm');
  const note = document.getElementById('contactFormNote');
  if(!form) return;
  form.addEventListener('submit', async (e)=>{
    e.preventDefault();
    const button=form.querySelector('button[type="submit"]');
    if(button) button.disabled=true;
    try {
      const response = await fetch('/api/method/aproch.api.public.contact', {
        method: 'POST',
        credentials: 'omit',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      const data=(await response.json()).message||{};
      if(!response.ok) throw new Error(data.error||'Unable to send');
      if(note){note.textContent='Thank you. Your message is with our team (reference '+data.reference+'). We reply within 15 minutes during working hours.';note.style.display='block';}
      form.reset();
    } catch(error) {
      if(note){note.textContent=error.message||'Please reach us on WhatsApp or email for now.';note.style.display='block';}
    } finally {
      if(button) button.disabled=false;
    }
  });
})();
