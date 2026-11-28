function displayTime(value){const date=new Date(value);return Number.isNaN(date.getTime())?'—':new Intl.DateTimeFormat('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(date).replaceAll('/','-');}
const $=selector=>document.querySelector(selector);
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const S={state:null,detail:null,tab:'overview',roundId:'',profile:'MIDDLE',personId:'',orgId:'',personSearch:'',listSearch:'',accountSearch:'',dataSource:'round',dataView:'employees',settings:'rules',showHistory:false,progressView:'invites',accounts:null,page:0,editFile:null};
const menus=[['overview','工作台'],['progress','评价任务'],['individual','个人盘点'],['team','团队诊断'],['data','员工资料'],['models','能力模型'],['relations','评价关系'],['simulation','模拟数据'],['config','系统设置']];
const descriptions={overview:'',progress:'发放邀请，查看评价进度。',individual:'查找员工，查看盘点结果。',team:'按部门或团队查看人才分布。',data:'维护员工、绩效与组织资料。',models:'四套共性模型，支持维护行为标准与权重。',relations:'维护谁评价谁。',simulation:'500人合成数据，用于试填和查看报告。',config:'维护评分规则、数据文件与账号权限。'};
const svgPaths={overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',progress:'M9 3h6v4H9zM7 5H5v16h14V5h-2M8 12l2 2 5-5M8 18h7',individual:'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21v-2a8 8 0 0 1 16 0v2',team:'M3 4h18v16H3zM3 9h18M3 14h18M9 4v16M15 4v16',data:'M5 3h11l4 4v14H5zM16 3v5h4M8 12h9M8 16h9',models:'M12 2l9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10',relations:'M4 5h6v6H4zM14 13h6v6h-6zM10 8h7v5M7 11v6h7',simulation:'M9 3h6M10 3v6L4 20h16L14 9V3M8 14h8',config:'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2'};
const icon=name=>`<svg class="nav-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${svgPaths[name]||svgPaths.overview}" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const panel=(title,body,extra='')=>`<section class="panel ${extra}">${title?`<h3>${title}</h3>`:''}${body}</section>`;
const options=(values,selected)=>values.map(v=>`<option value="${esc(v.id??v)}" ${(v.id??v)===selected?'selected':''}>${esc(v.name??v)}</option>`).join('');
const button=(title,action,secondary=true)=>`<button type="button" class="${secondary?'secondary':''}" data-action="${action}">${title}</button>`;
function notice(message,type='info'){
  let target=$('#notice');const open=document.querySelector('dialog[open]');
  if(open&&type==='error'){target=open.querySelector('.dialog-notice');if(!target){target=document.createElement('div');target.className='notice dialog-notice';target.setAttribute('role','alert');open.querySelector('.dialog-heading').after(target);}}
  target.textContent=message;target.className='notice'+(type==='success'?' success':'')+(target.classList.contains('dialog-notice')?' dialog-notice':'');target.hidden=!message;
}
async function run(fn){try{await fn();}catch(error){notice(error.message,'error');}}
async function api(path,body){
  const response=await fetch('/api/admin/'+path,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
  if(response.status===401){location.href='/login';throw Error('请重新登录');}
  const result=await response.json();if(!response.ok)throw Error(result.error||'操作失败');return result;
}
async function load(){
  S.state=await api('state');
  if(S.state.rounds.length){
    if(!S.state.rounds.some(r=>r.id===S.roundId))S.roundId=(S.state.rounds.find(r=>r.isSimulation&&r.name.includes('已回传'))||S.state.rounds[0]).id;
    S.detail=await api('round?id='+encodeURIComponent(S.roundId));
  }else S.detail=null;
  render();if(S.state.configError)notice('资料需要修正：'+S.state.configError,'error');
}
function table(headers,rows){return `<div class="table-scroll"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.length?rows.map(row=>`<tr>${row.map(value=>`<td>${value??''}</td>`).join('')}</tr>`).join(''):`<tr><td colspan="${headers.length}" class="empty-table">暂无记录</td></tr>`}</tbody></table></div>`;}
function pagedTable(headers,rows,size=30){
  const pages=Math.max(1,Math.ceil(rows.length/size));S.page=Math.min(S.page,pages-1);
  return table(headers,rows.slice(S.page*size,(S.page+1)*size))+(rows.length>size?`<div class="pagination"><span>共 ${rows.length} 条</span><button class="secondary" data-page="${S.page-1}" ${S.page===0?'disabled':''}>上一页</button><span>${S.page+1} / ${pages}</span><button class="secondary" data-page="${S.page+1}" ${S.page>=pages-1?'disabled':''}>下一页</button></div>`:'');
}
function searchBox(id,value,placeholder='搜索姓名 / 工号'){return `<div class="toolbar"><label class="search-field"><input id="${id}" type="search" value="${esc(value)}" placeholder="${placeholder}" aria-label="${placeholder}"></label></div>`;}
function visibleRounds(){if(S.showHistory)return S.state.rounds;const seen=new Set();return S.state.rounds.filter(r=>{if(!r.isSimulation)return true;if(seen.has(r.name))return false;seen.add(r.name);return true;});}
function roundControl(){return S.detail?`<div class="round-control"><label>盘点轮次<select id="round-select">${options(visibleRounds(),S.roundId)}</select></label>${S.detail.round.isSimulation?'<span class="status-pill muted">模拟数据</span>':''}${button('刷新','refresh-round')}${button(S.showHistory?'隐藏历史':'历史轮次','history')}</div>`:'';}
function reportScope(){
  const c=S.detail.round.snapshot;
  if(!c.organization?.length)return [...new Set(c.employees.map(e=>e.dept))].map(dept=>({id:'DEPT:'+dept,name:dept}));
  const nodes=c.organization,children=new Map();for(const n of nodes){if(!children.has(n.parent))children.set(n.parent,[]);children.get(n.parent).push(n);}
  const result=[];function walk(parent,path){for(const n of (children.get(parent)||[]).sort((a,b)=>a.order-b.order)){const next=n.kind==='公司'?path:[...path,n.name];if(n.kind!=='公司')result.push({id:n.id,name:next.join(' / ')});walk(n.id,next);}}walk('',[]);return result;
}
function reportUrl(kind){const query=new URLSearchParams({round:S.roundId});if(kind==='person')query.set('employee',S.personId);else if(S.orgId)query.set('org',S.orgId);return '/report/'+kind+'?'+query;}
function roundEmployees(){if(!S.detail)return [];const c=S.detail.round.snapshot,ids=new Set(c.assignments.map(a=>a.targetId));return c.employees.filter(e=>ids.has(e.id));}
function fileList(group){
  const names=S.state.files[group]||[];
  return `<div class="file-list">${names.map(name=>`<article><b>${esc(name)}</b><div class="actions"><a class="button secondary" href="/api/admin/file?group=${group}&name=${encodeURIComponent(name)}">下载</a>${group!=='research'?`<button class="secondary" data-edit="${esc(name)}" data-group="${group}">编辑</button>`:''}</div></article>`).join('')}</div>${group==='research'?'':`<label class="button secondary upload">导入CSV<input type="file" accept=".csv" multiple data-upload="${group}"></label>`}`;
}
function metrics(values){return `<div class="metrics">${values.map(([label,value,note])=>`<div><span>${label}</span><strong>${value}</strong>${note?`<small>${note}</small>`:''}</div>`).join('')}</div>`;}
function renderOverview(){
  if(!S.detail)return panel('',`<div class="empty-state"><h3>准备第一次人才盘点</h3><p>先录入员工和评价关系，再确认能力模型。</p><div class="actions"><button data-tab="data">录入资料</button><button class="secondary" data-tab="models">查看模型</button></div></div>`);
  const r=S.detail.round,c=r.snapshot,targets=new Set(c.assignments.map(a=>a.targetId)).size,submitted=S.detail.responses.filter(v=>v.status==='submitted').length,expected=c.assignments.length,percent=expected?Math.round(submitted/expected*100):0;
  return roundControl()+metrics([['员工',c.employees.length,'当前组织范围'],['纳入盘点',targets,'已配置评价关系'],['已提交评价',`${submitted}<span class="unit">/ ${expected}</span>`,`${percent}% 已完成`],['能力模型',c.profiles.length,'基层干部、前中后台']])+`<div class="two">${panel('评价进度',`<div class="progress-track"><span style="width:${percent}%"></span></div><div class="progress-copy"><span>已提交 ${submitted} 份</span><span>${Math.max(0,expected-submitted)} 份待提交</span></div><div class="actions"><button data-tab="progress">查看评价任务</button><button class="secondary" data-tab="individual">查看个人报告</button></div>`)}${panel('当前轮次',`<ul class="compact-list"><li><label>${esc(r.name)}</label><span class="status-pill ${r.status==='closed'?'closed':''}">${r.status==='closed'?'已结束':'进行中'}</span></li><li><label>截止时间</label><span>${esc(displayTime(r.deadline))}</span></li><li><label>模型版本</label><span>${esc(c.version)}</span></li></ul>`)}</div><div class="quick-links">${[['data','员工资料'],['models','能力模型'],['relations','评价关系'],['team','团队诊断']].map(([id,label])=>`<button class="quick-link" data-tab="${id}">${icon(id)}${label}</button>`).join('')}</div>`;
}
function renderData(){
  const real=S.state.config,round=S.detail?.round.snapshot,c=S.dataSource==='round'&&round?round:real;if(!c)return panel('',fileList('input'));
  const query=S.listSearch.trim().toLowerCase(),people=c.employees.filter(e=>(e.name+' '+e.id+' '+e.dept).toLowerCase().includes(query));
  const tabs=`<div class="tabs"><button data-data-view="employees" class="${S.dataView==='employees'?'active':''}">员工档案</button><button data-data-view="performance" class="${S.dataView==='performance'?'active':''}">绩效记录</button></div>`;
  const source=`<div class="toolbar"><label><select id="data-source" aria-label="资料范围">${options([{id:'round',name:'当前轮次资料'},{id:'real',name:'真实员工资料'}],S.dataSource)}</select></label>${S.dataSource==='round'&&S.detail?.round.isSimulation?'<span class="status-pill muted">模拟数据</span>':''}</div>`;
  let rows,heads;
  if(S.dataView==='employees'){
    heads=['姓名 / 工号','部门','人员类型','岗位','学历'];rows=people.map(e=>[`<button class="text-button" data-person="${esc(e.id)}">${esc(e.name)}</button><small>${esc(e.id)}</small>`,esc(e.dept),esc(c.profiles.find(p=>p.id===e.profile)?.name||e.profile),esc(e.job||'—'),esc(e.degree||'—')]);
  }else{
    const em=new Map(c.employees.map(e=>[e.id,e]));heads=['姓名 / 工号','期间','原始等级','标准化分','状态'];rows=c.performance.filter(p=>{const e=em.get(p.employeeId);return !query||((e?.name||'')+' '+p.employeeId).toLowerCase().includes(query);}).sort((a,b)=>b.year-a.year||(b.quarter||5)-(a.quarter||5)).map(p=>[`<b>${esc(em.get(p.employeeId)?.name||'')}</b><small>${esc(p.employeeId)}</small>`,esc(p.year+(p.period==='季度'?' Q'+p.quarter:'年度')),esc((p.grade||'—')+' '+(p.label||'')),p.score??'—',p.confirmed?'已确认':'待确认']);
  }
  return source+panel('',tabs+searchBox('list-search',S.listSearch)+pagedTable(heads,rows))+panel('',`<details><summary>数据文件</summary><div class="advanced-section">${fileList('input')}</div></details>`);
}
function modelQuestions(){const c=S.state.config,p=c.profiles.find(p=>p.id===S.profile);return c.items.filter(q=>q.model===p.model).map(q=>({...q,weight:p.weights[q.id]})).sort((a,b)=>a.seq-b.seq);}
function renderModels(){
  const c=S.state.config;if(!c)return panel('模型文件',fileList('config'));
  if(!c.profiles.some(p=>p.id===S.profile))S.profile=c.profiles[0].id;
  const p=c.profiles.find(p=>p.id===S.profile),questions=modelQuestions(),groups=[...new Set(questions.map(q=>q.dimension))];
  return `<div class="tabs">${c.profiles.map(p=>`<button data-profile="${p.id}" class="${p.id===S.profile?'active':''}">${esc(p.name)}</button>`).join('')}</div>`+panel('',`<div class="model-intro"><div><h2>${esc(p.name)}</h2><p>${esc(p.common)}</p></div><span class="status-pill muted">${esc((p.status||'').startsWith('待')?'待校准':p.status||'待校准')}</span></div><form id="model-form">${groups.map((dimension,i)=>`<section class="model-group"><div class="model-group-heading"><span>${['一','二','三','四','五','六','七','八','九','十'][i]||String(i+1)}、${esc(dimension)}</span><small>${questions.filter(q=>q.dimension===dimension).length}项</small></div>${questions.filter(q=>q.dimension===dimension).map(q=>`<article class="model-item"><div><h4>${esc(q.name)}</h4><p>${esc(q.definition)}</p></div><label>权重（%）<input type="number" data-weight="${esc(q.id)}" min="0" max="100" step="any" value="${+(q.weight*100).toFixed(4)}" required></label><details><summary>行为标准</summary><div class="model-behaviors">${[['低',q.low],['中',q.mid],['高',q.high]].map(([level,text])=>`<div><b>${level}</b><p>${esc(text)}</p></div>`).join('')}</div></details></article>`).join('')}</section>`).join('')}<div class="model-form-footer"><label>目标分<input id="model-target" type="number" min="${c.defaults.ratingMin}" max="${c.defaults.ratingMax}" step="any" value="${p.target}" required></label><span id="weight-total" class="weight-total">合计 100%</span><button id="save-model">保存权重</button></div><p class="weight-source">${esc(p.weightBasis)}。变更用于新轮次。</p></form><details class="advanced-section"><summary>模型维护与研究材料</summary><div class="research-links"><button class="text-button" data-edit="01_能力模型.csv" data-group="config">编辑能力条目</button><a href="/api/admin/file?group=research&name=${encodeURIComponent('企业访谈问题与答案.csv')}">企业访谈问题</a><a href="/api/admin/file?group=research&name=${encodeURIComponent('研究摘要与建模方法.txt')}">研究依据与方法</a><a href="/api/admin/file?group=research&name=${encodeURIComponent('岗位任务与能力验证.csv')}">任务与能力验证表</a><a href="/api/admin/file?group=research&name=${encodeURIComponent('参数敏感性场景.csv')}">参数比较场景</a></div></details>`);
}
function renderRelations(){
  const c=S.state.config;if(!c)return panel('',fileList('input'));
  const names=new Map(c.employees.map(e=>[e.id,e.name])),query=S.listSearch.trim().toLowerCase(),assignments=c.assignments.filter(a=>[a.targetId,a.raterId,names.get(a.targetId),names.get(a.raterId)].join(' ').toLowerCase().includes(query));
  return panel('',`<div class="section-title"><p class="subtle">每人${c.defaults.minRaters}—${c.defaults.maxRaters}位评价人，含本人和直接上级。</p><button class="secondary" data-edit="评价关系.csv" data-group="input">维护评价关系</button></div>${searchBox('list-search',S.listSearch)}${pagedTable(['被评价人','评价人','关系'],assignments.map(a=>[`${esc(names.get(a.targetId)||a.targetId)}<small>${esc(a.targetId)}</small>`,`${esc(names.get(a.raterId)||a.raterId)}<small>${esc(a.raterId)}</small>`,esc(a.relation)]))}`)+panel('关键岗位与接班人',`<div class="section-title"><p class="subtle">已登记 ${c.successions.length} 条候选记录。</p><button class="secondary" data-edit="继任梯队.csv" data-group="input">维护继任梯队</button></div>`);
}
function renderProgress(){
  if(!S.detail)return panel('',`<div class="empty-state"><h3>还没有评价轮次</h3><p>资料准备完成后，即可发起盘点。</p>${button('发起盘点','launch',false)}</div>`);
  const r=S.detail.round,c=r.snapshot,names=new Map(c.employees.map(e=>[e.id,e.name])),query=S.listSearch.trim().toLowerCase();
  const tabs=`<div class="tabs"><button data-progress-view="invites" class="${S.progressView==='invites'?'active':''}">邀请与进度</button><button data-progress-view="responses" class="${S.progressView==='responses'?'active':''}">提交记录</button></div>`;
  let heads,rows;
  if(S.progressView==='invites'){
    heads=['评价人','任务数','已提交','状态','邀请链接'];rows=S.detail.invitations.filter(i=>(i.raterId+' '+names.get(i.raterId)).toLowerCase().includes(query)).map(i=>{const total=c.assignments.filter(a=>a.raterId===i.raterId).length,done=S.detail.responses.filter(v=>v.raterId===i.raterId&&v.status==='submitted').length;return [`<b>${esc(names.get(i.raterId))}</b><small>${esc(i.raterId)}</small>`,total,done,`<span class="status-pill ${done===total?'closed':'muted'}">${done===total?'已完成':'待完成'}</span>`,`<button class="secondary" data-copy-url="${esc(i.url)}">复制链接</button>`];});
  }else{
    const open=r.status==='active'&&Date.parse(r.deadline)>Date.now();heads=['评价人','被评价人','状态','操作'];rows=[...S.detail.responses].filter(v=>[v.raterId,v.targetId,names.get(v.raterId),names.get(v.targetId)].join(' ').toLowerCase().includes(query)).sort((a,b)=>(b.updatedAt||'').localeCompare(a.updatedAt||'')).map(v=>[`${esc(names.get(v.raterId))}<small>${esc(v.raterId)}</small>`,`${esc(names.get(v.targetId))}<small>${esc(v.targetId)}</small>`,v.status==='submitted'?'已提交':'草稿',v.status==='submitted'?`<button class="text-button" data-reopen="${esc(v.id)}" ${open?'':'disabled'}>重新开放</button>`:'—']);
  }
  return roundControl()+panel('',tabs+searchBox('list-search',S.listSearch)+pagedTable(heads,rows));
}
function renderIndividual(){
  if(!S.detail)return panel('',`<div class="empty-state"><h3>暂无个人报告</h3><p>发起盘点后可在此查看。</p></div>`);
  const people=roundEmployees().filter(e=>(e.name+' '+e.id).toLowerCase().includes(S.personSearch.trim().toLowerCase()));if(!people.some(e=>e.id===S.personId))S.personId=people[0]?.id||'';
  return `<section class="report-toolbar"><label class="round-picker">盘点轮次<select id="round-select">${options(visibleRounds(),S.roundId)}</select></label><label>搜索姓名 / 工号<input id="person-search" type="search" value="${esc(S.personSearch)}" placeholder="输入姓名或工号"></label><label>员工<select id="person-select">${people.map(e=>`<option value="${esc(e.id)}" ${e.id===S.personId?'selected':''}>${esc(e.name)} / ${esc(e.id)}</option>`).join('')||'<option>无匹配员工</option>'}</select></label><span class="search-count" id="person-count">${people.length}人</span></section><div id="person-report"></div>`;
}
function renderPersonReport(){
  const target=$('#person-report');if(!target)return;
  if(!S.personId){target.innerHTML=panel('',`<div class="empty-state"><h3>没有找到匹配员工</h3><p>试试姓名中的部分文字或工号。</p></div>`);return;}
  const link=reportUrl('person');target.innerHTML=`<div class="report-links"><div class="actions"><a class="button secondary" target="_blank" href="${link}">打开完整报告</a>${button('潜力校准','calibrate')}</div>${S.detail.round.isSimulation?'<span class="status-pill muted">模拟数据</span>':''}</div><iframe class="report-frame" title="个人盘点报告" src="${link}"></iframe>`;
}
function renderTeam(){
  if(!S.detail)return panel('',`<div class="empty-state"><h3>暂无团队报告</h3><p>发起盘点后可在此查看。</p></div>`);
  const scopes=reportScope();if(!scopes.some(n=>n.id===S.orgId))S.orgId='';const link=reportUrl('team'),csv='/api/admin/team-csv?'+new URLSearchParams({round:S.roundId,...(S.orgId?{org:S.orgId}:{})});
  return `<section class="report-toolbar"><label class="round-picker">盘点轮次<select id="round-select">${options(visibleRounds(),S.roundId)}</select></label><label>组织范围<select id="org-select">${options([{id:'',name:'全部组织'},...scopes],S.orgId)}</select></label></section><div class="report-links"><div class="actions"><a class="button secondary" target="_blank" href="${link}">打开完整报告</a><a class="button secondary" href="${csv}">导出员工清单</a></div>${S.detail.round.isSimulation?'<span class="status-pill muted">模拟数据</span>':''}</div><iframe class="report-frame" title="团队诊断报告" src="${link}"></iframe>`;
}
function renderSimulation(){
  const summary=S.state.simulationSummary;if(!summary)return panel('',`<p>模拟资料尚未生成。</p>`);
  return panel('',`<div class="simulation-heading"><div><h2>500人模拟</h2><p>模拟员工、绩效、评价和组织结构，可修改后重新测算。</p></div><span class="simulation-tag">合成数据</span></div>${metrics([['员工',summary.employees],['纳入盘点',summary.targets],['已回传评分',summary.answers],['九宫格落位',summary.placed]])}<div class="actions"><a class="button" target="_blank" href="/demo/review">试填评分表</a><button class="secondary" data-action="simulation-report">查看团队报告</button>${button('重新测算','reload-simulation')}</div><details class="advanced-section"><summary>专属评分链接</summary>${table(['人员类型','评价人','工号','链接'],summary.samples.map(s=>[esc(s['人员类型']),esc(s['姓名']),esc(s['评价人工号']),`<button class="secondary" data-copy-url="${esc(s['专属链接'])}">复制链接</button>`]))}<p class="source-note">专属链接需使用对应工号账号登录。</p></details><details class="advanced-section"><summary>模拟数据文件</summary>${fileList('simulation')}</details>`);
}
function renderSettings(){
  const c=S.state.config,tabs=`<div class="tabs">${[['rules','评分规则'],['files','数据文件'],['accounts','账号权限']].map(([id,name])=>`<button data-settings="${id}" class="${S.settings===id?'active':''}">${name}</button>`).join('')}</div>`;
  if(S.settings==='files')return tabs+panel('配置文件',fileList('config'));
  if(S.settings==='accounts')return tabs+renderAccounts();
  if(!c)return tabs+panel('',fileList('config'));
  const d=c.defaults;return tabs+`<div class="settings-grid">${panel('能力评分',`<div class="settings-row"><span>评分范围</span><b>${d.ratingMin}—${d.ratingMax}分</b></div><div class="settings-row"><span>低 / 中 / 高</span><b>${d.ratingMin}—${d.levelCuts[0]-1} / ${d.levelCuts[0]}—${d.levelCuts[1]-1} / ${d.levelCuts[1]}—${d.ratingMax}</b></div><div class="settings-row"><span>观察周期</span><b>${d.observationMonths}个月</b></div><div class="settings-row"><span>评价人数</span><b>${d.minRaters}—${d.maxRaters}人</b></div><details class="advanced-section"><summary>评价关系权重</summary>${Object.entries(d.roleWeights).map(([role,w])=>`<div class="settings-row"><span>${esc(role)}</span><b>${+(w*100).toFixed(4)}%</b></div>`).join('')}</details>`)}${panel('综合绩效',`<div class="settings-row"><span>年度 / 季度占比</span><b>${d.performanceAnnualWeight}% / ${d.performanceQuarterWeight}%</b></div><div class="settings-row"><span>年度由远到近</span><b>${d.annualPeriodWeights.join(' / ')}</b></div><div class="settings-row"><span>季度由远到近</span><b>${d.quarterPeriodWeights.join(' / ')}</b></div><div class="settings-row"><span>低中 / 中高分界</span><b>${d.performanceCuts.join(' / ')}</b></div><details class="advanced-section"><summary>期间与覆盖要求</summary><div class="settings-row"><span>年度截至</span><b>${d.perfYear}年</b></div><div class="settings-row"><span>基准日</span><b>${esc(d.asOfDate)}</b></div><div class="settings-row"><span>最低有效记录</span><b>${d.minAnnualPeriods}个年度，${d.minQuarterPeriods}个季度</b></div></details>`)}</div><div class="actions" style="margin-top:20px"><button class="secondary" data-edit="05_评分参数.csv" data-group="config">编辑评分规则</button><button class="secondary" data-edit="06_绩效等级.csv" data-group="config">绩效等级映射</button></div><p class="source-note">参数以保存的CSV为准，新轮次使用最新配置。</p>`;
}
function renderAccounts(){
  if(!S.accounts){run(async()=>{S.accounts=(await api('accounts')).accounts;if(S.tab==='config'&&S.settings==='accounts')render();});return panel('',`<div class="loading-state">正在加载账号…</div>`);}
  const query=S.accountSearch.trim().toLowerCase(),accounts=S.accounts.filter(a=>[a['账号'],a['姓名'],a['员工编号']].join(' ').toLowerCase().includes(query));
  return panel('',searchBox('account-search',S.accountSearch,'搜索账号、姓名或工号')+pagedTable(['姓名 / 账号','工号','角色','可查看范围','状态','操作'],accounts.map(a=>[`<b>${esc(a['姓名'])}</b><small>${esc(a['账号'])}</small>`,esc(a['员工编号']||'—'),esc(a['角色']),esc(a['角色']==='管理员'?'全部':a['角色']==='用户'?'本人评价任务':a['可查看部门']==='*'?'全部组织':a['可查看部门'].split('|').join('、')||'未授权'),a['启用']==='是'?'启用':'停用',`<button class="secondary" data-account="${esc(a['账号'])}">设置权限</button>`]))+`<p class="source-note">密码在本机账号维护工具中设置。</p>`);
}
function render(){
  $('.page-content').classList.toggle('report-page',['individual','team'].includes(S.tab));
  const current=menus.find(([id])=>id===S.tab);$('#title').textContent=current[1];$('#breadcrumb').textContent=current[1];$('#subtitle').textContent=descriptions[S.tab];
  $('#nav').innerHTML=menus.map(([id,label],i)=>(i===4?'<div class="nav-separator"></div>':'')+`<button data-tab="${id}" class="${id===S.tab?'active':''}">${icon(id)}${label}</button>`).join('');
  $('#page-actions').innerHTML=S.tab==='overview'?button('发起盘点','launch',false):S.tab==='progress'?(S.detail?.round.status==='active'?button('结束轮次','close-round'):'')+button('导出邀请','export-links')+button('发起盘点','launch',false):S.tab==='models'?'<a class="button secondary" href="/demo/review" target="_blank">预览评分表</a>':S.tab==='data'?'<button class="secondary" data-action="input-files">数据文件</button>':S.tab==='config'?button('重新读取','reload'):'';
  const views={overview:renderOverview,data:renderData,models:renderModels,relations:renderRelations,progress:renderProgress,individual:renderIndividual,team:renderTeam,simulation:renderSimulation,config:renderSettings};$('#content').innerHTML=views[S.tab]();bindView();if(S.tab==='individual')renderPersonReport();
}
function preserveSearch(id,value){render();const input=$(id);if(input){input.focus();input.setSelectionRange(value.length,value.length);}}
function bindView(){
  if($('#round-select'))$('#round-select').onchange=event=>run(async()=>{S.roundId=event.target.value;S.detail=await api('round?id='+encodeURIComponent(S.roundId));S.page=0;render();});
  if($('#list-search'))$('#list-search').oninput=e=>{S.listSearch=e.target.value;S.page=0;preserveSearch('#list-search',S.listSearch);};
  if($('#account-search'))$('#account-search').oninput=e=>{S.accountSearch=e.target.value;S.page=0;preserveSearch('#account-search',S.accountSearch);};
  if($('#data-source'))$('#data-source').onchange=e=>{S.dataSource=e.target.value;S.page=0;render();};
  if($('#person-select'))$('#person-select').onchange=e=>{S.personId=e.target.value;renderPersonReport();};
  if($('#person-search'))$('#person-search').oninput=e=>{
    S.personSearch=e.target.value;const people=roundEmployees().filter(p=>(p.name+' '+p.id).toLowerCase().includes(S.personSearch.trim().toLowerCase())),old=S.personId;if(!people.some(p=>p.id===S.personId))S.personId=people[0]?.id||'';
    $('#person-select').innerHTML=people.map(p=>`<option value="${esc(p.id)}" ${p.id===S.personId?'selected':''}>${esc(p.name)} / ${esc(p.id)}</option>`).join('')||'<option>无匹配员工</option>';$('#person-count').textContent=people.length+'人';if(old!==S.personId)renderPersonReport();
  };
  if($('#org-select'))$('#org-select').onchange=e=>{S.orgId=e.target.value;render();};

  if($('#model-form')){
    const total=()=>{const sum=[...document.querySelectorAll('[data-weight]')].reduce((sum,input)=>sum+Number(input.value||0),0),valid=Math.abs(sum-100)<.0001;$('#weight-total').textContent=`合计 ${+sum.toFixed(4)}%`;$('#weight-total').classList.toggle('invalid',!valid);$('#save-model').disabled=!valid;};document.querySelectorAll('[data-weight]').forEach(input=>input.oninput=total);total();
    $('#model-form').onsubmit=e=>{e.preventDefault();run(async()=>{const weights=Object.fromEntries([...document.querySelectorAll('[data-weight]')].map(input=>[input.dataset.weight,Number(input.value)]));const result=await api('model',{modelId:S.profile,weights,target:Number($('#model-target').value),fingerprint:S.state.config.fingerprint});await load();notice(result.message,'success');});};
  }
}
function modal(title,content,onSubmit){
  const dialog=$('#action-dialog');dialog.querySelectorAll('.dialog-notice').forEach(el=>el.remove());$('#action-title').textContent=title;$('#action-content').innerHTML=content;dialog.showModal();
  const form=dialog.querySelector('form');if(form&&onSubmit)form.onsubmit=event=>{event.preventDefault();run(async()=>{const submit=form.querySelector('button[type="submit"]');submit.disabled=true;try{await onSubmit(new FormData(form));}finally{submit.disabled=false;}});};
}
function csvDownload(name,heads,rows){
  const quote=value=>{let text=String(value??'');if(/^[=+@\-\t\r]/.test(text))text="'"+text;return '"'+text.replaceAll('"','""')+'"';},blob=new Blob(['\ufeff'+[heads,...rows].map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),link=document.createElement('a'),url=URL.createObjectURL(blob);link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function editCSV(name,group){
  S.editFile={name,group};const response=await fetch('/api/admin/file?'+new URLSearchParams({group,name}));if(!response.ok)throw Error('无法读取文件');$('#csv-title').textContent=name;$('#csv-editor').value=await response.text();$('#csv-dialog').querySelectorAll('.dialog-notice').forEach(el=>el.remove());$('#csv-dialog').showModal();
}
function employeeFacts(id){
  const c=S.dataSource==='round'&&S.detail?S.detail.round.snapshot:S.state.config,e=c.employees.find(e=>e.id===id);if(!e)return;
  const fields=[['工号',e.id],['姓名',e.name],['部门',e.dept],['团队',c.organization?.find(n=>n.id===e.orgId)?.name],['人员类型',c.profiles.find(p=>p.id===e.profile)?.name],['岗位',e.job],['管理角色',e.role],['业务板块',e.board],['职级',e.grade],['直属上级',e.managerId],['年龄',e.age],['年龄基准日',e.ageDate],['入职日期',e.hireDate],['司龄（年）',e.tenureInput],['现岗位任职日期',e.jobStartDate],['岗龄（年）',e.jobTenure],['学历',e.degree],['学位',e.educationDegree],['专业',e.major],['技术方向',e.direction],['专业领域',e.specialty],['相关经验（年）',e.experience],['专业资格',e.certifications],['直接下属数',e.directReports],['关键岗位',e.critical],['发展意愿',e.willing],['工作地点',e.location],['在职状态',e.status]];
  modal('员工资料',`<dl class="readonly-facts">${fields.map(([name,value])=>`<div><dt>${name}</dt><dd>${esc(value??'—')}</dd></div>`).join('')}</dl>`);
}
async function action(name){
  if(name==='history'){S.showHistory=!S.showHistory;render();}
  if(name==='reload'){await load();notice('已重新读取资料。','success');}
  if(name==='refresh-round'){await load();notice('已刷新评价进度。','success');}
  if(name==='input-files')modal('员工数据文件',fileList('input'));
  if(name==='simulation-report'){S.roundId=S.state.simulationSummary.roundId;S.detail=await api('round?id='+S.roundId);S.tab='team';S.orgId='';render();}
  if(name==='reload-simulation'){const result=await api('simulation/reload',{});S.roundId=result.summary.roundId;await load();notice('模拟测算已更新。','success');}
  if(name==='export-links'){
    if(!S.detail)throw Error('请先选择评价轮次');const names=new Map(S.detail.round.snapshot.employees.map(e=>[e.id,e.name]));csvDownload('评价邀请链接.csv',['评价人工号','姓名','专属链接'],S.detail.invitations.map(i=>[i.raterId,names.get(i.raterId),i.url]));
  }
  if(name==='close-round'){modal('结束本轮盘点','<form class="modal-form"><p>结束后，评价人将不能继续提交本轮问卷。</p><div class="dialog-actions"><button type="button" class="secondary" data-close-dialog>取消</button><button type="submit">结束本轮</button></div></form>',async()=>{await api('close',{roundId:S.roundId,revision:S.detail.round.revision});$('#action-dialog').close();await load();notice('本轮盘点已结束。','success');});}
  if(name==='launch'){
    const due=new Date(Date.now()+14*86400000).toISOString().slice(0,10);
    modal('发起盘点',`<form class="modal-form"><label>轮次名称<input name="name" required placeholder="2026年人才盘点"></label><label>截止日期<input name="deadline" type="date" value="${due}" required></label><p>本轮将使用当前员工、组织、模型与评价关系。</p><div class="dialog-actions"><button type="button" class="secondary" data-close-dialog>取消</button><button type="submit">生成评价任务</button></div></form>`,async form=>{const result=await api('launch',{name:form.get('name'),deadline:form.get('deadline')+'T23:59:59+08:00'});S.roundId=result.id;S.tab='progress';$('#action-dialog').close();await load();notice('盘点已发起，可复制或导出邀请链接。','success');});
  }
  if(name==='calibrate'){
    const cal=S.detail.round.calibrations[S.personId]||{};
    modal('潜力校准',`<form class="modal-form"><label>潜力分（0—100）<input name="score" type="number" min="0" max="100" step="0.1" required value="${esc(cal.score??'')}"></label><label>目标发展方向<input name="direction" value="${esc(cal.direction||'')}" required></label><label>校准依据<textarea name="evidence" required>${esc(cal.evidence||'')}</textarea></label><div class="dialog-actions"><button class="secondary" type="button" data-close-dialog>取消</button><button type="submit">确认校准</button></div></form>`,async form=>{await api('calibrate',{roundId:S.roundId,revision:S.detail.round.revision,employeeId:S.personId,score:Number(form.get('score')),direction:form.get('direction'),evidence:form.get('evidence')});$('#action-dialog').close();await load();notice('潜力校准已保存。','success');});
  }
}
document.addEventListener('click',event=>{
  const el=event.target.closest('button,a');if(!el)return;
  if(el.hasAttribute('data-close-dialog')){el.closest('dialog').close();return;}
  if(el.dataset.tab){S.tab=el.dataset.tab;S.page=0;S.listSearch='';notice('');render();return;}
  if(el.dataset.profile){S.profile=el.dataset.profile;render();return;}
  if(el.dataset.settings){S.settings=el.dataset.settings;S.page=0;render();return;}
  if(el.dataset.progressView){S.progressView=el.dataset.progressView;S.page=0;render();return;}
  if(el.dataset.dataView){S.dataView=el.dataset.dataView;S.page=0;render();return;}
  if(el.dataset.page!==undefined){S.page=Math.max(0,Number(el.dataset.page));render();return;}
  if(el.dataset.edit){run(()=>editCSV(el.dataset.edit,el.dataset.group));return;}
  if(el.dataset.person){employeeFacts(el.dataset.person);return;}
  if(el.dataset.copyUrl){run(async()=>{await navigator.clipboard.writeText(el.dataset.copyUrl);notice('已复制邀请链接。','success');});return;}
  if(el.dataset.reopen){run(async()=>{await api('reopen',{roundId:S.roundId,responseId:el.dataset.reopen});await load();notice('该评价已重新开放。','success');});return;}
  if(el.dataset.account){const a=S.accounts.find(a=>a['账号']===el.dataset.account);modal('账号权限',`<form class="modal-form"><p>${esc(a['姓名'])} / ${esc(a['账号'])}</p><label>角色<select name="role">${options(['用户','领导','管理员'],a['角色'])}</select></label><label>可查看部门<input name="scope" value="${esc(a['可查看部门'])}" placeholder="多个部门用 | 分隔；* 表示全部"></label><label>状态<select name="enabled">${options([{id:'是',name:'启用'},{id:'否',name:'停用'}],a['启用'])}</select></label><div class="dialog-actions"><button type="button" class="secondary" data-close-dialog>取消</button><button type="submit">保存权限</button></div></form>`,async form=>{await api('account',{account:a['账号'],role:form.get('role'),scope:form.get('scope'),enabled:form.get('enabled')});$('#action-dialog').close();S.accounts=null;render();notice('账号权限已保存。','success');});return;}
  if(el.dataset.action)run(()=>action(el.dataset.action));
});
$('#csv-save').onclick=()=>run(async()=>{const button=$('#csv-save');button.disabled=true;try{const result=await api('import',{files:[{...S.editFile,text:$('#csv-editor').value}]});$('#csv-dialog').close();S.accounts=null;await load();notice(result.message,'success');}finally{button.disabled=false;}});
$('#logout').onclick=async()=>{await fetch('/api/auth/logout',{method:'POST'});location.href='/login';};
fetch('/api/auth/me').then(response=>response.json()).then(a=>{$('#account-name').textContent=a['姓名']||'管理员';}).catch(()=>{});
run(load);

document.addEventListener('change',event=>{const input=event.target;if(!input.matches('[data-upload]'))return;run(async()=>{const files=await Promise.all([...input.files].map(async file=>({name:file.name,group:input.dataset.upload,text:await file.text()})));const result=await api('import',{files});if(input.closest('dialog'))input.closest('dialog').close();await load();notice(result.message,'success');});});
