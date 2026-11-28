"""CSV是配置与录入数据的唯一来源；SQLite只保存轮次快照、提交、会话与校准历史。"""
import csv, hashlib, io, json, math, os, sqlite3
from contextlib import contextmanager
from datetime import date,datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / '系统配置'
INPUT = ROOT / '数据文件'
RUNTIME = ROOT / '运行数据'
EXPORT = ROOT / '报告导出'
ROLES = ['直接上级', '平级', '本人', '下级']
TABLES = {
 '组织结构.csv':['组织单元ID','组织名称','上级组织ID','组织类型','部门名称','负责人工号','排序'],
 '员工档案.csv':['员工编号','姓名','部门编号','部门名称','人员类型','岗位名称','管理角色','业务板块','岗位职级','直属上级编号','技术方向','技术路线或专业领域','年龄（岁）','年龄基准日','入职日期','司龄（年）','现岗位任职日期','岗龄（年）','最高学历','最高学位','专业','相关工作经验（年）','专业资格或认证','是否关键岗位','直接下属人数','发展意愿','工作地点','在职状态','数据更新日期','数据来源或维护人','备注','组织单元ID'],
 '绩效记录.csv':['员工编号','周期类型','年度','季度','绩效制度版本','原始等级','标准化分','确认状态'],
 '评价关系.csv':['被评价人工号','评价人工号','评价关系','配置说明'],
 '继任梯队.csv':['关键岗位ID','关键岗位名称','部门','现任人工号','候选人工号','准备度','候选人意愿','准备度依据','关键差距','培养行动','负责人','检查日期','确认状态'],
}
def utcnow(): return datetime.now(timezone.utc).isoformat()
def rows(file):
    with open(file, encoding='utf-8-sig',newline='') as f:
        raw=list(csv.reader(f))
    fields={'员工编号','组织单元ID','能力ID','岗位档案ID','能力模型ID','模型ID','参数名','等级代码','来源编号','被评价人工号','评价人工号','关键岗位ID','评价单ID'}
    ix=next((n for n,r in enumerate(raw) if any(v.strip() in fields for v in r)),None)
    if ix is None: raise ValueError(f'{Path(file).name}：无法识别表头')
    header=[v.strip() for v in raw[ix]]
    if len(header)!=len(set(header)):raise ValueError(f'{Path(file).name}：表头重复')
    return [{k:(r[n] if n<len(r) else '').strip() for n,k in enumerate(header)} for r in raw[ix+1:] if any(v.strip() for v in r)]
def num(value, default=None):
    if value in ('',None): return default
    try: n=float(value)
    except (ValueError,TypeError): raise ValueError(f'非数字：{value}')
    if not math.isfinite(n): raise ValueError('数值须为有限数字')
    return n
def required_num(value,label):
    try:n=num(value)
    except ValueError:raise ValueError(label+'请填写有效数字') from None
    if n is None:raise ValueError(label+'不能为空')
    return n
def integer(value,label,minimum=None,maximum=None):
    try:n=num(value)
    except ValueError:raise ValueError(label+'请填写整数') from None
    if n is None or n!=int(n):raise ValueError(label+'请填写整数')
    if minimum is not None and n<minimum or maximum is not None and n>maximum:raise ValueError(label+'超出允许范围')
    return int(n)
def rating_level(score,defaults):
    if score=='NA':return '未观察'
    if isinstance(score,(int,float)) and not isinstance(score,bool) and math.isfinite(score) and score==int(score) and defaults['ratingMin']<=score<=defaults['ratingMax']:
        return '低' if score<defaults['levelCuts'][0] else '中' if score<defaults['levelCuts'][1] else '高'
    return None
def validate_rating(value,defaults,submit=False,label='该能力'):
    if not isinstance(value,dict):raise ValueError(label+'评分格式无效')
    score=value.get('score');level=value.get('level','');evidence=value.get('evidence','');evidence=evidence.strip()[:3000] if isinstance(evidence,str) else ''
    if level not in ['','低','中','高']:raise ValueError(label+'行为等级无效')
    if score in ('',None):
        if submit:raise ValueError(label+'请选择具体分数')
        return dict(level='',score=None,evidence=evidence)
    expected=rating_level(score,defaults)
    if expected in (None,'未观察'):raise ValueError(label+'请选择有效范围内的整数分数')
    if level and level!=expected:raise ValueError(label+'等级与分数不匹配：'+str(score)+'对应'+expected+'等级')
    return dict(level=expected,score=score,evidence=evidence)
