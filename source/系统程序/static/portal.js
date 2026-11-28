function displayTime(value){const date=new Date(value);return Number.isNaN(date.getTime())?'—':new Intl.DateTimeFormat('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(date).replaceAll('/','-');}
const $=selector=>document.querySelector(selector),esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const P={account:null,tasks:[],reports:null,tab:'tasks',roundId:'',personId:'',orgId:'',search:'',showHistory:false};
const options=(values,selected)=>values.map(value=>`<option value="${esc(value.id??value)}" ${(value.id??value)===selected?'selected':''}>${esc(value.name??value)}</option>`).join('');
async function api(path){const response=await fetch('/api/portal/'+path);if(response.status===401){location.href='/login';throw Error('请重新登录');}const result=await response.json();if(!response.ok)throw Error(result.error||'无法加载');return result;}
function showError(error){$('#portal-notice').textContent=error.message;$('#portal-notice').className='notice';$('#portal-notice').hidden=false;}
function visibleRounds(){const rounds=P.reports.rounds;if(P.showHistory)return rounds;const seen=new Set();return rounds.filter(r=>{if(!r.isSimulation)return true;if(seen.has(r.name))return false;seen.add(r.name);return true;});}
function currentRound(){return P.reports?.rounds.find(r=>r.id===P.roundId);}
function filteredPeople(){return currentRound().employees.filter(e=>(e.name+' '+e.id).toLowerCase().includes(P.search.trim().toLowerCase()));}
function reportLink(){const query=new URLSearchParams({round:P.roundId});if(P.tab==='person')query.set('employee',P.personId);else if(P.orgId)query.set('org',P.orgId);return '/report/'+(P.tab==='person'?'person':'team')+'?'+query;}
function renderFrame(){const target=$('#portal-report');if(!target)return;if(P.tab==='person'&&!P.personId){target.innerHTML='<section class="panel empty-state"><h3>没有找到匹配员工</h3><p>试试姓名中的部分文字或工号。</p></section>';return;}const link=reportLink();target.innerHTML=`<div class="report-links"><a class="button secondary" target="_blank" href="${link}">打开完整报告</a>${currentRound().isSimulation?'<span class="status-pill muted">模拟数据</span>':''}</div><iframe class="report-frame" title="${P.tab==='person'?'个人盘点':'团队诊断'}报告" src="${link}"></iframe>`;}
async function render(){
  $('.page-content').classList.toggle('report-page',['person','team'].includes(P.tab));
  const menus=[['tasks','评价任务'],...(P.account['角色']==='用户'?[]:[['person','个人盘点'],['team','团队诊断']])],title=menus.find(([id])=>id===P.tab)[1];
  $('#portal-nav').innerHTML=menus.map(([id,name])=>`<button data-tab="${id}" class="${P.tab===id?'active':''}">${name}</button>`).join('');$('#portal-title').textContent=title;$('#portal-breadcrumb').textContent=title;$('#portal-description').textContent='';$('#portal-notice').hidden=true;
  if(P.tab==='tasks'){
    $('#portal-content').innerHTML=P.tasks.length?`<div class="task-list">${P.tasks.map(t=>`<article class="task-card"><div><h3>${esc(t.name)}</h3><p>待评 ${t.count-t.submitted} 人，截止 ${esc(displayTime(t.deadline))}</p></div><a class="button" href="${esc(t.url)}">进入评分</a></article>`).join('')}</div>`:'<section class="panel empty-state"><h3>暂无待评分任务</h3></section>';
  }else{
    if(!P.reports)P.reports=await api('reports');const rounds=visibleRounds();
    if(!rounds.length){$('#portal-content').innerHTML='<section class="panel empty-state"><h3>暂无可查看报告</h3></section>';}
    else{
      if(!rounds.some(r=>r.id===P.roundId))P.roundId=(rounds.find(r=>r.name.includes('已回传'))||rounds[0]).id;
      const r=currentRound(),people=filteredPeople(),scopes=(r.organizations||[]).filter(n=>n.kind!=='公司');if(!people.some(e=>e.id===P.personId))P.personId=people[0]?.id||'';if(!scopes.some(n=>n.id===P.orgId))P.orgId='';
      $('#portal-content').innerHTML=`<section class="report-toolbar"><label class="round-picker">盘点轮次<select id="portal-round">${options(rounds,P.roundId)}</select></label>${P.tab==='person'?`<label>搜索姓名 / 工号<input id="portal-search" type="search" value="${esc(P.search)}" placeholder="输入姓名或工号"></label><label>员工<select id="portal-person">${people.map(e=>`<option value="${esc(e.id)}" ${e.id===P.personId?'selected':''}>${esc(e.name)} / ${esc(e.id)}</option>`).join('')||'<option>无匹配员工</option>'}</select></label><span class="search-count" id="portal-count">${people.length}人</span>`:`<label>组织范围<select id="portal-org">${options([{id:'',name:'全部授权范围'},...scopes],P.orgId)}</select></label>`}</section><div id="portal-report"></div>`;renderFrame();
      $('#portal-round').onchange=e=>{P.roundId=e.target.value;render().catch(showError);};
      if($('#portal-person'))$('#portal-person').onchange=e=>{P.personId=e.target.value;renderFrame();};
      if($('#portal-org'))$('#portal-org').onchange=e=>{P.orgId=e.target.value;renderFrame();};
      if($('#portal-search'))$('#portal-search').oninput=e=>{P.search=e.target.value;const people=filteredPeople(),old=P.personId;if(!people.some(p=>p.id===P.personId))P.personId=people[0]?.id||'';$('#portal-person').innerHTML=people.map(p=>`<option value="${esc(p.id)}" ${p.id===P.personId?'selected':''}>${esc(p.name)} / ${esc(p.id)}</option>`).join('')||'<option>无匹配员工</option>';$('#portal-count').textContent=people.length+'人';if(old!==P.personId)renderFrame();};
    }
  }
  document.querySelectorAll('[data-tab]').forEach(button=>button.onclick=()=>{P.tab=button.dataset.tab;render().catch(showError);});
}
$('#logout').onclick=async()=>{await fetch('/api/auth/logout',{method:'POST'});location.href='/login';};
api('tasks').then(result=>{P.tasks=result.tasks;P.account=result.account;$('#account-name').textContent=P.account['姓名'];$('#permission-note').textContent=P.account['角色']==='用户'?'评价工作台':'领导工作台';return render();}).catch(showError);
