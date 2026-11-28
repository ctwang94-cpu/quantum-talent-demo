"""Python生成个人盘点、团队诊断及可离线打开的交互报告。"""
from html import escape
from datetime import datetime
from urllib.parse import urlencode
import re,tempfile
from pathlib import Path
import data
import charts,organization
from analysis import individual,team,band
from data import ROOT


def h(value):return escape(str(value if value is not None else ''))
def f(value):return f'{value:.1f}' if isinstance(value,(int,float)) else '—'
def percent(a,b):return f'{a/b*100:.0f}%' if b else '—'
def weight_percent(value):return f'{value*100:.4f}'.rstrip('0').rstrip('.')+'%'
def record_day(value):return datetime.fromisoformat(value).astimezone().date().isoformat()
def level(value,cuts):return ['低','中','高'][band(value,cuts)] if value is not None else '待确认'
def table(headers,rows):
    body=''.join('<tr>'+''.join('<td>'+str(value)+'</td>' for value in row)+'</tr>' for row in rows)
    if not body:body='<tr><td colspan="'+str(len(headers))+'" class="report-empty">暂无记录</td></tr>'
    return '<div class="table-scroll"><table><thead><tr>'+''.join('<th>'+h(value)+'</th>' for value in headers)+'</tr></thead><tbody>'+body+'</tbody></table></div>'
def panel(title,body,classes=''):
    return '<section class="panel '+classes+'"><h2>'+h(title)+'</h2>'+body+'</section>'
def detail(title,body,note=''):
    return '<details class="panel report-detail"><summary><span>'+h(title)+'</span>'+('<small>'+h(note)+'</small>' if note else '')+'</summary><div class="report-detail-content">'+body+'</div></details>'
def shell(title,body,demo=False):
    css=''.join((ROOT/'系统程序/static'/name).read_text(encoding='utf8') for name in ['style.css','fonts.css','report.css'])
    script=(ROOT/'系统程序/static/report.js').read_text(encoding='utf8')
    return '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+h(title)+'</title><style>'+css+'</style></head><body class="report-body"><div class="print-controls"><a href="/">返回工作台</a>'+('<span class="report-demo">模拟数据</span>' if demo else '')+'<button onclick="window.print()">打印 / 保存PDF</button></div><main class="report-main">'+body+'<footer>量子科技人才盘点</footer></main><script>'+script+'</script></body></html>'
def title(kind,name,context):
    return '<header class="report-title"><span class="report-kind">'+h(kind)+'</span><h1>'+h(name)+'</h1><p>'+h(context)+'</p></header>'
def metrics(values,classes=''):
    return '<div class="metrics '+classes+'">'+''.join('<div><span>'+h(label)+'</span><strong>'+h(value)+'</strong><small>'+h(note)+'</small></div>' for label,value,note in values)+'</div>'
def person_link(round,id):
    endpoint='/demo/person' if round['id'] in ['DEMO','SIMULATION'] else '/report/person'
    return endpoint+'?'+urlencode(dict(round=round['id'],employee=id))
def person_name_link(round,employee):
    return '<a target="_blank" href="'+h(person_link(round,employee['id']))+'" title="查看个人报告">'+h(employee['name'])+'</a>'
def report_method(c,round,extra=''):
    return detail('统计口径','<p>模型：'+h(c['version'])+'。本轮资料保存于 '+h(record_day(round['createdAt']))+'。</p><p>九宫格使用综合绩效与已确认潜力；缺少必要资料时待落位。年龄、学历和司龄仅作背景。</p>'+extra+'<p class="source-note">配置标识：'+h(c['fingerprint'])+'</p>')


