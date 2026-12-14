// G1 kitchen replay. The video and map share the 50 Hz recording clock.
(() => {
  'use strict';
  const chapters = [
    [1,8,'Approach','接近餐桌'], [9,11,'Grasp','抓取'],
    [12,15,'Revise','同帧修正'], [16,21,'Carry','持物行走'], [22,27,'Place','放置与验收']
  ];

  // Keep all action fields and numeric precision, with inline vectors for readability.
  function actionText(obj, indent = '') {
    if (Array.isArray(obj)) {
      if (obj.every(x => typeof x === 'number')) return '['+obj.join(', ')+']';
      return '[ '+obj.map(x => actionText(x,indent)).join(', ')+' ]';
    }
    if (obj === null || typeof obj !== 'object') return JSON.stringify(obj);
    const fields = Object.entries(obj).map(([k,v]) =>
      indent+'  '+JSON.stringify(k)+': '+actionText(v,indent+'  '));
    return '{\n'+fields.join(',\n')+'\n'+indent+'}';
  }

  function writeAction(code, obj) {
    const frag = document.createDocumentFragment();
    const lines=actionText(obj).split('\n');
    for (const [num,line] of lines.entries()) {
      const block=document.createElement('span');
      block.className='kt-row';
      const tokens = line.split(/("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)/gi);
      tokens.forEach((s,i) => {
        if (i%2 === 0) return block.append(s);
        const t = document.createElement('span');
        t.className = s.startsWith('"') ? (tokens[i+1].startsWith(':') ? 'key':'str') : 'num';
        t.textContent = s;
        block.append(t);
      });
      if (num<lines.length-1) block.append('\n');
      frag.append(block);
    }
    code.replaceChildren(frag);
    code.parentNode.scrollTop = 0;
  }

  function motionMap(canvas, data) {
    const ctx = canvas.getContext('2d');
    const {scene, path} = data;
    const index = Object.fromEntries(data.joints.map((name,i)=>[name,6+2*i]));
    function sample(tick) {
      const hi = path.findIndex(r=>r[0]>=tick);
      if (hi <= 0) return hi===0 ? path[0] : path.at(-1);
      const a=path[hi-1], b=path[hi];
      const f=(tick-a[0])/(b[0]-a[0]);
      return a.map((x,i)=>x+f*(b[i]-x));
    }
    return (tick,turn,wide,zh) => {
      const w=canvas.clientWidth, h=canvas.clientHeight;
      if(!w||!h) return;
      const dpr=Math.min(devicePixelRatio||1,2);
      if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
        canvas.width=Math.round(w*dpr);
        canvas.height=Math.round(h*dpr);
      }
      ctx.setTransform(dpr,0,0,dpr,0,0);
      const pose=sample(tick);
      // Hold the camera steady for each decision so the displacement is visible.
      const start=turn.base_start, end=turn.base_end;
      const room=wide;
      const scale=room ? Math.min(w/6.5,h/5.55) : Math.min(w/2.15,h/1.35);
      const cx=room?-.42:(start.x+end.x)/2+.27*Math.cos(end.yaw);
      const cy=room ? .09 : (start.y+end.y)/2+.21*Math.sin(end.yaw);
      const xy=(x,y)=>[w/2+(x-cx)*scale,h/2-(y-cy)*scale];
      function line(points,color,size,dash=[]) {
        ctx.beginPath();
        for(const [x,y] of points) ctx.lineTo(x,y);
        ctx.strokeStyle=color; ctx.lineWidth=size;
        ctx.setLineDash(dash); ctx.stroke(); ctx.setLineDash([]);
      }
      function dot(p,r,color,border='') {
        ctx.beginPath(); ctx.arc(...p,r,0,2*Math.PI);
        ctx.fillStyle=color; ctx.fill();
        if(border) {ctx.strokeStyle=border; ctx.lineWidth=1.3; ctx.stroke();}
      }
      function box(center,x,y,yaw,fill,edge,r=3) {
        ctx.save(); ctx.translate(...center); ctx.rotate(-yaw);
        ctx.beginPath(); ctx.roundRect(-x/2,-y/2,x,y,r);
        ctx.fillStyle=fill;ctx.fill();
        if(edge) {ctx.strokeStyle=edge; ctx.lineWidth=1; ctx.stroke();}
        ctx.restore();
      }
      const ink='#262f2d', paper='#fcfbf5', rust='#ba482d';
      ctx.fillStyle='#e9e9e2'; ctx.fillRect(0,0,w,h);
      ctx.lineJoin='round'; ctx.lineCap='round';
      const pitch=scale*(room ? .5 : .25),[ox,oy]=xy(0,0);
      for(let x=ox%pitch;x<w;x+=pitch) line([[x,0],[x,h]],'#d9dcd4',.7);
      for(let y=oy%pitch;y<h;y+=pitch) line([[0,y],[w,y]],'#d9dcd4',.7);
      for(const f of scene.fixtures) {
        const c=xy(f.x,f.y);
        const main=f.role==='source'||f.role==='aux';
        box(c,f.depth*scale,f.width*scale,f.yaw,f.role==='source'?'#e9d6b7':main?'#fffef7':'#d8ded8',main?'#ad9f86':'#aeb5ac');
        if(main&&room) {
          ctx.font='bold 10px sans-serif'; ctx.fillStyle='#55564f';
          ctx.textAlign='left';
          ctx.fillText(zh?f.label_zh:f.label_en,c[0]+(f.role==='source'?16:21),c[1]+4);
        }
      }
      const colors={green:'#96ad8b',teal:'#75a79e',blue:'#88a2bf',yellow:'#d3b360'};
      for(const p of scene.static_props) box(xy(p.x,p.y),p.dx*scale,p.dy*scale,p.yaw,colors[p.color],null,1);
      // Past path only. A rejected proposal has no motion segment.
      const history=path.filter(r=>r[0]<tick).concat([pose]);
      const coord=(p,i)=>xy(p[i],p[i+1]);
      line(history.map(r=>coord(r,1)),'#7e8f89',1.6,[3,3]);
      line(history.filter(r=>r[0]>=turn.tick_start).map(r=>coord(r,1)),'#38715e',2.6);
      line(history.map(r=>coord(r,4)),rust,1.6);
      const joint=name=>coord(pose,index[name]);
      const head=joint('head_link'), yaw=pose[3], u=Math.max(62,scale);
      for(const side of ['left','right']){
        const at=n=>joint(side+'_'+n+'_link');
        const foot=at('ankle_roll');
        box(foot,.18*u,.08*u,yaw,'#9ea7a2','#728178');
        const a=at('shoulder_pitch'), b=at('elbow'), c=at('wrist_yaw'), p=joint(side+'_tcp');
        line([a,b,c,p],ink,.083*u);
        line([a,b,c],paper,.052*u);
        dot(b,u*.047,ink); dot(b,u*.025,'#bec9c3');
        dot(c,u*.04,ink);
        const angle=Math.atan2(p[1]-c[1],p[0]-c[0]);
        const off=(x,y)=>[p[0]+u*(x*Math.cos(angle)-y*Math.sin(angle)),p[1]+u*(x*Math.sin(angle)+y*Math.cos(angle))];
        const gap=pose.at(side==='left'?-2:-1)/2;
        line([off(.038,gap),off(-.045,gap),off(-.045,-gap),off(.038,-gap)],ink,Math.max(1.6,.023*u));
      }
      line([joint('left_shoulder_pitch_link'),joint('right_shoulder_pitch_link')],ink,.134*u);
      line([joint('left_shoulder_pitch_link'),joint('right_shoulder_pitch_link')],paper,.105*u);
      box(head,.176*u,.158*u,yaw,ink,paper,.063*u);
      const front=[head[0]+.048*u*Math.cos(yaw),head[1]-.048*u*Math.sin(yaw)];
      box(front,.033*u,.108*u,yaw,'#ffd3ac',null,2);
      dot(coord(pose,4),Math.max(4,.042*scale),'#ce3821',paper);
      if(turn.status==='rejected') {
        for(const waypoint of turn.proposed_world) {
          const [x,y]=xy(...waypoint.world);
          line([[x-4,y-4],[x+4,y+4]],rust,2);
          line([[x-4,y+4],[x+4,y-4]],rust,2);
        }
      }
      const len=scale*(room?1:.2);
      line([[11,h-14],[11,h-10],[11+len,h-10],[11+len,h-14]],ink,1.4);
      ctx.fillStyle=ink; ctx.textAlign='left'; ctx.font='bold 10px sans-serif';
      ctx.fillText(room?'1 m':'20 cm',10,h-18);
    };
  }

  window.initTrace = openImage => {
    const data=window.HUAKitchen, turns=data.turns;
    const root=document.querySelector('#decisions');
    const ui=Object.fromEntries([...root.querySelectorAll('[data-k]')].map(el=>[el.dataset.k,el]));
    const cams=[...root.querySelectorAll('.kt-views button')];
    const movie=ui.film.querySelector('video');
    const draw=motionMap(ui.map,data);
    let n=11, tick=turns[n].tick_start, zh=false, wide=false;
    let looping=false, running=false, timer, raf, visible=false, loading, failed=false;
    const say=(en,cn)=>zh?cn:en;
    const stamp=value=>String(value).padStart(2,'0');
    const seconds=tick=>tick*data.step_ms/1000;
    const paint=()=>draw(tick,turns[n],wide,zh);
    const motion=()=>turns[n].tick_end>turns[n].tick_start;

    const buttons=turns.map((t,i)=>{
      const b=document.createElement('button');
      b.type='button';b.textContent=t.turn;
      b.className=t.status;
      b.onclick=()=>choose(i);
      return b;
    });
    const groups=chapters.map(([first,last])=>{
      const section=document.createElement('div');
      const tab=document.createElement('button');
      tab.type='button';tab.onclick=()=>choose(first-1);
      section.append(tab,...buttons.slice(first-1,last));
      section.style.setProperty('--length',last-first+1);
      ui.timeline.append(section);
      return tab;
    });
    function centerTurn() {
      const el=buttons[n], rail=ui.timeline;
      if(rail.scrollWidth<=rail.clientWidth) return;
      rail.scrollLeft+=el.getBoundingClientRect().left-rail.getBoundingClientRect().left+(el.offsetWidth-rail.clientWidth)/2;
    }
    function receipt(t) {
      const r=t.receipt, bad=t.status==='rejected', done=t.status==='finish';
      if(bad) return [say('IK rejected','预检拦截'), say(
        'The target is out of reach. The arm stays still. Astra gets the error with the same three images.',
        '目标超出左臂可达范围。手臂保持不动，Astra 在原三路画面上收到错误反馈。')];
      if(done) return [say('Strict pass','严格通过'),say(
        'All '+r.checks_passed+' checks passed. The can stands on the counter, '+r.hand_gap_mm+' mm clear of the gripper.',
        '全部 '+r.checks_passed+' 项验收通过。红罐在料理台独立站稳，距夹爪 '+r.hand_gap_mm+' mm。')];
      if(t.turn===13) return [say('Lift revised','提举修正成功'),say(
        'Astra shortened the lift. The can rose '+((t.can_end[2]-t.can_start[2])*100).toFixed(1)+' cm. Wrist error was '+r.error_mm+' mm.',
        'Astra 缩短提举动作。红罐上升 '+((t.can_end[2]-t.can_start[2])*100).toFixed(1)+' cm，手腕跟踪误差 '+r.error_mm+' mm。')];
      if(t.turn===15) return [say('Retraction revised','收臂修正成功'), say(
        'One shorter movement brings the can closer before the turn. Wrist error was '+r.error_mm+' mm.',
        '转身前，手臂以一段较短的动作收回红罐，手腕跟踪误差 '+r.error_mm+' mm。')];
      if(r.kind==='loco'){
        const value=r.skill==='turn'?Math.abs(r.dyaw_deg)+'°':r.dist_cm+' cm';
        return [say('Executed','已执行'),(r.skill==='turn'?(r.dyaw_deg>0?say('Turned left ','向左转动 '):say('Turned right ','向右转动 ')):
          r.skill==='adjust'?say('Adjusted stance by ','调整站位 '):say('Walked ','行走 '))+value+' · '+t.duration_s+' s'];
      }
      if(r.segments_executed<r.segments_proposed) return [say('New view','重新观察'),say(
        'G1 executed the first of two targets and stopped for a fresh observation.',
        'G1 执行了两个目标中的第一个，停下获取新观测。')];
      return [say('Executed','已执行'),say('Wrist tracking error ','手腕跟踪误差 ')+r.error_mm+' mm · '+r.error_deg+'°'];
    }

    function heading(t){
      switch(t.turn){
        case 12: return say('The lift is out of reach.','提举目标超出臂展。');
        case 13: return say('Same image. A shorter lift.','同一帧画面，更短的提举。');
        case 14: return say('The retraction is out of reach.','收臂目标超出可达范围。');
        case 15: return say('Same image. One shorter movement.','同一帧画面，改为一步收臂。');
        case 27: return say('The can stands on its own.','红罐独立站稳。');
      }
      return say(...chapters.find(([a,b])=>a<=t.turn&&t.turn<=b).slice(2));
    }
    function controls(){
      const t=turns[n];
      ui.play.textContent=looping?say('Ⅱ  Pause','Ⅱ  暂停'):n===turns.length-1?say('↺  Start over','↺  从头开始'):say('▶  Play sequence','▶  连续播放');
      ui.play.setAttribute('aria-pressed',String(looping));
      ui.film.disabled=!motion()||failed;
      ui['film-label'].textContent=failed?say('Video unavailable','视频暂不可用'):t.status==='rejected'?say('No motion','手臂未动'):!motion()?say('Verified','验收通过'):running?say('Ⅱ  Pause','Ⅱ  暂停'):tick>=t.tick_end?say('↺  Replay','↺  重播'):say('▶  Play','▶  播放');
      ui.zoom.textContent=wide?say('Follow G1','跟随机器人'):say('Full room','厨房全景');

      ui.zoom.setAttribute('aria-pressed',String(wide));
    }
    function render(){
      const t=turns[n], same=t.prev_error==='unreachable';
      root.dataset.status=t.status;
      groups.forEach((b,i)=>{
        b.textContent=chapters[i][zh?3:2];
        b.parentNode.classList.toggle('active',chapters[i][0]<=t.turn&&t.turn<=chapters[i][1]);
      });
      buttons.forEach((b,i)=>{
        b.setAttribute('aria-current',i===n?'step':'false');
        b.setAttribute('aria-label',say('Turn ','第 ')+(i+1)+say('',' 轮')+' · '+heading(turns[i]));
      });
      ui.count.textContent=stamp(t.turn)+' / '+turns.length;
      ui.focus.textContent=heading(t);
      ui.prev.disabled=n===0;
      ui.prev.setAttribute('aria-label',say('Previous turn','上一轮'));
      ui.next.textContent=t.status==='rejected'?say('See revision →','看同帧修正 →'):t.status==='finish'?say('First turn ↺','返回首轮 ↺'):say('Next turn →','下一轮 →');
      ui.obs.textContent=(same?say('Same RGB','同帧'):say('RGB','观测'))+' · '+stamp(t.obs);
      ui.obs.classList.toggle('same',same);
      cams.forEach((cam,i)=>{
        const im=cam.querySelector('img'),src=t.images[i];
        if(im.getAttribute('src')!==src) im.src=src;
        im.alt=say(['Head','Wrist','Room'][i],['头部','左腕','全景'][i]);
        cam.onclick=()=>{stop();openImage(src,im.alt+' · '+ui.obs.textContent);};
      });
      ui.evidence.textContent=t[zh?'evidence_zh':'evidence_en'];
      ui.intent.textContent=t[zh?'progress_zh':'progress_en'];
      ui.copy.textContent=say('Copy JSON','复制 JSON');
      writeAction(ui.json,t.reply);
      const brief=['finish','loco'].includes(t.receipt.kind);
      ui.measured.hidden=!brief;
      ui.raw.hidden=brief;
      if(brief) writeAction(ui.actual,t.receipt);
      ui.receipt.textContent=JSON.stringify(t.receipt,null,2);
      const checks=t.receipt.checks_passed+' / '+t.receipt.checks_total;
      ui.duration.textContent=t.status==='finish'?checks+say(' checks',' 项'):t.duration_s.toFixed(2)+' s';
      [ui.status.textContent,ui.feedback.textContent]=receipt(t);
      const before=t.opening_mm.toFixed(1), after=t.opening_after_mm.toFixed(1);
      ui.grip.textContent=say('Aperture ','夹爪开口 ')+before+(before===after?'':' → '+after)+' mm';
      ui.map.setAttribute('aria-label',say('Overhead replay of G1 and the red can','G1 和红罐的俯视运动轨迹'));
      controls();
      centerTurn();
      paint();
    }

    // Load only on approach to the example. Basic local HTTP servers sometimes
    // ignore Range, so a single small Blob keeps nonzero seek positions accurate.
    function load(){
      if(loading) return loading;
      loading=(async()=>{
        let src=movie.dataset.src;
        if(location.protocol!=='file:'){
          const r=await fetch(src,{headers:{Range:'bytes=0-0'}});
          if(!r.ok) throw Error('Video unavailable');
          if(r.status===200) src=URL.createObjectURL(await r.blob());
        }
        await new Promise((resolve,reject)=>{
          movie.onloadedmetadata=resolve;movie.onerror=reject;
          movie.preload="auto";
          movie.src=src;
        });
      })().catch(()=>{failed=true;controls();});
      return loading;
    }
    let version=0;
    function stop(){
      version++;
      clearTimeout(timer);cancelAnimationFrame(raf);
      looping=running=false;movie.pause();controls();
    }
    function advance(delay) {
      if(!looping) return;
      if(n===turns.length-1) return stop();
      timer=setTimeout(()=>choose(n+1,true),delay);
    }
    function updateProgress(){
      const t=turns[n];
      ui.film.style.setProperty('--progress',100*(tick-t.tick_start)/Math.max(1,t.tick_end-t.tick_start)+'%');
      paint();
    }
    function frame(){
      if(!running) return;
      const t=turns[n];
      if(!movie.seeking) {
        tick=Math.min(t.tick_end,Math.max(t.tick_start,movie.currentTime*1000/data.step_ms));
        if(tick>=t.tick_end-0.35||movie.ended){
          running=false;
          movie.pause();
          tick=t.tick_end;
          movie.currentTime=seconds(tick);
          controls();
          advance(1000);
        }
        updateProgress();
      }
      if(running) raf=requestAnimationFrame(frame);
    }
    async function cue(play){
      const request=++version;
      await load();
      if(request!==version) return;
      if(failed) {advance(3000);return;}
      movie.currentTime=seconds(tick);
      if(!motion()) return advance(2800);
      if(!play) return;
      try {
        await movie.play();
        if(request!==version) return;
        running=true;controls();frame();
      } catch {
        if(request===version) stop();
      }
    }
    const reduced=matchMedia('(prefers-reduced-motion: reduce)');
    function choose(i,continuous=false) {
      if(i<0||i>=turns.length) return;
      stop();
      looping=continuous;
      const stage=idx=>chapters.findIndex(([a,b])=>idx+1>=a&&idx+1<=b);
      if(stage(n)!==stage(i)||n===26||i===26) wide=i<8||i===26||stage(i)===3;
      n=i;
      tick=turns[n].tick_start;
      render();
      updateProgress();
      cue(continuous||!reduced.matches);
    }
    ui.prev.onclick=()=>choose(n-1);
    ui.next.onclick=()=>choose((n+1)%turns.length);
    ui.play.onclick=()=>{
      if(looping) return stop();
      if(!running&&tick>turns[n].tick_start&&tick<turns[n].tick_end){
        looping=true;
        cue(true);
      }else choose(n===turns.length-1?0:n,true);
    };
    ui.film.onclick=()=>{
      if(running) return stop();
      if(tick>=turns[n].tick_end) tick=turns[n].tick_start;
      cue(true);
    };
    ui.zoom.onclick=()=>{wide=!wide;controls();paint();};
    ui.copy.onclick=async()=>{
      try {
        await navigator.clipboard.writeText(ui.json.textContent);
        ui.copy.textContent=say('Copied ✓','已复制 ✓');
      } catch {
        const range=document.createRange();
        range.selectNodeContents(ui.json);
        getSelection().removeAllRanges();getSelection().addRange(range);
        ui.copy.textContent=say('Selected · copy','已选中，请复制');
      }
    };
    root.addEventListener('keydown',e=>{
      if(e.altKey||e.ctrlKey||e.metaKey||e.target.closest('pre')) return;
      if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
        e.preventDefault();
        choose(n+(e.key==='ArrowLeft'?-1:1));
        if(e.target.closest('.kt-timeline')) buttons[n].focus({preventScroll:true});
      }
    });
    new ResizeObserver(()=>{paint();centerTurn();}).observe(ui.map);
    new IntersectionObserver(([entry])=>{
      if(entry.isIntersecting&&!visible){
        visible=true;
        if(!loading) cue(false);
      }else if(!entry.isIntersecting&&visible){
        visible=false;
        if(looping||running) stop();
      }
    },{rootMargin:'120px 0px'}).observe(root);
    document.addEventListener('visibilitychange',()=>{if(document.hidden) stop();});
    return lang=>{zh=lang==='zh';render();};
  };
})();
