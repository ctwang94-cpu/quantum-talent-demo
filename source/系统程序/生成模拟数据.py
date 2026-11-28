"""生成并载入500人合成测算。修改模拟CSV后用 --load 重算；不写正式员工文件。"""
import argparse,csv,hashlib,json,random,secrets,shutil,uuid
from collections import Counter,defaultdict
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import data
from analysis import individual,team,displayed_tenure

FOLDER=data.ROOT/'模拟数据_500人'
SCORE_HEADER=['评价单ID','被评价人工号','评价人工号','评价关系','题目类型','能力ID','行为等级','评分','行为事例','提交状态']
CAL_HEADER=['员工编号','目标发展方向','潜力分','校准依据','确认状态']
def write_csv(path,headers,records):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=headers,extrasaction='ignore');w.writeheader();w.writerows(records)
def months_ago(d,months):
    y,m=divmod(d.year*12+d.month-1-months,12);return date(y,m+1,min(d.day,28))
def generate(seed=20261128):
    if (FOLDER/'评价回传.csv').exists() and (FOLDER/'潜力校准.csv').exists():return
    FOLDER.mkdir(exist_ok=True);rng=random.Random(seed);c=data.configuration();baseline=date.fromisoformat(c['defaults']['asOfDate'])
    specs=[('解决方案部','FRONT','前台',60,8,['解决方案顾问','售前工程师','行业方案专员']),('销售部','FRONT','前台',55,8,['客户经理','行业销售','商务拓展']),('交付实施部','FRONT','前台',60,8,['交付工程师','实施工程师','客户服务专员']),('量子研究部','MIDDLE','中台',70,15,['量子研究员','算法研究员','实验研究员']),('技术研发部','MIDDLE','中台',90,15,['研发工程师','控制工程师','软件工程师','测试工程师']),('产品与产研部','MIDDLE','中台',40,15,['产品经理','产品工程师','技术产品专员']),('人力资源部','BACK','后台',12,1,['人力资源专员','招聘专员','人才发展专员']),('财务部','BACK','后台',14,1,['会计','财务分析专员','项目财务专员']),('行政部','BACK','后台',12,1,['行政专员','资产管理专员','采购协调专员']),('法务部','BACK','后台',12,2,['法务专员','知识产权专员'])]
    employees=[];latent={};departments={};type_names={p['id']:p['name'] for p in c['profiles']};surnames=list('王李张刘陈杨黄赵吴周徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾萧田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤');given=['清越','知远','星澄','明哲','语宁','承宇','予安','景行','若衡','启明','思源','嘉禾','书宁','沐阳','亦辰','言溪','修远','泽川','安然','锦程','奕文','云舒','澄心','以恒','怀瑾','子谦','映辰','庭轩','昭宁','念初']
    def person(dept,model,board,job,manager='',head=False):
        n=len(employees)+1;id=f'SIM{n:04d}';degree=rng.choices(['本科','硕士研究生','博士研究生'],[20,45,35] if model=='MIDDLE' else [50,40,10] if model=='MGR' else [75,22,3])[0]
        age=rng.randint(max(28 if model=='MGR' else 22,{'本科':22,'硕士研究生':24,'博士研究生':27}[degree]),55 if model=='MGR' else 50)
        service=rng.randint(2,min(115,(age-21)*12));hire=months_ago(baseline,service);job_months=rng.randint(1,min(service,60));job_start=months_ago(baseline,job_months)
        name=surnames[(n-1)%len(surnames)]+given[((n-1)//len(surnames)+(n-1)%len(given))%len(given)]+f'（模拟{n:03d}）'
        direction=rng.choice(['量子计算','量子通信','量子传感']) if board!='后台' else '通用职能支撑'
        majors=['物理学','光学工程','电子信息','计算机科学与技术','自动化','材料科学'] if model=='MIDDLE' else ['电子信息','计算机科学与技术','市场营销','工商管理'] if model=='FRONT' else ['人力资源管理','会计学','财务管理','法学','行政管理'] if model=='BACK' else ['物理学','电子信息','计算机科学与技术','工商管理']
        record=dict(zip(data.TABLES['员工档案.csv'],['']*len(data.TABLES['员工档案.csv'])))
        record.update({'员工编号':id,'姓名':name,'部门编号':'D00' if dept=='总经办' else 'D'+str(list(departments).index(dept)+1).zfill(2),'部门名称':dept,'人员类型':type_names[model],'岗位名称':job,'管理角色':'一线管理者' if model=='MGR' else '一线员工','业务板块':board,'岗位职级':rng.choice(['M1','M2']) if model=='MGR' else rng.choice(['P1','P2','P3','P4']),'直属上级编号':manager,'技术方向':direction,'技术路线或专业领域':rng.choice(['量子算法与软件','测控与电子学','光电与系统集成','实验与测试']) if board!='后台' else dept,'年龄（岁）':age,'年龄基准日':baseline.isoformat(),'入职日期':hire.isoformat(),'司龄（年）':displayed_tenure({'hireDate':hire.isoformat()},baseline.isoformat()),'现岗位任职日期':job_start.isoformat(),'岗龄（年）':displayed_tenure({'hireDate':job_start.isoformat()},baseline.isoformat()),'最高学历':degree,'最高学位':{'本科':'学士','硕士研究生':'硕士','博士研究生':'博士'}[degree],'专业':rng.choice(majors),'相关工作经验（年）':rng.randint(max(1,service//12),max(2,age-21)),'专业资格或认证':rng.choice(['项目管理培训结业','专业技能内部认证','岗位任职资格认证','无']),'是否关键岗位':'是' if head or rng.random()<.10 else '否','发展意愿':rng.choice(['专业发展','管理发展','双通道','待沟通','暂不调整']),'工作地点':rng.choice(['合肥','北京','上海','杭州','深圳']),'在职状态':'试用' if service<4 else '在职','数据更新日期':baseline.isoformat(),'数据来源或维护人':'固定随机种子合成模拟','备注':'合成数据，非真实员工；仅用于系统测算。'})
        employees.append(record);latent[id]={'performance':max(35,min(97,rng.gauss(77,16))),'potential':max(25,min(98,rng.gauss(72,18))),'ability':max(3.5,min(9.4,rng.gauss(7.1,1.3))),'trend':rng.uniform(-5,5)};return record
    top=person('总经办','MGR','后台','公司负责人（仅作为评价人，不纳入基层模型测算）',head=True)
    top['备注']+=' 公司500人中此人仅担任上级评价人，其余499人纳入四类盘点。'
    for dept,model,board,count,managers,jobs in specs:
        departments[dept]={'model':model,'board':board,'staff':[],'managers':[]}
        for i in range(managers):
            leader=person(dept,'MGR',board,dept+'一线负责人' if i==0 else dept+f'第{i}组组长',top['员工编号'] if i==0 else departments[dept]['managers'][0]['员工编号'],head=i==0);departments[dept]['managers'].append(leader)
        for i in range(count):
            pool=departments[dept]['managers'][1:] or departments[dept]['managers'];manager=pool[i%len(pool)]
            departments[dept]['staff'].append(person(dept,model,board,jobs[i%len(jobs)],manager['员工编号']))
    assert len(employees)==500
    direct=defaultdict(list)
    for e in employees:
        if e['直属上级编号']:direct[e['直属上级编号']].append(e['员工编号'])
    for e in employees:e['直接下属人数']=len(direct[e['员工编号']])
    write_csv(FOLDER/'员工档案.csv',data.TABLES['员工档案.csv'],employees)
    em={e['员工编号']:e for e in employees};grade_scores={'A':100,'B+':85,'B':70,'C':50,'D':25}
    latest=baseline.year*4+(baseline.month-1)//3-1;periods=[('年度',int(c['defaults']['perfYear'])-2+i,None) for i in range(3)]+[('季度',i//4,i%4+1) for i in range(latest-3,latest+1)]
    perf=[]
    for e in employees:
        id=e['员工编号'];hire=date.fromisoformat(e['入职日期'])
        for ptype,year,q in periods:
            end=date(year,12,31) if q is None else date(year,q*3+1,1)-timedelta(days=1) if q<4 else date(year,12,31)
            valid=(end-hire).days>=(90 if q else 180);v=latent[id]['performance']+latent[id]['trend']*(year-2024)+rng.gauss(0,8)
            grade='A' if v>=94 else 'B+' if v>=82 else 'B' if v>=62 else 'C' if v>=42 else 'D'
            perf.append({'员工编号':id,'周期类型':ptype,'年度':year,'季度':q or '','绩效制度版本':'SIM-绩效-v1','原始等级':grade if valid else '','标准化分':grade_scores[grade] if valid else '','确认状态':'已确认' if valid else '不适用','备注':'合成绩效，标准化分仅作模拟' if valid else '未入职或观察期不足，未生成等级'})
    write_csv(FOLDER/'绩效记录.csv',data.TABLES['绩效记录.csv']+['备注'],perf)
    assignments=[]
    for e in employees[1:]:
        id=e['员工编号'];manager=e['直属上级编号'];group=departments[e['部门名称']];selected={id,manager};a=[(id,'本人'),(manager,'直接上级')]
        peers=[x['员工编号'] for x in employees[1:] if x['人员类型']==e['人员类型'] and x['员工编号'] not in selected and x['直属上级编号']!=id]
        local=[x for x in peers if em[x]['部门名称']==e['部门名称']];peer=rng.choice(local or peers);a.append((peer,'平级'));selected.add(peer)
        if e['人员类型']=='基层干部':
            subs=direct[id]
            if subs:
                sub=rng.choice(subs);a.append((sub,'下级'));selected.add(sub)
            candidates=[s for s in subs if s not in selected]
            if candidates and len(a)<5:a.append((rng.choice(candidates),'下级'))
            elif len(a)<5:a.append((rng.choice([p for p in peers if p not in selected]),'平级'))
        else:
            wanted=rng.choices([3,4,5],[50,35,15])[0]
            while len(a)<wanted:
                p=rng.choice([p for p in peers if p not in selected]);a.append((p,'平级'));selected.add(p)
        assignments.extend({'被评价人工号':id,'评价人工号':rater,'评价关系':role,'配置说明':'合成模拟关系；基层干部包含下级，所有对象含本人及直接上级。'} for rater,role in a)
    write_csv(FOLDER/'评价关系.csv',data.TABLES['评价关系.csv'],assignments)
    succession=[]
    key_people=[e for e in employees[1:] if e['是否关键岗位']=='是'][:30]
    for i,e in enumerate(key_people):
        candidates=[x for x in employees[1:] if x['员工编号']!=e['员工编号'] and x['人员类型']==e['人员类型']]
        for j,candidate in enumerate(rng.sample(candidates,min(2,len(candidates)))):
            succession.append(dict(zip(data.TABLES['继任梯队.csv'],[f'SIM-K{i+1:03d}',e['岗位名称'],e['部门名称'],e['员工编号'],candidate['员工编号'],rng.choice(['立即可任','1—2年','2—3年','待验证']),rng.choice(['愿意','愿意','待沟通']),'模拟依据：已完成一次替岗任务并由观察者复核。','需加强跨团队任务和关键场景经验。','安排替岗、专项任务与导师辅导。',e['直属上级编号'],(baseline+timedelta(days=90)).isoformat(),'已确认' if j==0 else '待确认'])))
    write_csv(FOLDER/'继任梯队.csv',data.TABLES['继任梯队.csv'],succession)
    c=data.dataset(FOLDER);data.validate_launch(c);eem={e['id']:e for e in c['employees']};score_rows=[]
    for a in c['assignments']:
        target=a['targetId'];response_id=f'SIM-{target}-{a["raterId"]}';role=a['relation'];bias={'本人':.5,'直接上级':0,'平级':-.1,'下级':.1}[role]
        for i,q in enumerate(data.questions(c,eem[target])):
            score=max(1,min(10,round(latent[target]['ability']+bias+rng.gauss(0,.7)+((i%3)-1)*.35)))
            evidence=f'模拟事例：在第{i+1}项任务中明确前提、完成协作并保存验证记录。'
            score_rows.append(dict(zip(SCORE_HEADER,[response_id,target,a['raterId'],role,'能力',q['id'],data.rating_level(score,c['defaults']),score,evidence,'已提交'])))
        if role=='直接上级':
            for q in c['potentialQuestions']:
                score=max(1,min(10,round(latent[target]['potential']/10+rng.gauss(0,.7))))
                score_rows.append(dict(zip(SCORE_HEADER,[response_id,target,a['raterId'],role,'潜力',q['id'],data.rating_level(score,c['defaults']),score,'模拟事例：在新场景调整方法并完成拓展任务。','已提交'])))
    write_csv(FOLDER/'评价回传.csv',SCORE_HEADER,score_rows)
    calibration=[dict(zip(CAL_HEADER,[e['员工编号'],e['发展意愿']+'（模拟方向）',round(latent[e['员工编号']]['potential'],1),'合成校准：对照新任务行为和上级事例讨论，非真实判断。','已确认'])) for e in employees[1:]]
    write_csv(FOLDER/'潜力校准.csv',CAL_HEADER,calibration)
    (FOLDER/'数据口径.txt').write_text('本目录全部是固定随机种子生成的合成数据，非真实员工。公司500人：75名管理角色（含1名仅作评价人的公司负责人）、前台175人、中台200人、后台50人；盘点对象499人。\n近三年年度为2023—2025，最近四个已结束季度为2025Q4及2026Q1—Q3。未入职或观察期不足的期间不生成绩效等级。\n能力仅四套，每套8项，低1—3、中4—7、高8—10。\n所有CSV可编辑。编辑后运行“python3 系统程序/生成模拟数据.py --load”创建新的模拟测算快照。不要把模拟CSV混入真实员工目录。\n',encoding='utf8')
def read_responses(c,records):
    """按正式问卷规则检查可编辑回传；一份评价单不可混入他人的题目。"""
    responses={}
    relation_map={(a['targetId'],a['raterId']):a['relation'] for a in c['assignments']}
    capacity_ids={e['id']:{q['id'] for q in data.questions(c,e)} for e in c['employees']};potential_ids={q['id'] for q in c['potentialQuestions']}
    data.unique(records,lambda r:r['评价单ID']+'|'+r['题目类型']+'|'+r['能力ID'],'模拟评分')
    for row in records:
        id=row['评价单ID']
        if not id:raise ValueError('模拟评分的评价单ID不能为空')
        if row['提交状态'] not in ['已提交','草稿']:raise ValueError(id+'：提交状态须为已提交或草稿')
        metadata=dict(targetId=row['被评价人工号'],raterId=row['评价人工号'],relation=row['评价关系'],status='submitted' if row['提交状态']=='已提交' else 'draft')
        r=responses.setdefault(id,dict(id=id,**metadata,answers={},potential={}))
        if any(r[key]!=value for key,value in metadata.items()):raise ValueError(id+'：同一评价单的人员、关系及提交状态须一致')
        if relation_map.get((r['targetId'],r['raterId']))!=r['relation']:raise ValueError('评分引用无效评价关系')
        if row['题目类型'] not in ['能力','潜力']:raise ValueError('题目类型应为能力或潜力')
        if row['题目类型']=='潜力' and r['relation']!='直接上级':raise ValueError('潜力题目仅由直接上级评价')
        qtype='potential' if row['题目类型']=='潜力' else 'answers';score='NA' if row['评分']=='NA' else data.num(row['评分']);ids=potential_ids if qtype=='potential' else capacity_ids[r['targetId']]
        if row['能力ID'] not in ids:raise ValueError('评分能力ID不适用')
        if score not in ['NA',None] and (score!=int(score) or not c['defaults']['ratingMin']<=score<=c['defaults']['ratingMax']):raise ValueError(id+'：模拟评分超出范围')
        level=row['行为等级'] if '行为等级' in row else data.rating_level(score,c['defaults'])
        r[qtype][row['能力ID']]=data.validate_rating({'level':level,'score':score,'evidence':row.get('行为事例','')},c['defaults'],r['status']=='submitted',row['能力ID'])
    values=list(responses.values());data.unique(values,lambda r:r['targetId']+'|'+r['raterId'],'同一对象与评价人的评价单')
    em={e['id']:e for e in c['employees']}
    for r in values:
        if r['status']!='submitted':continue
        for q in data.questions(c,em[r['targetId']]):
            if q['weight']>0:data.validate_rating(r['answers'].get(q['id'],{}),c['defaults'],True,r['id']+' / '+q['name'])
        if r['relation']=='直接上级':
            for q in c['potentialQuestions']:
                if q['weight']>0:data.validate_rating(r['potential'].get(q['id'],{}),c['defaults'],True,r['id']+' / '+q['name'])
    return values
def read_calibrations(c,records):
    data.unique(records,lambda r:r['员工编号'],'模拟潜力校准')
    targets={a['targetId'] for a in c['assignments']}
    cal={}
    for r in records:
        if r['员工编号'] not in targets:raise ValueError('潜力校准员工未纳入评价：'+r['员工编号'])
        if r['确认状态'] not in ['','待确认','已确认']:raise ValueError(r['员工编号']+'：校准状态须为待确认或已确认')
        score=data.num(r['潜力分'])
        if score is not None and not 0<=score<=100:raise ValueError('模拟潜力分须为0-100')
        if r['确认状态']=='已确认' and (score is None or not r['目标发展方向'].strip() or not r['校准依据'].strip()):raise ValueError(r['员工编号']+'：已确认潜力须有分数、发展方向和校准依据')
        cal[r['员工编号']]=dict(score=score,direction=r['目标发展方向'],evidence=r['校准依据'],confirmed=r['确认状态']=='已确认',at=data.utcnow())
    return cal
def load_round_data():
    from organization import seed_simulation
    seed_simulation(FOLDER,data.rows)
    c=data.dataset(FOLDER);data.validate_launch(c)
    responses=read_responses(c,data.rows(FOLDER/'评价回传.csv'))
    cal=read_calibrations(c,data.rows(FOLDER/'潜力校准.csv'))
    r=dict(id='SIMULATION',name='500人模拟测算',createdAt=c['defaults']['asOfDate']+'T12:00:00+08:00',deadline='2099-01-01T00:00:00+08:00',status='closed',snapshot=c,calibrations=cal,revision=1,isSimulation=True)
    return r,responses
def install(base_url='http://127.0.0.1:8765'):
    generate();r,rs=load_round_data();source_names=sorted([*data.TABLES,'评价回传.csv','潜力校准.csv']);fingerprint=hashlib.sha256((''.join((FOLDER/name).read_text(encoding='utf-8-sig') for name in source_names)+r['snapshot']['fingerprint']).encode()).hexdigest()
    saved=[]
    with data.connect() as db:
        for name,complete in [('500人模拟测算（已回传）',True),('500人模拟试填（待评分）',False)]:
            existing=next((v for row in db.execute('SELECT json,id,revision FROM rounds ORDER BY rowid DESC') for v in [{**json.loads(row['json']),'revision':row['revision']}] if v.get('simulationFingerprint')==fingerprint and v['name']==name),None)
            if existing:saved.append(existing);continue
            id=str(uuid.uuid4());value={**r,'id':id,'name':name,'createdAt':data.utcnow(),'status':'closed' if complete else 'active','deadline':(datetime.now(timezone.utc)+timedelta(days=30)).isoformat(),'calibrations':r['calibrations'] if complete else {},'simulationFingerprint':fingerprint}
            db.execute('INSERT INTO rounds(id,json) VALUES(?,?)',(id,json.dumps(value,ensure_ascii=False)))
            for rater in dict.fromkeys(a['raterId'] for a in r['snapshot']['assignments']):db.execute('INSERT INTO invites VALUES(?,?,?)',(secrets.token_hex(32),id,rater))
            if complete:
                for response in rs:
                    v={**response,'id':id+'|'+response['targetId']+'|'+response['raterId'],'roundId':id};db.execute('INSERT INTO responses VALUES(?,?,?,?,?,?,?)',(v['id'],id,v['targetId'],v['raterId'],v['status'],json.dumps(v,ensure_ascii=False),data.utcnow()))
            data.audit(db,'simulation-installed',{'id':id,'name':name,'employees':500,'fingerprint':fingerprint});saved.append(value)
        trial=saved[1];em={e['id']:e for e in r['snapshot']['employees']};links=[]
        for i in db.execute('SELECT * FROM invites WHERE round_id=?',(trial['id'],)):
            links.append({'评价人工号':i['rater_id'],'姓名':em[i['rater_id']]['name'],'任务数':sum(a['raterId']==i['rater_id'] for a in r['snapshot']['assignments']),'专属链接':base_url+'/r/'+i['token'],'本机试填链接':'http://127.0.0.1:8765/r/'+i['token']})
    write_csv(FOLDER/'评分链接.csv',list(links[0]),links)
    samples=[]
    for profile in r['snapshot']['profiles']:
        target=next(e for e in r['snapshot']['employees'][1:] if e['profile']==profile['id']);link=next(l for l in links if l['评价人工号']==target['managerId']);samples.append({'人员类型':profile['name'],'被评价人工号':target['id'],'被评价人姓名':target['name'],**link})
    write_csv(FOLDER/'四类试填入口.csv',list(samples[0]),samples)
    t=team(r,rs);summary=dict(employees=500,targets=len(t['reports']),assignments=len(r['snapshot']['assignments']),answers=sum(len(v['answers'])+len(v['potential']) for v in rs),completed=t['completed'],placed=t['placed'],models=4,items=32,types=dict(Counter(e['profile'] for e in r['snapshot']['employees'])),roundId=saved[0]['id'],trialRoundId=trial['id'],samples=samples)
    (FOLDER/'测算摘要.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    return summary
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--load',action='store_true',help='保留已编辑CSV并创建新快照');parser.add_argument('--base-url',default='http://192.168.3.158:8765');args=parser.parse_args();data.initialize();print(json.dumps(install(args.base_url),ensure_ascii=False,indent=2))