def individual_html(round,responses,id,demo=False):
    r=individual(round,responses,id)
    if not r:raise ValueError('该员工不在本轮被评价范围')
    c=round['snapshot'];e=r['employee'];d=c['defaults'];maximum=d['ratingMax']
    body=title('个人盘点',e['name'],f"{e['id']}　{e['dept']}　{e.get('job') or r['profile']['name']}")
    body+=metrics([
        ('能力评分',f(r['score'])+f' / {maximum:g}',f"已回收 {r['submitted']}/{r['expected']} 份评价"),
        ('综合绩效',level(r['performance'],d['performanceCuts']),f(r['performance'])+'分' if r['performance'] is not None else '历史绩效待补充'),
        ('发展潜力',level(r['potential'],d['potentialCuts']),f(r['potential'])+'分，已确认' if r['potential'] is not None else '待校准确认'),
    ],'three-metrics')
    if r['pending']:body+='<div class="notice">待补充：'+h('；'.join(r['pending']))+'</div>'
    box_name=r['box']['name'] if r['box'] else '待落位'
    body+='<div class="report-overview">'+panel('人才九宫格',charts.nine_box(highlight=r['box'])+'<p class="chart-caption">当前落位：<b>'+h(box_name)+'</b></p>')+panel('能力雷达',charts.radar(r['dimensions'],r['target'],maximum))+'</div>'
    strengths='<div class="strengths">'+''.join('<span>'+h(q['name'])+' <b>'+f(q['score'])+'</b></span>' for q in r['strengths'])+'</div>'
    development=''
    for i,s in enumerate(r['suggestions']):
        development+='<article class="development"><div class="development-heading"><h3>'+h(s['name'])+'</h3><span>'+f(s['score'])+' / 目标 '+f(s['target'])+'</span></div><p>'+h(s['goal'])+'</p><details><summary>30 / 60 / 90天计划</summary><ol>'+''.join('<li><b>'+label+'</b><span>'+h(s[key])+'</span></li>' for label,key in [('30天','thirty'),('60天','sixty'),('90天','ninety')])+'</ol></details></article>'
    if not development:development='<p class="source-note">当前暂无明确能力差距，可结合发展方向安排拓展任务。</p>'
    body+=panel('优势与发展重点',strengths+development)
    scores=table(['能力项','权重','综合评分','上级','平级','本人','下级','有效评分'],[[h(q['name'])+'<small>'+h(q['dimension'])+'</small>',weight_percent(q['weight']),f(q['score']),*[f(q['groups'].get(role)) for role in ['直接上级','平级','本人','下级']],f"{q['validCount']}/{r['expected']}"] for q in r['questions']])
    scores+='<p class="source-note">同类评价先取平均，再按类别权重合成。已配置但缺少有效评分的类别保持缺失。</p>'
    scores+=table(['能力维度','综合评分','自评','他评'],[[h(v['name']),f(v['score']),f(v['self']),f(v['other'])] for v in r['dimensions']])
    body+=detail('能力评分明细',scores,f"{len(r['questions'])}项能力")
    pd=r['performanceDetails'];performance=''
    if not pd.get('legacy'):
        performance+=table(['来源','加权得分','综合占比','有效期间','期间权重（由远到近）'],[
            ['近三年年度',f(pd['annual']['score']),f"{pd['annualWeight']:g}%",f"{pd['annual']['available']}/3",h(' / '.join(str(v)+'%' for v in d['annualPeriodWeights']))],
            ['最近一年季度',f(pd['quarter']['score']),f"{pd['quarterWeight']:g}%",f"{pd['quarter']['available']}/4",h(' / '.join(str(v)+'%' for v in d['quarterPeriodWeights']))],
        ])
        performance+='<p>综合绩效 = 年度加权分 × '+h(pd['annualWeight'])+'% + 季度加权分 × '+h(pd['quarterWeight'])+'%。</p>'
        performance+='<p class="source-note">低中分界 '+h(d['performanceCuts'][0])+'，中高分界 '+h(d['performanceCuts'][1])+'。至少需要 '+h(d['minAnnualPeriods'])+' 个有效年度和 '+h(d['minQuarterPeriods'])+' 个有效季度。缺失不记零，在满足要求后按有效期间的原权重归一。</p>'
    history=sorted(r['history'],key=lambda p:(p['year'],p['quarter'] or 5),reverse=True)
    performance+=table(['期间','原始等级','名称','标准化分','状态'],[[h(str(p['year'])+(' Q'+str(p['quarter']) if p['period']=='季度' else '年度')),h(p['grade']),h(p.get('label','')),f(p['score']),'已确认' if p['confirmed'] else '待确认'] for p in history])
    body+=detail('绩效测算与历史',performance)
    potential='<p>上级观察建议 '+f(r['proposed'])+'分，校准确认 '+f(r['potential'])+'分。</p>'
    potential+=table(['观察项','上级评分 /10'],[[h(q['name']),f(r['potentialEvidence'].get(q['id'],{}).get('score'))] for q in c['potentialQuestions']])
    potential+='<p>目标方向：'+h(r['calibration'].get('direction','待确认'))+'</p><p>校准依据：'+h(r['calibration'].get('evidence','待确认'))+'</p>'
    body+=detail('潜力观察与校准',potential)
    if r['disagreements']:
        body+=detail('自评与他评差异',table(['能力项','自评','他评'],[[h(q['name']),f(q['self']),f(q['other'])] for q in r['disagreements']])+'<p class="source-note">结合观察场景与任务难度核对差异。</p>',f"{len(r['disagreements'])}项需关注")
    facts=[('学历',e.get('degree')),('学位',e.get('educationDegree')),('专业',e.get('major')),('年龄',str(e['age'])+'岁' if e.get('age') is not None else ''),('年龄基准日',e.get('ageDate')),('入职日期',e.get('hireDate')),('司龄',str(r['tenure'])+'年' if r['tenure'] is not None else ''),('技术方向',e.get('direction')),('发展意愿',e.get('willing'))]
    body+=detail('员工资料','<dl class="report-facts">'+''.join('<div><dt>'+h(k)+'</dt><dd>'+h(v or '—')+'</dd></div>' for k,v in facts)+'</dl>')
    legacy=[]
    for q in r['questions']:
        notes=[v for v in q['evidence'] if v.get('evidence')]
        if notes:legacy.append('<h3>'+h(q['name'])+'</h3>'+''.join('<p><b>'+h(v['relation'])+'</b> '+h(v['evidence'])+'</p>' for v in notes))
    if legacy:body+=detail('历史补充材料',''.join(legacy))
    weights='、'.join(k+weight_percent(v) for k,v in r['roleWeights'].items())
    body+=report_method(c,round,'<p>本轮评价类别权重：'+h(weights)+'。</p>')
    return shell(e['name']+'个人盘点',body,demo)