def initialize():
    for p in [INPUT,RUNTIME,EXPORT]:p.mkdir(exist_ok=True)
    try:os.chmod(RUNTIME,0o700)
    except OSError:pass
    for name,header in TABLES.items():
        p=INPUT/name
        if not p.exists():
            with p.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerow(header)
    with connect() as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS rounds(id TEXT PRIMARY KEY,json TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS invites(token TEXT PRIMARY KEY,round_id TEXT NOT NULL,rater_id TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS responses(id TEXT PRIMARY KEY,round_id TEXT NOT NULL,target_id TEXT NOT NULL,rater_id TEXT NOT NULL,status TEXT NOT NULL,json TEXT NOT NULL,updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,token TEXT NOT NULL,expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,at TEXT NOT NULL,action TEXT NOT NULL,json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attempts(token TEXT PRIMARY KEY,count INTEGER NOT NULL,until REAL NOT NULL);
CREATE INDEX IF NOT EXISTS response_round ON responses(round_id);
CREATE INDEX IF NOT EXISTS invites_round ON invites(round_id);''')
@contextmanager
def connect():
    db=sqlite3.connect(RUNTIME/'talent.sqlite3',timeout=20);db.row_factory=sqlite3.Row
    db.execute('PRAGMA journal_mode=WAL')
    try:
        with db:yield db
    finally:db.close()
def audit(db,action,value):db.execute('INSERT INTO audit(at,action,json) VALUES(?,?,?)',(utcnow(),action,json.dumps(value,ensure_ascii=False)))
def unique(records,key,label):
    ids=[key(r) for r in records]
    if any(not v for v in ids) or len(ids)!=len(set(ids)): raise ValueError(label+'：唯一键重复或缺失')
def configuration():
    parameters=rows(CONFIG/'05_评分参数.csv');unique(parameters,lambda r:r['参数名'],'评分参数')
    p={r['参数名']:r['数值'] for r in parameters}
    def param(k):
        if k not in p:raise ValueError('CSV缺少参数：'+k)
        return required_num(p[k],'评分参数 '+k+'：')
    defaults={k:param(k) for k in ['perfYear','minRaters','maxRaters','disagreementThreshold','ratingMin','ratingMax','targetScore','observationMonths','minGroupSize','performanceAnnualWeight','performanceQuarterWeight','minAnnualPeriods','minQuarterPeriods']}
    defaults['asOfDate']=p['asOfDate']
    defaults['annualPeriodWeights']=[param('annualPeriodWeights.'+str(i)) for i in range(3)]
    defaults['quarterPeriodWeights']=[param('quarterPeriodWeights.'+str(i)) for i in range(4)]
    defaults['roleWeights']={r:param('roleWeight.'+r)/100 for r in ROLES}
    for key in ['performanceCuts','potentialCuts','capabilityCuts','levelCuts']:defaults[key]=[param(key+'.0'),param(key+'.1')]
    items=[]
    for r in rows(CONFIG/'01_能力模型.csv'):
        items.append(dict(id=r['能力ID'],model=r['模型ID'],scope='共性',profile='',seq=integer(r['序号'],r['能力ID']+'序号',1),dimension=r['能力维度'],term=r['能力词条'],name=r['能力项'],definition=r['定义'],low=r['低'],mid=r['中'],high=r['高'],evidence=r['证据'],source=r['来源']))
    profiles=[dict(id=r['能力模型ID'],name=r['人员类型'],model=r['能力模型ID'],target=required_num(r['目标分（10分制）'],r['人员类型']+'目标分：'),version=r['版本'],status=r.get('校准状态','待企业确认'),weightBasis=r.get('权重依据','初始建议，待确认'),scope=r['适用岗位'],common=r['共性职责'],aliases=r.get('兼容旧岗位编码','').split(';'),weights={}) for r in rows(CONFIG/'02_模型配置.csv')]
    unique(profiles,lambda r:r['id'],'岗位配置');unique(items,lambda r:r['id'],'能力模型')
    pm={p['id']:p for p in profiles};weights=rows(CONFIG/'03_能力项权重.csv');unique(weights,lambda r:r['模型ID']+'|'+r['能力ID'],'模型权重')
    for r in weights:
        if r['模型ID'] not in pm:raise ValueError('权重模型不存在：'+r['模型ID'])
        pm[r['模型ID']]['weights'][r['能力ID']]=required_num(r['权重（%）'],r['能力ID']+'权重：')/100
    potential=[dict(id=r['能力ID'],name=r['能力项'],definition=r['定义'],low=r['低'],mid=r['中'],high=r['高'],weight=required_num(r['权重（%）'],r['能力ID']+'潜力观察权重：')/100) for r in rows(CONFIG/'04_潜力模型.csv')]
    mapping=[dict(grade=r['等级代码'],label=r['等级名称'],score=num(r['标准化分']),confirmed=r['已确认']=='是') for r in rows(CONFIG/'06_绩效等级.csv')]
    unique(mapping,lambda m:m['grade'],'绩效映射');unique(potential,lambda q:q['id'],'潜力模型')
    cfg=dict(version=p.get('modelVersion','未命名'),modelScheme='four_common',defaults=defaults,items=items,profiles=profiles,potentialQuestions=potential,performanceMap=mapping,sources=rows(CONFIG/'07_研究依据.csv'))
    validate_model(cfg)
    cfg['fingerprint']=hashlib.sha256(json.dumps(cfg,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:16]
    return cfg
def questions(c,e):
    profile=next((p for p in c['profiles'] if p['id']==e['profile']),None)
    if not profile:raise ValueError('岗位不存在：'+e['profile'])
    applicable=[q for q in c['items'] if q['model']==profile['model']] if c.get('modelScheme')=='four_common' else [q for q in c['items'] if (q['scope']=='基础' and q['model']==profile['model']) or (q['scope']=='岗位' and q['profile']==profile['id'])]
    return [{**q,'weight':profile['weights'].get(q['id'],0)} for q in applicable]
def validate_model(c):
    d=c['defaults']
    try:
        baseline=date.fromisoformat(d['asOfDate'])
        if d['asOfDate']!=baseline.isoformat():raise ValueError()
    except (ValueError,TypeError):raise ValueError('基准日请按YYYY-MM-DD填写有效日期') from None
    if {p['id'] for p in c['profiles']}!={'MGR','FRONT','MIDDLE','BACK'} or len(c['profiles'])!=4:raise ValueError('能力模型须为基层干部、前台、中台、后台四套')
    if any(q['model'] not in {'MGR','FRONT','MIDDLE','BACK'} for q in c['items']):raise ValueError('能力项引用了未知模型')
    unique(c['items'],lambda q:q['model']+'|'+str(q['seq']),'模型内能力序号')
    if any(not q['dimension'] or not q['term'] for q in c['items']):raise ValueError('能力维度和能力词条不能为空')
    if min(d['performanceAnnualWeight'],d['performanceQuarterWeight'])<=0 or abs(d['performanceAnnualWeight']+d['performanceQuarterWeight']-100)>1e-6:raise ValueError('年度与季度绩效权重须为正数并合计100%')
    for key in ['annualPeriodWeights','quarterPeriodWeights']:
        if any(w<0 for w in d[key]) or abs(sum(d[key])-100)>1e-6:raise ValueError(key+'应为非负权重并合计100%')
    if d['minAnnualPeriods'] not in (1,2,3) or d['minQuarterPeriods'] not in (1,2,3,4):raise ValueError('绩效最少有效期间数不合法')
    if sum(w>0 for w in d['annualPeriodWeights'])<d['minAnnualPeriods'] or sum(w>0 for w in d['quarterPeriodWeights'])<d['minQuarterPeriods']:raise ValueError('正权重期间数不足以满足最低有效绩效记录要求')
    if not (2<=d['minRaters']<=d['maxRaters']<=20) or int(d['minRaters'])!=d['minRaters'] or int(d['maxRaters'])!=d['maxRaters']:raise ValueError('评价人数上下限不合法')
    if not 0<=d['ratingMin']<d['levelCuts'][0]<d['levelCuts'][1]<=d['ratingMax']:raise ValueError('评分范围与三级分界不合法')
    if any(v!=int(v) for v in [d['ratingMin'],d['ratingMax'],*d['levelCuts']]):raise ValueError('评分范围和等级分界须为整数')
    if not d['ratingMin']<=d['targetScore']<=d['ratingMax'] or d['disagreementThreshold']<=0 or d['observationMonths']<=0 or d['minGroupSize']<1:raise ValueError('目标或观察参数不合法')
    if int(d['perfYear'])!=d['perfYear'] or not 1900<=d['perfYear']<baseline.year:raise ValueError('年度绩效截至年须为基准日之前已结束的完整年度')
    if any(v!=int(v) for v in [d['observationMonths'],d['minGroupSize']]):raise ValueError('观察月数和最小样本人数须为整数')
    for key in ['performanceCuts','potentialCuts','capabilityCuts']:
        a,b=d[key]
        if not 0<a<b<=100:raise ValueError(key+'：须0<低中分界<中高分界≤100')
    if any(w<0 for w in d['roleWeights'].values()) or abs(sum(d['roleWeights'].values())-1)>1e-6:raise ValueError('评价类别权重须为非负数并合计100%')
    if not c['potentialQuestions'] or any(q['weight']<0 for q in c['potentialQuestions']) or abs(sum(q['weight'] for q in c['potentialQuestions'])-1)>1e-6:raise ValueError('潜力模型权重须合计100%')
    for q in c['items']+c['potentialQuestions']:
        if any(not q[k] for k in ['id','name','definition','low','mid','high']):raise ValueError('能力定义或行为锚点缺失：'+q['id'])
    for p in c['profiles']:
        qq=questions(c,{'profile':p['id']});ids={q['id'] for q in qq}
        if set(p['weights'])!=ids:raise ValueError(p['name']+'：权重必须逐项覆盖所有适用能力，不得缺项或多项')
        if not qq or any(q['weight']<0 for q in qq) or abs(sum(q['weight'] for q in qq)-1)>1e-6:raise ValueError(p['name']+'：能力权重须为非负数并合计100%')
        if not d['ratingMin']<=p['target']<=d['ratingMax']:raise ValueError(p['name']+'：目标分超出评分范围')
    if any(m['score'] is None or not 0<=m['score']<=100 for m in c['performanceMap']):raise ValueError('绩效映射应为0-100')
def dataset(input_dir=None):
    folder=Path(input_dir) if input_dir is not None else INPUT
    c=configuration();employees=[]
    for r in rows(folder/'员工档案.csv'):
        key=r.get('人员类型') or r.get('能力模型ID') or r.get('岗位档案ID') or ''
        profile=next((p['id'] for p in c['profiles'] if key in [p['id'],p['name'],*p.get('aliases',[])]),None)
        if not profile and not key:profile='MGR' if r.get('管理角色')=='一线管理者' else {'前台':'FRONT','中台':'MIDDLE','后台':'BACK'}.get(r.get('业务板块'))
        if not profile:raise ValueError(r['员工编号']+'：请选择四类人员类型之一')
        employees.append(dict(id=r['员工编号'],name=r['姓名'],dept=r['部门名称'],deptId=r.get('部门编号',''),profile=profile,job=r.get('岗位名称',''),role=r.get('管理角色',''),board=r.get('业务板块',''),grade=r.get('岗位职级',''),direction=r.get('技术方向',''),specialty=r.get('技术路线或专业领域',''),degree=r.get('最高学历',''),educationDegree=r.get('最高学位',''),major=r.get('专业',''),age=num(r.get('年龄（岁）')),ageDate=r.get('年龄基准日',''),hireDate=r.get('入职日期',''),tenureInput=num(r.get('司龄（年）') or r.get('司龄（年，计算）')),jobStartDate=r.get('现岗位任职日期',''),jobTenure=num(r.get('岗龄（年）') or r.get('岗龄（年，计算）')),experience=num(r.get('相关工作经验（年）')),certifications=r.get('专业资格或认证',''),managerId=r.get('直属上级编号',''),critical=r.get('是否关键岗位',''),directReports=num(r.get('直接下属人数')),willing=r.get('发展意愿',''),location=r.get('工作地点',''),status=r.get('在职状态','在职'),updatedAt=r.get('数据更新日期',''),source=r.get('数据来源或维护人',''),note=r.get('备注','')))
    for e,r in zip(employees,rows(folder/'员工档案.csv')):e['orgId']=r.get('组织单元ID','')
    from organization import load as load_organization
    organization=load_organization(folder/'组织结构.csv',employees,rows)
    unique(employees,lambda e:e['id'],'员工档案');em={e['id']:e for e in employees}
    for e in employees:
        if not e['name'] or not e['dept']:raise ValueError(e['id']+'：姓名与部门必填')
        questions(c,e)
        p=next(p for p in c['profiles'] if p['id']==e['profile'])
        expected='一线管理者' if p['model']=='MGR' else '一线员工'
        if e['role'] and e['role']!=expected:raise ValueError(e['id']+'：管理角色与岗位档案不一致')
        e['role']=expected
        if not e['board']:e['board']={'FRONT':'前台','MIDDLE':'中台','BACK':'后台'}.get(p['model'],'未维护')
    mapping={m['grade']:m for m in c['performanceMap']};performance=[]
    for r in rows(folder/'绩效记录.csv'):
        score=num(r.get('标准化分',r.get('标准化分（计算）','')));m=mapping.get(r['原始等级']);confirmed=r['确认状态']=='已确认'
        if score is None and m and m['confirmed']:score=m['score']
        if score is not None and not 0<=score<=100:raise ValueError('绩效标准化分应为0-100')
        p=dict(employeeId=r['员工编号'],period=r['周期类型'],year=integer(r['年度'],r['员工编号']+'绩效年度',1900,2200),quarter=integer(r['季度'],r['员工编号']+'绩效季度',1,4) if r.get('季度') else None,scheme=r.get('绩效制度版本',''),grade=r['原始等级'],label=m['label'] if m else '',score=score,confirmed=confirmed and score is not None)
        if p['employeeId'] not in em or p['period'] not in ['年度','季度'] or (p['period']=='季度' and p['quarter'] not in [1,2,3,4]) or (p['period']=='年度' and p['quarter'] is not None):raise ValueError('绩效员工或期间无效')
        performance.append(p)
    unique(performance,lambda p:f"{p['employeeId']}|{p['period']}|{p['year']}|{p['quarter']}",'绩效期间')
    assignments=[dict(targetId=r['被评价人工号'],raterId=r['评价人工号'],relation=r['评价关系'],note=r.get('配置说明','')) for r in rows(folder/'评价关系.csv')]
    unique(assignments,lambda a:a['targetId']+'|'+a['raterId'],'评价关系')
    for a in assignments:
        if a['targetId'] not in em or a['raterId'] not in em or a['relation'] not in ROLES:raise ValueError('评价关系引用了无效员工或类别')
        if (a['targetId']==a['raterId']) != (a['relation']=='本人'):raise ValueError('本人评价的工号必须一致')
        manager=em[a['targetId']]['managerId']
        if a['relation']=='直接上级' and manager and manager!=a['raterId']:raise ValueError('直接上级与档案不一致：'+a['targetId'])
    successions=[dict(keyRoleId=r['关键岗位ID'],roleName=r['关键岗位名称'],dept=r['部门'],incumbentId=r['现任人工号'],candidateId=r['候选人工号'],readiness=r['准备度'],willing=r['候选人意愿'],evidence=r.get('准备度依据',''),gap=r.get('关键差距',''),action=r.get('培养行动',''),owner=r.get('负责人',''),checkDate=r.get('检查日期',''),confirmed=r['确认状态']=='已确认') for r in rows(folder/'继任梯队.csv')]
    for s in successions:
        if not s['keyRoleId'] or not s['roleName'] or not s['dept']:raise ValueError('关键岗位编号、名称与部门必填')
        if s['candidateId'] and s['candidateId'] not in em:raise ValueError('继任候选人不存在：'+s['candidateId'])
        if s['readiness'] not in ['','立即可任','1—2年','1-2年','2—3年','2-3年','待验证']:raise ValueError('继任准备度不合法')
    return {**c,'employees':employees,'performance':performance,'assignments':assignments,'successions':successions,'organization':organization}
def validate_launch(c):
    if not c['assignments']:raise ValueError('请先填写评价关系CSV')
    for id in {a['targetId'] for a in c['assignments']}:
        a=[a for a in c['assignments'] if a['targetId']==id]
        if not c['defaults']['minRaters']<=len(a)<=c['defaults']['maxRaters']:raise ValueError(id+'：评价人数不在配置范围内')
        if sum(x['relation']=='本人' for x in a)!=1 or sum(x['relation']=='直接上级' for x in a)!=1:raise ValueError(id+'：须配置本人及1名直接上级')
        if sum(c['defaults']['roleWeights'][r] for r in {x['relation'] for x in a})<=0:raise ValueError(id+'：有效评价类别权重为0')
        ids={x['raterId'] for x in a}
        if any(e['status']=='离职' for e in c['employees'] if e['id'] in ids|{id}):raise ValueError(id+'：本轮含离职人员，请核实配置')
