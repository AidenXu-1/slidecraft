// Use a separate SVG per slide. All author-provided strings go through textContent or setAttribute.
function attachDataCharts(data, slides) {
  const ink = '#202124', red = '#a3313c', sub = '#595b60', rule = '#d5d6d8';
  const measure = document.createElement('canvas').getContext('2d');
  const clean = n => String(Number(n.toPrecision(12)));
  function add(parent, tag, attributes) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
    parent.append(el);
    return el;
  }
  function setText(node, value) {
    if (node.textContent === value) return;
    const before = node.textContent;
    node.textContent = value;
    const width = Number(node.dataset.width);
    if (width) {
      measure.font = getComputedStyle(node).fontWeight + ' ' + node.dataset.size + 'px ' + getComputedStyle(node).fontFamily;
      const w = measure.measureText(value).width;
      node.setAttribute('font-size', Math.min(1, width / (w || 1)) * node.dataset.size);
    }
    if (before && document.documentElement.dataset.motionMode === 'full' && node.animate) {
      node.getAnimations().forEach(a => a.cancel());
      node.animate([{opacity: .38}, {opacity: 1}], {duration: 175, easing: 'ease-out'});
    }
  }
  function text(parent, x, y, label, size, weight = 500, anchor = 'start', fill = ink, cls = '', width = 0) {
    const el = add(parent, 'text', {x, y, fill, class: cls, 'font-size': size, 'font-weight': weight,
      'text-anchor': anchor, 'data-size': size, 'data-width': width});
    setText(el, label);
    return el;
  }
  const rect = (p,x,y,width,height,fill,rx=0) => add(p,'rect',{x,y,width,height,fill,rx});
  const dot = (p,cx,cy,r,fill,stroke='none',sw=0) => add(p,'circle',{cx,cy,r,fill,stroke,'stroke-width':sw});
  const line = (p,x1,y1,x2,y2,stroke=rule,sw=2) => add(p,'line',{x1,y1,x2,y2,stroke,'stroke-width':sw});
  const centered = (p,x,y,label,size,width,cls='') => text(p,x,y,label,size,400,'middle',red,cls,width);
  function control(root, label, box, select) {
    const g = add(root, 'g', {role: 'button', tabindex: 0, 'aria-label': label});
    rect(g,...box,'transparent');
    g.addEventListener('click', event => {event.stopPropagation(); select()});
    g.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select() }
    });
    return g;
  }
  // All series in a slide share one domain. Keep a meaningful scale for constant data, too.
  function domain(series, count) {
    const all = series.flatMap(s => s.values);
    const lo = Math.min(0,...all), hi = Math.max(0,...all);
    const magnitude = 10 ** Math.floor(Math.log10((hi - lo || 1) / count));
    const step = Math.ceil((hi - lo || 1) / (count * magnitude)) * magnitude;
    const min = Math.floor(lo / step) * step, max = Math.max(min + step,Math.ceil(hi / step) * step);
    return [min,max];
  }
  function pairs(svg, {series, labels, unit}) {
    const [a,b] = series, percent = unit === '%';
    const [min,max] = domain(series,4);
    const x = v => 428 + 827*(v-min)/(max-min);
    const read = v => clean(v) + (percent ? '%' : '');
    dot(svg,154,278,12,'white',sub,4);
    text(svg,184,289,a.name,32,500,'start',sub,'',268);
    dot(svg,505,278,12,ink);
    text(svg,535,289,b.name,32,500,'start',sub,'',268);
    if (!percent) text(svg,1255,289,unit,31,480,'end',sub);
    for (let j=0;j<=4;j++) {
      const v=min+(max-min)*j/4;
      line(svg,x(v),332,x(v),926,'#e2e2e1');
      text(svg,x(v),977,read(v),28,450,'middle',sub,'',182);
    }
    line(svg,1405,353,1405,910);
    const name = text(svg,1608,476,'',40,720,'middle',ink,'featured',344);
    const delta = centered(svg,1602,714,'',200,375,'readout delta');
    text(svg,1608,810,percent?'个百分点':unit,35,500,'middle',sub,'',340);
    function choose(index) {
      rows.forEach(({g,link,marks},i) => {
        const on=i===index;
        g.setAttribute('aria-pressed',String(on));
        link.style.stroke=on?red:'#b4b5b6';
        marks.forEach(mark=>mark.style.fill=on?red:ink);
      });
      const diff=b.values[index]-a.values[index];
      setText(delta,(diff===0?'':diff>0?'+':'−')+clean(Math.abs(diff)));
      setText(name,labels[index]);
    }
    const rows = labels.map((label,i)=>{
      const y=629+(i-(labels.length-1)/2)*Math.min(145,595/labels.length);
      const A=a.values[i], B=b.values[i], forward=A<=B;
      const g=control(svg,label+' '+a.name+read(A)+' '+b.name+read(B),[116,y-Math.min(70,285/labels.length),1256,Math.min(140,570/labels.length)],()=>choose(i));
      const title=text(g,137,y+14,label,39,640,'start',ink,'label',202);
      const link=line(g,x(A),y,x(B),y,rule,6);
      dot(g,x(A),y,14,'white',sub,5);
      const end=dot(g,x(B),y,Math.abs(x(A)-x(B))<24?8:16,ink);
      text(g,x(A)+(forward?-29:29),y+12,read(A),34,500,forward?'end':'start',sub,'',Math.min(110,forward?x(A)-341:1372-x(A)));
      const value=text(g,x(B)+(forward?29:-29),y+12,read(B),36,690,forward?'start':'end',ink,'',Math.min(110,forward?1372-x(B):x(B)-341));
      return {g,link,marks:[title,end,value]};
    });
    choose(0);
  }
  function grid(svg, {series:[a,b],labels,unit}) {
    const units = Array.from({length:100},(_,i)=>rect(svg,1072+i%10*68,209+Math.floor(i/10)*68,56,56,'#dededb',4));
    const number = text(svg,150,631,'',294,400,'start',red,'readout keypct',684);
    const counts = text(svg,164,766,'',41,520,'start',ink,'count',810);
    function select(i) {
      const n = Math.round(1000*a.values[i]/b.values[i])/10;
      units.forEach((cell,j)=>{
        const filled=Math.min(1,Math.max(0,n-j));
        cell.style.fill=filled===1?red:'#dededb';
        cell.style.transitionDelay=(j%10)*8+'ms';
        cell.classList.toggle('selected',filled===1);
      });
      fraction.setAttribute('x',1072+Math.floor(n)%10*68);
      fraction.setAttribute('y',209+Math.floor(n/10)*68);
      fraction.setAttribute('width',56*(n%1));
      if (number.textContent !== n+'%') {
        setText(number,String(n));
        add(number,'tspan',{dx:15,'font-size':'.55em'}).textContent='%';
      }
      setText(counts,a.name+' '+a.values[i]+unit+' / '+b.name+' '+b.values[i]+unit);
      tabs.forEach(({g,caption,stroke},j)=>{
        const on=i===j;
        g.setAttribute('aria-pressed',String(on));
        caption.style.fill=on?red:sub;
        stroke.style.stroke=on?red:rule;
      });
    }
    const fraction=rect(svg,0,0,0,56,red,2);
    const tabs=labels.length===1 ? [] : labels.map((label,i)=>{
      const space=672/labels.length, x=165+i*space;
      const g=control(svg,label,[x-5,810,space-10,132],()=>select(i));
      const stroke=line(g,x,840,x+space-36,840,rule,6);
      const caption=text(g,x+(space-36)/2,912,label,36,650,'middle',ink,'label',space-22);
      return {g,caption,stroke};
    });
    if (labels.length===1) text(svg,164,891,labels[0],36,650,'start',ink,'label',698);
    select(0);
  }
  function trends(svg,{series,labels,unit}) {
    const [min,max]=unit==='%' && series.every(s=>s.values.every(v=>v>=0&&v<=100))?[0,100]:domain(series,2);
    const span=series.length===3?572:855, width=span-107, step=width/(labels.length-1);
    const y=v=>823-394*(v-min)/(max-min);
    const read=v=>clean(v)+unit;
    let point=-1;
    function track(index) {
      if(index===point)return;
      point=index;
      plots.forEach(({value,guide,marker,ticks,handle},i)=>{
        const v=series[i].values[index];
        marker.style.transform='translate('+step*index+'px,'+(y(v)-823)+'px)';
        guide.style.transform='translateX('+step*index+'px)';
        ticks.forEach((t,j)=>{
          t.style.fill=index===j?red:sub;
          t.style.fontWeight=index===j?750:450;
        });
        handle.setAttribute('aria-valuenow',index+1);
        handle.setAttribute('aria-valuetext',labels[index]+' '+read(v));
        setText(value,read(v));
      });
    }
    const plots=series.map(({name,values},i)=>{
      const left=158+i*span, x=j=>left+j*step, c=i===0?red:ink;
      const g=add(svg,'g',{class:'panel'});
      text(g,left,367,name,46,710,'start',ink,'',width*.56);
      const value=text(g,left+width,367,'',76,400,'end',c,'readout read',width*.41);
      for(const v of [min,(min+max)/2,max]){
        const l=line(g,left,y(v),left+width,y(v),v===min?'#bfc0c1':'#dddede');
        if(v!==min&&v!==max)l.setAttribute('stroke-dasharray','8 8');
        if(!i)text(g,left-22,y(v)+10,read(v),27,450,'end',sub,'',120);
      }
      const guide=line(g,left,429,left,823,'#aaa9a7',2.5);
      guide.setAttribute('stroke-dasharray','6 7');
      guide.classList.add('tracker');
      add(g,'polyline',{points:values.map((v,j)=>x(j)+','+y(v)).join(' '),fill:'none',stroke:c,'stroke-width':7,'stroke-linejoin':'round'});
      const ticks=labels.map((label,j)=>{
        dot(g,x(j),y(values[j]),8,'white',c,4);
        return text(g,x(j),886,label,28,520,'middle',sub,'tick',Math.min(92,step-7));
      });
      const marker=dot(g,left,823,15,c,'white',5);
      marker.classList.add('tracker');
      const handle=add(g,'rect',{x:left-36,y:403,width:width+72,height:520,fill:'transparent',role:'slider',tabindex:0,
        'aria-label':name+'观察期','aria-valuemin':1,'aria-valuemax':labels.length});
      function follow(e) {
        const box=handle.getBoundingClientRect();
        const position=((e.clientX-box.left)/box.width*(width+72)-36)/step;
        track(Math.max(0,Math.min(labels.length-1,Math.round(position))));
      }
      handle.addEventListener('pointermove',follow);
      handle.addEventListener('pointerdown',follow);
      handle.addEventListener('click',e=>{e.stopPropagation();follow(e)});
      handle.addEventListener('keydown',e=>{
        const target={Home:0,End:labels.length-1,ArrowLeft:point-1,ArrowRight:point+1}[e.key];
        if(target===undefined)return;
        e.preventDefault();
        track(Math.min(labels.length-1,Math.max(0,target)));
      });
      return {value,guide,marker,ticks,handle};
    });
    track(labels.length-1);
  }
  function parts(svg,{series,labels}) {
    const colors=[red,'#333438','#e1dacd','#68747a'], items=[];
    const x=430, width=1350, gap=Math.min(192,548/labels.length), height=Math.min(114,gap*.63);
    let selected=-1;
    function choose(index) {
      selected=index===selected?-1:index;
      for(const {g,area,caption,j,legend} of items){
        const on=selected<0||selected===j;
        g.setAttribute('aria-pressed',String(selected===j));
        area.style.fill=on?colors[j]:'#e6e5e3';
        caption.style.fill=!on?sub:legend||j===2?ink:'white';
      }
    }
    series.forEach(({name},j)=>{
      const a=x+j*335;
      const g=control(svg,name,[a-11,256,310,90],()=>choose(j));
      items.push({g,area:rect(g,a,284,31,31,colors[j],3),caption:text(g,a+51,312,name,35,600,'start',ink,'label',258),j,legend:true});
    });
    labels.forEach((label,i)=>{
      const y=649+(i-(labels.length-1)/2)*gap-height/2;
      text(svg,136,y+height/2+15,label,39,680,'start',ink,'',265);
      let start=x;
      const positions=[];
      series.forEach(({name,values},j)=>{
        const num=values[i], w=num*width/100, val=clean(num)+'%';
        const g=control(svg,label+' '+name+' '+val,[start,y,w,height],()=>choose(j));
        const area=rect(g,start,y,w,height,colors[j]);
        const small=w<Math.max(88,val.length*20+15);
        const cx=start+w/2, cy=y+height/2+15;
        const caption=text(g,cx,cy,val,Math.min(46,height*.49),640,'middle',ink,'value',Math.max(100,w-12));
        items.push({g,area,caption,j,legend:small});
        if(small) positions.push({caption,cx});
        if(j>0 && start>x && start<x+width) line(svg,start,y,start,y+height,'white',Math.min(5,w*.05));
        start+=w;
      });
      // Very small segments still have their exact width. Move their values below the bar.
      positions.forEach(({caption,cx},k)=>{
        const target=Math.min(x+width-118*(positions.length-1-k),Math.max(cx,(positions[k-1]?.end||0)+118));
        positions[k].end=target;
        caption.setAttribute('x',target);
        caption.setAttribute('y',y+height+43);
        caption.setAttribute('font-size',27);
        line(svg,cx,y+height,target,y+height+16,sub,1.5);
      });
    });
    choose(-1);
  }
  const draw={'前后对照':pairs,'百格占比':grid,'分组走势':trends,'构成对比':parts};
  for(const page of data.pages) {
    if(!page.chart)continue;
    const root=slides[page.number-1].querySelector('.chart-interactive');
    const svg=add(root,'svg',{viewBox:'0 0 1920 1080',role:'group','aria-label':page.title});
    draw[page.chart.kind](svg,page.chart);
  }
}