def member_dialog(round,title,reports,id,pending=False):
    rows=[]
    for r in reports:
        e=r['employee'];rows.append([person_name_link(round,e),h(e['id']),h(e['dept']),h(e.get('job') or r['profile']['name']),f(r['score']),f(r['performance']),f(r['potential']),h('；'.join(r['pending'])) if pending else '<a target="_blank" href="'+h(person_link(round,e['id']))+'">查看报告</a>'])
    return '<dialog class="box-members" id="box-'+h(id)+'"><div class="dialog-heading"><h2>'+h(title)+' <small>'+str(len(rows))+'人</small></h2><button class="secondary" data-box-close>关闭</button></div><label class="member-search"><input type="search" data-member-search placeholder="搜索姓名 / 工号" aria-label="搜索员工"></label>'+table(['姓名','工号','部门','岗位','能力','综合绩效','潜力','待补充' if pending else '详情'],rows)+'</dialog>'

def organization_panel(c,reports,scope_id=''):
    stats=organization.statistics(c,reports);visible=[s for s in stats if s['count']>0]
    if scope_id:
        ids=organization.descendants(organization.nodes_for(c),scope_id)
        visible=[s for s in visible if s['node']['id'] in ids]
    if not visible:return panel('组织梯队','<p class="source-note">暂无组织资料。</p>')
    roots=[s for s in visible if not s['node']['parent']];departments=[s for s in visible if s['node']['kind']=='部门']
    overview=roots+departments if len(departments)>1 else visible
    body='<p class="chart-caption">'+('点击部门查看下属团队。' if len(departments)>1 else '显示当前组织及下属团队。')+'</p><div class="organization-scroll">'+charts.organization_tree(overview,interactive=len(departments)>1)+'</div>'
    if len(departments)>1:
        nodes=organization.nodes_for(c)
        for dept in departments:
            ids=organization.descendants(nodes,dept['node']['id']);branch=[s for s in visible if s['node']['id'] in ids]
            body+='<dialog class="organization-dialog" id="org-'+h(dept['node']['id'])+'"><div class="dialog-heading"><h2>'+h(dept['node']['name'])+'</h2><button class="secondary" data-box-close>关闭</button></div><div class="organization-scroll">'+charts.organization_tree(branch)+'</div></dialog>'
    return panel('组织梯队',body,'organization-panel')

