function displayTime(value){const date=new Date(value);return Number.isNaN(date.getTime())?'—':new Intl.DateTimeFormat('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(date).replaceAll('/','-');}
const $=s=>document.querySelector(s);
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const token=location.pathname.split('/')[2],previewMode=location.pathname==='/demo/review';
const roles=['直接上级','平级','本人','下级'],numerals=['一','二','三','四','五','六','七','八','九','十'];
let state=null,index=0,drafts={},previewState=null;
function notice(message){$('#notice').textContent=message;$('#notice').className='notice';$('#notice').hidden=!message;}
async function work(fn){try{await fn();}catch(error){notice(error.message);}}
function levelForScore(score,d){if(!Number.isInteger(score)||score<d.ratingMin||score>d.ratingMax)return '';return score<d.levelCuts[0]?'低':score<d.levelCuts[1]?'中':'高';}
function validateChoice(value,d,submit,name){
  const v=value||{},score=v.score;
  if(score===null||score===undefined||score===''){if(submit)throw Error(name+'尚未评分');return;}
  const expected=levelForScore(score,d);if(!expected)throw Error(name+'请选择有效范围内的整数分数');
  if(v.level&&v.level!==expected)throw Error(name+'等级与分数不匹配：'+score+'分对应'+expected);
}
async function api(action='',body){
  if(previewMode){
    if(!previewState){
      const response=await fetch('/api/admin/demo-review');previewState=await response.json();
      if(!response.ok)throw Error(previewState.error||'演示加载失败');
      previewState.potentialQuestionTemplate=structuredClone(previewState.tasks[0]?.potentialQuestions||[]);
      previewState.tasks.forEach(task=>{task.relation='直接上级';task.previewResponses={};});
    }
    if(action==='save'){
      const task=previewState.tasks.find(t=>t.target.id===body.targetId);
      if(!task||task.relation!==body.relation)throw Error('评价对象或角色已变化，请重试');
      for(const [questions,key] of [[task.questions,'answers'],[task.potentialQuestions,'potential']])for(const q of questions)validateChoice(body[key]?.[q.id],previewState.defaults,body.submit,q.name);
      task.response={...structuredClone(body),status:body.submit?'submitted':'draft'};task.previewResponses[task.relation]=task.response;return {ok:true};
    }
    return structuredClone(previewState);
  }
  const response=await fetch('/api/review/'+token+(action?'/'+action:''),{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
  if(response.status===401){location.href='/login?next='+encodeURIComponent(location.pathname);throw Error('请重新登录');}const result=await response.json();if(!response.ok)throw Error(result.error||'操作失败');return result;
}
function render(){
  const pending=state.tasks.map((task,i)=>({task,i})).filter(v=>v.task.response?.status!=='submitted');if(!pending.some(v=>v.i===index))index=pending[0]?.i??-1;const task=state.tasks[index];if(!task){$('#review-content').innerHTML='<section class="panel"><h2>评价已完成</h2><p>当前没有待评分对象。</p><a class="button secondary" href="/workspace">返回工作空间</a></section>';return;}
  const key=previewMode?task.target.id+'|'+task.relation:task.target.id;
  const data=drafts[key]||(drafts[key]={answers:structuredClone(task.response?.answers||{}),potential:structuredClone(task.response?.potential||{})});
  const locked=task.response?.status==='submitted'||state.expired,d=state.defaults;
  const ranges=[['低',`${d.ratingMin}–${d.levelCuts[0]-1}`,'low'],['中',`${d.levelCuts[0]}–${d.levelCuts[1]-1}`,'mid'],['高',`${d.levelCuts[1]}–${d.ratingMax}`,'high']];
  function question(q,group,number){
    const value=data[group][q.id]||{},level=levelForScore(value.score,d);
    return `<article class="question compact-question" data-question="${esc(q.id)}" data-group="${group}"><div class="question-copy"><div class="question-title"><h3>${number} ${esc(q.name)}</h3><span class="item-weight">权重 ${+(q.weight*100).toFixed(4)}%</span></div><p class="question-definition">${esc(q.definition)}</p></div>
      <div class="question-rating"><div class="score-heading"><span>评分</span><output class="score-result ${level?'is-rated':''}" aria-live="polite">${level?`${value.score}分 · ${level}`:'未评分'}</output></div><fieldset class="score-options" role="radiogroup" aria-label="${esc(q.name)}评分"><legend class="visually-hidden">${esc(q.name)}评分</legend>${Array.from({length:d.ratingMax-d.ratingMin+1},(_,i)=>i+d.ratingMin).map(n=>`<label class="score-option"><input type="radio" name="${group}-${esc(q.id)}" data-score="${esc(q.id)}" data-group="${group}" value="${n}" aria-label="${esc(q.name)}：${n}分" ${value.score===n?'checked':''} ${locked?'disabled':''}><span>${n}</span></label>`).join('')}</fieldset></div>
      <details class="behavior-reference"><summary>查看行为标准 <span>低 ${ranges[0][1]} · 中 ${ranges[1][1]} · 高 ${ranges[2][1]}分</span></summary><div class="behavior-list">${ranges.map(([name,range,field])=>`<div data-anchor="${name}" class="${level===name?'anchor-selected':''}"><b>${name} · ${range}分</b><p>${esc(q[field])}</p></div>`).join('')}</div></details></article>`;
  }
  const groups=[];for(const q of task.questions){let group=groups.find(g=>g.name===(q.dimension||'通用能力'));if(!group){group={name:q.dimension||'通用能力',items:[]};groups.push(group);}group.items.push(q);}
  function section(name,items,group,n){const weight=items.reduce((sum,q)=>sum+q.weight,0)*100;return `<section class="ability-group" aria-labelledby="group-${n}"><header class="ability-group-heading"><h2 id="group-${n}">${numerals[n]||n+1}、${esc(name)}</h2><span>${items.length}项${group==='answers'?` · 合计权重 ${+weight.toFixed(4)}%`:' · 仅直接上级填写'}</span></header>${items.map((q,i)=>question(q,group,`${n+1}.${i+1}`)).join('')}</section>`;}
  $('#review-content').innerHTML=`<section class="review-heading"><div><h1>能力评价${previewMode?'<span class="preview-badge">试填</span>':''}</h1><p>根据最近${d.observationMonths}个月的表现选择${d.ratingMin}–${d.ratingMax}分。</p></div><span class="review-round">${esc(state.rater)}</span></section>
    <section class="target-card"><div class="target-person"><label for="target-select">被评价人 <span>${esc(task.target.dept)}</span></label><select id="target-select">${pending.map(({task:t,i})=>`<option value="${i}" ${i===index?'selected':''}>${esc(t.target.name)} / ${esc(t.target.id)}</option>`).join('')}</select></div><label class="role-selector">评价角色<select id="role-select" ${previewMode?'':'disabled'} title="${previewMode?'切换角色试填':'正式评价角色由管理员配置'}">${(previewMode?roles:[task.relation]).map(role=>`<option value="${esc(role)}" ${role===task.relation?'selected':''}>${esc(role)}</option>`).join('')}</select></label></section>
    ${locked?`<div class="notice">${state.expired?'本轮已截止。':'评价已提交；修改请联系管理员。'}</div>`:''}
    ${groups.map((group,n)=>section(group.name,group.items,'answers',n)).join('')}${task.potentialQuestions.length?section('潜力观察',task.potentialQuestions,'potential',groups.length):''}
    <div class="review-actions"><span id="rating-progress"></span><button class="secondary" id="save" ${locked?'disabled':''}>保存草稿</button><button id="submit" ${locked?'disabled':''}>提交评价</button></div>`;
  function progress(){const questions=[...task.questions.map(q=>[q,'answers']),...task.potentialQuestions.map(q=>[q,'potential'])],count=questions.filter(([q,group])=>!!levelForScore(data[group][q.id]?.score,d)).length;$('#rating-progress').innerHTML=`<span class="review-count">已评分 ${count}/${questions.length} 项</span><span class="review-deadline"> · 截止 ${esc(displayTime(state.round.deadline))}</span>`;}
  $('#target-select').onchange=event=>{index=Number(event.target.value);notice('');render();};
  if(previewMode)$('#role-select').onchange=event=>{const t=previewState.tasks[index];t.relation=event.target.value;t.potentialQuestions=t.relation==='直接上级'?structuredClone(previewState.potentialQuestionTemplate):[];t.response=t.previewResponses[t.relation]||null;state=structuredClone(previewState);notice('');render();};
  document.querySelectorAll('[data-score]').forEach(control=>control.onchange=()=>{const group=control.dataset.group,id=control.dataset.score,score=Number(control.value),level=levelForScore(score,d);data[group][id]={score,level};const card=control.closest('.question');card.querySelector('.score-result').textContent=`${score}分 · ${level}`;card.querySelector('.score-result').classList.add('is-rated');card.querySelectorAll('[data-anchor]').forEach(anchor=>anchor.classList.toggle('anchor-selected',anchor.dataset.anchor===level));progress();});
  async function save(submit){
    const cleaned={answers:{},potential:{}};for(const [questions,group] of [[task.questions,'answers'],[task.potentialQuestions,'potential']])for(const q of questions){const value=data[group][q.id];validateChoice(value,d,submit,q.name);if(value?.score!==undefined&&value.score!==null)cleaned[group][q.id]={score:value.score,level:levelForScore(value.score,d)};}
    if(submit&&!confirm('确认提交本次评价？'))return;[$('#save'),$('#submit')].forEach(button=>button.disabled=true);
    try{await api('save',{targetId:task.target.id,relation:task.relation,...cleaned,submit});state=await api();notice(submit?(previewMode?'试填已提交，未写入正式记录。':'评价已提交，可切换其他对象。'):'草稿已保存。');render();}
    finally{const isLocked=state.expired||state.tasks[index]?.response?.status==='submitted';[$('#save'),$('#submit')].forEach(button=>{if(button)button.disabled=isLocked;});}
  }
  $('#save').onclick=()=>work(()=>save(false));$('#submit').onclick=()=>work(()=>save(true));progress();
}
api().then(result=>{state=result;render();}).catch(error=>{notice(error.message);$('#review-content').innerHTML='<section class="panel"><h2>暂时无法打开评价</h2><a class="button secondary" href="/workspace">返回工作空间</a></section>';});
