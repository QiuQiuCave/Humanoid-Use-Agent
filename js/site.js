(() => {
  'use strict';
  const q = (s, el = document) => el.querySelector(s);
  const qa = (s, el = document) => Array.from(el.querySelectorAll(s));
  const root = document.documentElement;
  const viewer = q('#viewer');
  const screen = q('#screen');
  const menu = q('#menu');
  const angles = q('#cameras');
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const saveData = navigator.connection?.saveData;
  const stamp = t => Math.floor(t/60) + ':' + String(Math.floor(t%60)).padStart(2,'0');
  function setMenu(open) {
    menu.setAttribute('aria-expanded', String(open));
    menu.closest('header').classList.toggle('open',open);
  }
  menu.onclick = () => setMenu(menu.getAttribute('aria-expanded') === 'false');
  q('#nav').addEventListener('click', e=>{ if(e.target.closest('a')) setMenu(false); });
  document.addEventListener('keydown',e => { if(e.key==='Escape') setMenu(false); });
  const players = [];
  class SyncedFilm {
    constructor(el) {
      this.el = el;
      this.videos = qa('video',el);
      this.lead = this.videos[0];
      this.button = q('.toggle',el);
      this.slider = q('input',el);
      this.stopped = reduce.matches || saveData;
      this.active = false;
      this.button.onclick = () => {
        this.stopped = !this.stopped && !this.lead.paused;
        this.visible = true;
        this.update();
      };
      if (this.slider) {
        q('.restart',el).onclick = () => {
          this.stopped = false;
          this.update();
          this.seek(0);
        };
        this.slider.oninput = () => {
          this.load();
          this.seek(+this.slider.value/1000);
        };
        this.lead.addEventListener('timeupdate',()=>this.progress());
        this.lead.addEventListener('loadedmetadata',()=>this.progress());
      }
      this.videos.forEach(v => {
        v.muted = true;
        v.loop = true;
        v.addEventListener('error',()=>{
          this.stopped=true;
          this.update();
          this.el.classList.add('unavailable');
        });
      });
    }
    load() {
      this.videos.forEach(v=>{
        if(v.hasAttribute('src')) return;
        v.src = v.dataset.lite && (innerWidth<=800 || saveData) ? v.dataset.lite : v.dataset.src;
      });
    }
    seek(ratio) {
      this.videos.forEach(v=>{
        const move = () => { v.currentTime = ratio * Math.max(0,v.duration-0.04); };
        if(v.readyState) move();
        else {
          v.addEventListener('loadedmetadata',move,{once:true});
          v.preload = 'auto';
        }
      });
    }
    progress() {
      const {currentTime:t, duration:d} = this.lead;
      if (!Number.isFinite(d)) return;
      this.slider.value = Math.round(t/d*1000);
      q('output',this.el).textContent = stamp(t)+' / '+stamp(d);
      if(this.active) for(const v of this.videos.slice(1)) {
        if(v.readyState>=2 && !v.seeking && Math.abs(v.currentTime-t)>.12) v.currentTime=t;
      }
    }
    update() {
      const play = !!(this.visible && !this.stopped && !document.hidden && !viewer.open);
      this.button.setAttribute('aria-label', root.lang==='zh'?(play?'暂停':'播放'):(play?'Pause':'Play'));
      if (play===this.active) return;
      this.active = play;
      this.el.classList.toggle('playing',play);
      const ticket = this.ticket = Symbol();
      if(!play) {this.videos.forEach(v=>v.pause());return;}
      this.load();
      Promise.all(this.videos.map(v=>v.play())).catch(()=>{
        if(this.ticket!==ticket) return;
        this.stopped = true;
        this.update();
      });
    }
  }
  const refresh = () => players.forEach(p=>p.update());
  const observer = new IntersectionObserver(entries=>{
    for(const entry of entries){
      const player=players.find(p=>p.el===entry.target);
      player.visible=entry.isIntersecting && entry.intersectionRatio>=.08;
      player.update();
    }
  },{threshold:.08});
  qa('.sync').forEach(el=>{players.push(new SyncedFilm(el));observer.observe(el);});
  // The markers follow the displayed Anchor replay, including pauses and cuts.
  const overlay = q('#anchor-overlay');
  if (overlay && window.HUAAnchor) {
    const {points, width, height, fps} = window.HUAAnchor;
    const video = q('video',overlay.parentNode);
    const button = q('button',overlay.parentNode);
    const dots = qa('circle',overlay);
    overlay.setAttribute('viewBox',`0 0 ${width} ${height}`);
    function mark(time) {
      const frame = points[Math.min(points.length-1,Math.round(time*fps))];
      dots.forEach((dot,i) => {
        dot.setAttribute('cx',frame[2*i]);
        dot.setAttribute('cy',frame[2*i+1]);
      });
    }
    mark(0);
    overlay.removeAttribute('hidden');
    button.hidden = false;
    button.onclick = () => {
      const hidden = overlay.toggleAttribute('hidden');
      button.setAttribute('aria-pressed',String(!hidden));
    };
    if (video.requestVideoFrameCallback) {
      const follow = (_,frame) => {
        mark(frame.mediaTime);
        video.requestVideoFrameCallback(follow);
      };
      video.requestVideoFrameCallback(follow);
    } else {
      const follow = () => {
        mark(video.currentTime);
        if (!video.paused) requestAnimationFrame(follow);
      };
      video.addEventListener('play',follow);
    }
    video.addEventListener('seeked',()=>mark(video.currentTime));
  }
  document.addEventListener('visibilitychange',()=>{
    refresh();
    if(document.hidden) qa('video[controls]').forEach(v=>v.pause());
  });
  reduce.addEventListener('change',()=>{players.forEach(p=>p.stopped=reduce.matches);refresh();});
  function show(media,title,context='') {
    angles.hidden = !media.dataset.edit;
    screen.classList.toggle('switchable',!angles.hidden);
    q('#viewer-title').textContent=title;
    q('#context').replaceChildren(context);
    screen.replaceChildren(media);
    viewer.showModal();
    refresh();
  }
  // A basic HTTP preview can omit Range support. Firefox then clamps a seek
  // to the first buffered seconds. Use a local Blob for that case only.
  const cameraSources = new Map();
  let cameraRequest;
  async function seekableSource(path,signal){
    if(location.protocol==='file:') return path;
    if(cameraSources.has(path)) return cameraSources.get(path);
    const response = await fetch(path,{headers:{Range:'bytes=0-0'},signal});
    if(!response.ok) throw Error('Camera source unavailable');
    const src = response.status===206 ? path : URL.createObjectURL(await response.blob());
    cameraSources.set(path,src);
    return src;
  }
  async function setCamera(film,view) {
    const time = film.currentTime;
    const rate = film.playbackRate;
    const resume = !film.paused && !film.ended;
    const previous = film.dataset.view;
    const options = qa('button',angles);
    const select = mode => options.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===mode)));
    const ready = () => {
      angles.removeAttribute('aria-busy');
      options.forEach(b=>b.disabled=false);
    };
    film.pause();
    angles.setAttribute('aria-busy','true');
    options.forEach(b=>b.disabled=true);
    cameraRequest = new AbortController();
    const signal = cameraRequest.signal;
    let src = film.dataset[view];
    if(time>0) {
      try {
        src = await seekableSource(src,signal);
      } catch {
        if(signal.aborted) return;
        ready();
        if(resume) film.play().catch(()=>{});
        return;
      }
    }
    if(signal.aborted) return;
    film.dataset.view=view;
    select(view);
    film.onloadedmetadata = () => {
      film.playbackRate = rate;
      if(time>0) film.currentTime = Math.min(time, film.duration-.04);
      if(resume) film.play().catch(()=>{});
    };
    film.oncanplay = ready;
    film.onerror = () => {
      ready();
      if(!previous && view==='edit') setCamera(film,'original');
    };
    film.src=src;
  }
  angles.onclick = e=>{
    const button = e.target.closest('[data-view]');
    const film = q('video',screen);
    if(!button || !film || button.getAttribute('aria-pressed')==='true') return;
    setCamera(film,button.dataset.view);
  };
  document.addEventListener('click',e=>{
    const btn = e.target.closest('[data-run]');
    if (!btn) return;
    const film = document.createElement('video');
    film.controls = film.playsInline = film.muted = true;
    film.dataset.original='assets/v3/runs/'+btn.dataset.run+'.mp4';
    if(btn.dataset.edit) {
      film.dataset.edit=btn.dataset.edit;
      setCamera(film,'edit');
    } else film.src=film.dataset.original;
    film.setAttribute('aria-label',btn.dataset.title);
    show(film,btn.dataset.title,q('template',btn).content.cloneNode(true));
    film.play().catch(()=>{});
  });
  q('#close').onclick=()=>viewer.close();
  viewer.onclick=e=>{if(e.target===viewer)viewer.close();};
  viewer.onclose=()=>{
    cameraRequest?.abort();
    cameraSources.forEach(src=>{if(src.startsWith('blob:')) URL.revokeObjectURL(src);});
    cameraSources.clear();
    const film = q('video',screen);
    if(film){
      film.onloadedmetadata=film.oncanplay=film.onerror=null;
      film.pause();
      film.removeAttribute('src');
      film.load();
    }
    screen.replaceChildren();
    refresh();
  };
  const trace = window.initTrace?.((src,title)=>{
    const img=new Image();
    img.src=src;
    img.alt=title;
    show(img,title);
  });
  function localize(lang){
    root.lang=lang;
    angles.setAttribute('aria-label',lang==='zh'?'回放机位':'Replay camera');
    q('#menu').setAttribute('aria-label',lang==='zh'?'菜单':'Menu');
    q('#close').setAttribute('aria-label',lang==='zh'?'关闭':'Close');
    qa('.restart').forEach(b=>b.setAttribute('aria-label',lang==='zh'?'重新播放':'Restart'));
    qa('.transport input').forEach(b=>b.setAttribute('aria-label',lang==='zh'?'播放进度':'Seek'));
    trace?.(lang);
    refresh();
  }
  q('#language').onclick=()=>{
    const lang=root.lang==='zh'?'en':'zh';
    try {
      localStorage.setItem('huaLang',lang);
      const url=new URL(location.href);
      url.searchParams.set('lang',lang);
      history.replaceState(null,'',url);
    }catch{}
    localize(lang);
  };
  localize(root.lang);
})();