def team_html(round,responses,department='全部部门',demo=False):
    t=team(round,responses,department);c=round['snapshot'];total=len(t['reports']);name=round.get('organizationScope',{}).get('name',round.get('reportScopeLabel','全部组织' if department=='全部部门' else department))
    body=title('团队诊断',name,round['name'])
    body+=metrics([('在岗 / 纳入盘点',f"{len(t['employees'])} / {total}",'当前组织范围'),('能力评价完成',str(t['completed'])+'人','计划评价已回收'),('九宫格已落位',str(t['placed'])+'人',str(total-t['placed'])+'人待补充'),('立即可任覆盖',percent(t['readyRoles'],t['keyRoles']),f"{t['readyRoles']}/{t['keyRoles']} 个关键岗位")])
    grid='<section class="panel nine-box-panel" data-ninebox-mode="count"><div class="nine-box-header"><h2>人才九宫格</h2><div class="nine-box-switch" role="group" aria-label="九宫格显示方式"><button type="button" data-ninebox-view="count" aria-pressed="true">人数</button><button type="button" data-ninebox-view="percentage" aria-pressed="false">占比</button></div></div><div data-ninebox-panel="count">'+charts.nine_box(boxes=t['boxes'],total=total)+'</div><div data-ninebox-panel="percentage" hidden>'+charts.nine_box(boxes=t['boxes'],mode='percentage',total=total)+'</div>'
    grid+='<p class="chart-caption">占比以纳入盘点的 '+str(total)+' 人为分母。<button class="text-button" data-box-open="pending">待落位 '+str(total-t['placed'])+' 人</button></p></section>'
    dialogs=''
    for y in [2,1,0]:
        for x in range(3):
            ids={e['id'] for e in t['boxes'][y][x]};dialogs+=member_dialog(round,charts.BOXES[y][x],[r for r in t['reports'] if r['employee']['id'] in ids],f'{y}-{x}')
    dialogs+=member_dialog(round,'待落位员工',[r for r in t['reports'] if not r['box']],'pending',True)
    bench='<div class="bench-numbers">'+''.join('<div><strong>'+str(value)+'</strong><span>'+h(label)+'</span></div>' for label,value in [('关键岗位',t['keyRoles']),('立即可任',t['readyRoles']),('两年内可任',t['nearRoles'])])+'</div><p class="chart-caption">两年内可任包含立即可任。</p>'
    focus=table(['能力项','低于目标','适用人群'],[[h(g['name']),f"{g['count']}/{g['denominator']}人",h(g['profile'])] for g in t['gaps'][:3]]) if t['gaps'] else '<p class="source-note">当前暂无明确的集中能力差距。</p>'
    body+='<div class="report-overview">'+grid+'<div class="report-side">'+panel('人才梯队',bench)+panel('发展关注',focus)+'</div></div>'+dialogs
    scope_id=round.get('organizationScope',{}).get('id','')
    if not scope_id and department!='全部部门':scope_id=next((n['id'] for n in organization.nodes_for(c) if n['kind']=='部门' and n['dept']==department),'')
    scoped={**c,'employees':t['employees'],'successions':t['successions']};body+=organization_panel(scoped,t['reports'],scope_id)
    diagnoses=''
    for d in t['diagnostics']:
        diagnoses+='<article><div><h3>'+h(d['title'])+'</h3><p>'+h(d['fact'])+'</p></div><p class="diagnosis-action">'+h(d['action'])+'</p><details><summary>分析说明</summary><p>'+h(d['hypothesis'])+'</p></details></article>'
    body+=panel('组织建议','<div class="diagnosis-list">'+diagnoses+'</div>')
    gaps=table(['人员类型','能力项','低于目标人数','完整评价人数','目标行为'],[[h(g['profile']),h(g['name']),str(g['count']),str(g['denominator']),h(g['goal'])] for g in t['gaps']])
    body+=detail('能力差距明细',gaps)
    structures='<div class="structure-grid">'+''.join('<div><h3>'+h(label)+'</h3>'+charts.bars(t['groups'][key],label)+'</div>' for key,label in [('board','业务板块'),('role','管理角色'),('grade','职级'),('degree','学历')])+'</div>'
    body+=detail('人员结构',structures)
    trends='<div class="structure-grid"><div><h3>年度绩效</h3>'+charts.trend(t['annualSeries'],'年度绩效均分')+'</div><div><h3>近一年季度绩效</h3>'+charts.trend(t['quarterSeries'][-4:],'最近四季度绩效')+'</div></div><p class="source-note">各期间有效人数可能不同；综合绩效按年度、季度的配置权重合成。</p>'
    body+=detail('绩效趋势',trends)
    candidates={e['id']:e for e in c.get('successionPeople',c['employees'])}
    def candidate_name(id):return '范围外候选人' if id in c.get('redactedCandidateIds',[]) else candidates.get(id,{}).get('name',id or '待补充')
    succession=table(['关键岗位','候选人','准备度','意愿','状态','差距与培养行动'],[[h(s['roleName']),h(candidate_name(s['candidateId'])),h(s['readiness']),h(s['willing']),'已确认' if s['confirmed'] else '待确认',h(s['gap']+' '+s['action'])] for s in t['successions']])
    if t['conflicts']:succession+='<div class="notice">'+''.join('<p>'+h(candidate_name(id))+' 同时覆盖 '+h('、'.join(roles))+'。</p>' for id,roles in t['conflicts'].items())+'</div>'
    body+=detail('继任名单与准备度',succession,f"{t['keyRoles']}个关键岗位")
    known={e['id']:e for e in c['employees']};quality=table(['评价关系','计划','已提交','回收率'],[[h(role),v['planned'],v['done'],percent(v['done'],v['planned'])] for role,v in t['roleStats'].items()])
    quality+=table(['评价人','任务数'],[[h(known[id]['name']) if id in known else '范围外评价人',count] for id,count in sorted(t['raterLoad'].items(),key=lambda v:-v[1])])
    quality+='<h3>管理幅度</h3>'+table(['直属负责人','本组织内直属汇报人数'],[[h(known[id]['name']) if id in known else '范围外负责人',count] for id,count in sorted(t['managerSpan'].items(),key=lambda v:-v[1])])
    body+=detail('评价进度与任务分配',quality)
    roster=table(['姓名','工号','岗位','能力','综合绩效','潜力','九宫格','详情'],[[person_name_link(round,r['employee']),h(r['employee']['id']),h(r['employee'].get('job') or r['profile']['name']),f(r['score']),f(r['performance']),f(r['potential']),h(r['box']['name'] if r['box'] else '待落位'),'<a href="'+h(person_link(round,r['employee']['id']))+'" target="_blank">查看报告</a>'] for r in t['reports']])
    body+=detail('完整员工清单','<label class="member-search"><input type="search" data-member-search placeholder="搜索姓名 / 工号" aria-label="搜索员工"></label>'+roster,str(total)+'人')
    body+=report_method(c,round,'<p>在岗人数不含离职人员。组织人数按一个员工一个主归属统计，上层包含下属团队。未明确团队的空缺岗位计在部门层级。高潜使用已确认潜力的高档分界。继任覆盖单独采用关键岗位的准备度、意愿和确认记录。</p>')
    return shell(name+'团队诊断',body,demo)


def save_report(round,name,html,base_url='http://127.0.0.1:8765'):
    safe=lambda value:re.sub(r'[^\w\u4e00-\u9fff.-]','_',str(value))[:80]
    folder=data.EXPORT/safe(round['name']);folder.mkdir(exist_ok=True)
    # 离线打开时，个人报告及工作台链接仍能回到运行中的服务。
    html=html.replace('<head>','<head><base href="'+h(base_url.rstrip('/')+'/')+'">',1)
    dest=folder/(safe(name)+'.html')
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=folder,prefix='.',suffix='.tmp',delete=False) as output:output.write(html);temp=output.name
    Path(temp).replace(dest);return dest
