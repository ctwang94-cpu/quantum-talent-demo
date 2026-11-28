"""标准库测试；使用临时CSV和数据库，不改真实员工数据。python3 -m unittest discover -s 系统程序"""
import copy,csv,http.cookiejar,json,shutil,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from datetime import datetime,timedelta,timezone
import data,app,auth,organization
from demo import demo_data
from analysis import individual,team,band,composite_performance
from reports import individual_html,team_html,save_report

class TalentTests(unittest.TestCase):
 def test_parameter_dates_and_effective_period_weights(self):
    original=data.configuration()
    for field,value in [('asOfDate','2026-11-28T12:00:00'),('asOfDate','2026-02-30'),('perfYear',2026),('observationMonths',1.5),('minGroupSize',2.5),('quarterPeriodWeights',[0,0,0,100])]:
        c=copy.deepcopy(original);c['defaults'][field]=value
        with self.assertRaises(ValueError):data.validate_model(c)
    c=copy.deepcopy(original);c['defaults'].update(annualPeriodWeights=[0,0,100],minAnnualPeriods=1,quarterPeriodWeights=[0,0,50,50],minQuarterPeriods=2)
    data.validate_model(c)
 def test_editable_simulation_responses_are_consistent_and_complete(self):
    from 生成模拟数据 import read_responses
    r,responses=demo_data();c=r['snapshot'];records=[]
    for response in responses:
        for group,label in [('answers','能力'),('potential','潜力')]:
            if group=='potential' and response['relation']!='直接上级':continue
            for qid,answer in response[group].items():records.append({'评价单ID':response['id'],'被评价人工号':response['targetId'],'评价人工号':response['raterId'],'评价关系':response['relation'],'题目类型':label,'能力ID':qid,'行为等级':data.rating_level(answer['score'],c['defaults']),'评分':str(answer['score']),'提交状态':'已提交'})
    original=copy.deepcopy(records);self.assertEqual(len(read_responses(c,records)),len(responses));self.assertEqual(records,original)
    with self.assertRaisesRegex(ValueError,'请选择具体分数'):read_responses(c,records[1:])
    mixed=copy.deepcopy(records);mixed[1]['被评价人工号']='DEMO002'
    with self.assertRaisesRegex(ValueError,'须一致'):read_responses(c,mixed)
    repeated=records+[{**row,'评价单ID':'DUPLICATE'} for row in records if row['评价单ID']==records[0]['评价单ID']]
    with self.assertRaisesRegex(ValueError,'唯一键重复'):read_responses(c,repeated)
    drafts=copy.deepcopy(records[1:])
    for row in drafts:
        if row['评价单ID']==records[0]['评价单ID']:row.update({'提交状态':'草稿','评分':''})
    self.assertEqual(read_responses(c,drafts)[0]['status'],'draft')
 def test_editable_simulation_calibrations_require_evidence(self):
    from 生成模拟数据 import read_calibrations
    r,_=demo_data();c=r['snapshot'];row={'员工编号':'DEMO001','潜力分':'0','目标发展方向':'专业发展','校准依据':'已核对试评任务','确认状态':'已确认'}
    self.assertEqual(read_calibrations(c,[row])['DEMO001']['score'],0)
    for change in [{'员工编号':'UNKNOWN'},{'潜力分':''},{'目标发展方向':''},{'校准依据':''}]:
        with self.assertRaises(ValueError):read_calibrations(c,[{**row,**change}])
    with self.assertRaisesRegex(ValueError,'唯一键重复'):read_calibrations(c,[row,row])
 def test_sensitivity_uses_copies_and_independent_axes(self):
    from 参数敏感性测算 import scenario_round,grade_changes
    r,_=demo_data();before=copy.deepcopy(r)
    changed=scenario_round(r,{'场景ID':'CHECK','年度占比':'80','季度占比':'20','能力项权重方式':'等权','潜力校准平移':'5'})
    self.assertEqual(r,before)
    self.assertEqual(changed['snapshot']['defaults']['performanceAnnualWeight'],80)
    for profile in changed['snapshot']['profiles']:
        self.assertAlmostEqual(sum(profile['weights'].values()),1)
        self.assertEqual(len(set(profile['weights'].values())),1)
    pairs=[({'performance':None,'potential':83,'box':None},{'performance':None,'potential':88,'box':None})]
    self.assertEqual(grade_changes(pairs,r['snapshot']['defaults'],r['snapshot']['defaults'],'potential','potentialCuts'),1)
    self.assertEqual(grade_changes(pairs,r['snapshot']['defaults'],r['snapshot']['defaults'],'performance','performanceCuts'),0)
 def test_organization_rollup_and_cycle(self):
    r,rs=demo_data();c=r['snapshot']
    nodes=[dict(id=id,name=name,parent=parent,kind=kind,dept=dept,manager='',order=i) for i,(id,name,parent,kind,dept) in enumerate([('ROOT','公司','','公司',''),('D1','测试部','ROOT','部门','测试部'),('T1','团队一','D1','团队','测试部'),('T2','团队二','D1','团队','测试部')])]
    for i,e in enumerate(c['employees']):e['orgId']='T1' if i%2==0 else 'T2';e['dept']='测试部'
    c['organization']=nodes;c['successions']=[]
    self.assertEqual(organization.members(c,'D1'),{e['id'] for e in c['employees']})
    scoped=organization.subset(r,'T1');self.assertEqual(len(scoped['snapshot']['employees']),2);self.assertTrue(all(a['targetId'] in ['DEMO001','DEMO003'] for a in scoped['snapshot']['assignments']))
    stats=organization.statistics(c,team(r,rs)['reports']);counts={s['node']['id']:s['count'] for s in stats};self.assertEqual(counts,{'ROOT':4,'D1':4,'T1':2,'T2':2})
    c['successions']=[dict(keyRoleId='VACANT',incumbentId='',candidateId='',dept='测试部',confirmed=False,willing='',evidence='',readiness='')]
    keys={s['node']['id']:s['keyRoles'] for s in organization.statistics(c,team(r,rs)['reports'])};self.assertEqual(keys,{'ROOT':1,'D1':1,'T1':0,'T2':0})
    c['employees'][-1]['status']='离职';self.assertEqual(len(team(r,rs)['employees']),3);self.assertEqual(organization.statistics(c,[])[0]['count'],3)
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/'org.csv'
        def write(current):
            with file.open('w',encoding='utf8',newline='') as f:
                w=csv.writer(f);w.writerow(organization.FIELDS);w.writerows([[n['id'],n['name'],n['parent'],n['kind'],n['dept'],n['manager'],n['order']] for n in current])
        write(nodes);self.assertEqual(len(organization.load(file,c['employees'],data.rows)),4)
        bad=copy.deepcopy(nodes);bad[2]['parent']='T1';write(bad)
        with self.assertRaises(ValueError):organization.load(file,c['employees'],data.rows)
 def test_level_score_validation(self):
    d=data.configuration()['defaults']
    for score,level in [(1,'低'),(3,'低'),(4,'中'),(7,'中'),(8,'高'),(10,'高')]:
        self.assertEqual(data.validate_rating({'score':score},d,True)['level'],level)
        self.assertEqual(data.validate_rating({'level':level,'score':score},d,True)['level'],level)
    self.assertIsNone(data.validate_rating({'score':None},d,False)['score'])
    for value in [{'level':'低','score':8},{'level':'高','score':7},{'score':'NA'},{'score':0},{'score':11},{'score':True},{'score':None},{'level':'未观察','score':1},{'level':'中','score':4.5}]:
        with self.assertRaises(ValueError):data.validate_rating(value,d,True)
    custom=copy.deepcopy(d);custom['levelCuts']=[5,9]
    self.assertEqual(data.validate_rating({'score':8},custom,True)['level'],'中')
 def test_weighting_and_missing(self):
    r,rs=demo_data();e='DEMO001';target=[s for s in rs if s['targetId']==e]
    for response in target:
        value={'本人':8,'直接上级':7,'平级':6}[response['relation']]
        for answer in response['answers'].values():answer['score']=value;answer.pop('evidence',None)
    a=individual(r,rs,e);self.assertAlmostEqual(a['score'],6.75);self.assertAlmostEqual(a['score100'],67.5)
    peer=next(s for s in target if s['relation']=='平级');extra=copy.deepcopy(peer);extra['raterId']='DEMO003';extra['id']='EXTRA';r['snapshot']['assignments'].append(dict(targetId=e,raterId='DEMO003',relation='平级'))
    for answer in extra['answers'].values():answer['score']=10
    rs.append(extra);self.assertAlmostEqual(individual(r,rs,e)['score'],7.5)
    for answer in peer['answers'].values():answer['score']='NA'
    self.assertAlmostEqual(individual(r,rs,e)['score'],8.25)
    rs.remove(extra);r['snapshot']['assignments'].pop();self.assertIsNone(individual(r,rs,e)['score'])
 def test_snapshot_and_bounds(self):
    r,rs=demo_data();a=individual(r,rs,'DEMO001');self.assertIsNotNone(a['box']);self.assertIsNotNone(a['tenure'])
    self.assertEqual(band(59.99,[60,85]),0);self.assertEqual(band(60,[60,85]),1);self.assertEqual(band(85,[60,85]),2)
    r['calibrations'].pop('DEMO001');a=individual(r,rs,'DEMO001');self.assertIsNone(a['potential']);self.assertIsNone(a['box'])
    self.assertIn('雷达',individual_html(r,rs,'DEMO001'));self.assertIn('关键岗位',team_html(r,rs));self.assertEqual(sum(len(v) for row in team(r,rs)['boxes'] for v in row),2)
 def test_item_weights(self):
    r,rs=demo_data();id='DEMO001';p=next(p for p in r['snapshot']['profiles'] if p['id']=='MIDDLE');ids=list(p['weights']);p['weights']={k:.55 if n==0 else .45/(len(ids)-1) for n,k in enumerate(ids)}
    for response in rs:
        if response['targetId']==id:
            for key,answer in response['answers'].items():answer['score']=2 if key==ids[0] else 8
    self.assertAlmostEqual(individual(r,rs,id)['score'],4.7)
    self.assertIn('6.4286%',individual_html(r,rs,id))
 def test_target_behavior_and_snapshot_date(self):
    r,rs=demo_data();p=next(p for p in r['snapshot']['profiles'] if p['id']=='MIDDLE');p['target']=9
    r['createdAt']='2030-01-01T00:00:00+08:00';r['snapshot']['defaults']['asOfDate']='2026-11-28'
    person=individual(r,rs,'DEMO001');self.assertLess(person['tenure'],5)
    high={q['name']:q['high'] for q in person['questions']}
    for gap in team(r,rs)['gaps']:
        if gap['profile']==p['name']:self.assertEqual(gap['goal'],high[gap['name']])
    self.assertTrue(all(s['goal']==high[s['name']] for s in person['suggestions']))
    employee=person['employee'];employee.update(hireDate='',tenureInput=.5)
    fallback=individual(r,rs,employee['id']);self.assertEqual(fallback['tenure'],.5);self.assertEqual(fallback['score'],person['score'])
    self.assertEqual(team(r,rs)['groups']['tenure']['1年以内'],1)
    employee['hireDate']='2027-01-01';self.assertIsNone(individual(r,rs,employee['id'])['tenure'])
    employee['hireDate']='2026-08-28';self.assertEqual(individual(r,rs,employee['id'])['tenure'],.3)
    employee['hireDate']='2025-08-28';self.assertEqual(individual(r,rs,employee['id'])['tenure'],1.3)
 def test_offline_report_links(self):
    r,rs=demo_data();html=team_html(r,rs);original=data.EXPORT
    with tempfile.TemporaryDirectory() as folder:
        data.EXPORT=Path(folder)
        try:
            output=save_report(r,'团队报告',html,'http://127.0.0.1:9999')
            saved=output.read_text();self.assertIn('<base href="http://127.0.0.1:9999/">',saved);self.assertNotIn('<base ',html)
            self.assertIn('title="查看个人报告"',saved);self.assertFalse(list(Path(folder).rglob('*.tmp')))
        finally:data.EXPORT=original
 def test_model_csv(self):
    c=data.dataset();self.assertEqual(len(c['items']),32);self.assertEqual(len(c['profiles']),4);self.assertEqual(c['defaults']['ratingMax'],10)
    self.assertEqual([(m['grade'],m['label']) for m in c['performanceMap']],[('A','优秀'),('B+','良好'),('B','称职'),('C','基本称职'),('D','不称职')])
    for p in c['profiles']:self.assertAlmostEqual(sum(p['weights'].values()),1)
 def test_composite_performance(self):
    c=data.configuration();history=[dict(period='年度',year=y,quarter=None,score=score,confirmed=True) for y,score in [(2023,100),(2024,70),(2025,85)]]+[dict(period='季度',year=y,quarter=q,score=score,confirmed=True) for y,q,score in [(2025,4,25),(2026,1,50),(2026,2,70),(2026,3,100)]]
    v=composite_performance(c,history);self.assertAlmostEqual(v['annual']['score'],83.5);self.assertAlmostEqual(v['quarter']['score'],73.5);self.assertAlmostEqual(v['score'],79.5);self.assertEqual(v['level'],'中')
    altered=copy.deepcopy(history);altered[-1]['score']=25;self.assertAlmostEqual(composite_performance(c,altered)['score'],67.5)
    future=history+[dict(period='季度',year=2026,quarter=4,score=0,confirmed=True)];self.assertAlmostEqual(composite_performance(c,future)['score'],79.5)
    self.assertIsNone(composite_performance(c,history[3:])['score']);self.assertIsNone(composite_performance(c,history[:4])['score'])
    partial=composite_performance(c,history[1:]);self.assertTrue(partial['partial']);self.assertEqual(partial['annual']['available'],2)

class HttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();cls.old=(data.CONFIG,data.INPUT,data.RUNTIME,data.EXPORT)
    root=Path(cls.tmp.name);shutil.copytree(data.CONFIG,root/'cfg');data.CONFIG=root/'cfg';data.INPUT=root/'input';data.RUNTIME=root/'run';data.EXPORT=root/'out';data.initialize()
    r,rs=demo_data();c=r['snapshot'];c['performance']=[]
    employee_fields=data.TABLES['员工档案.csv'];employee_rows=[]
    for e in c['employees']:employee_rows.append({'员工编号':e['id'],'姓名':e['name'],'部门名称':e['dept'],'人员类型':e['profile'],'管理角色':e['role'],'业务板块':e['board'],'岗位职级':e['grade'],'技术方向':e['direction'],'最高学历':e['degree'],'年龄（岁）':e['age'],'年龄基准日':e['ageDate'],'入职日期':e['hireDate'],'直属上级编号':e['managerId'],'是否关键岗位':'否','发展意愿':e['willing'],'在职状态':e['status']})
    with (data.INPUT/'员工档案.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=employee_fields);w.writeheader();w.writerows(employee_rows)
    with (data.INPUT/'评价关系.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.writer(f);w.writerow(data.TABLES['评价关系.csv']);w.writerows([[a['targetId'],a['raterId'],a['relation'],''] for a in c['assignments']])
    encoded=auth.password_hash('TestPassword123!');auth.save_accounts([dict(zip(auth.FIELDS,[username,name,employee,role,'是',scope,encoded])) for username,name,employee,role,scope in [('admin','测试管理员','','管理员','*'),('DEMO001','林澄（演示）','DEMO001','用户',''),('leader','测试领导','DEMO002','领导',c['employees'][0]['dept'])]])
    app.ALLOWED_HOSTS={'127.0.0.1','localhost'};cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);cls.port=cls.server.server_address[1];app.BASE_URL=f'http://127.0.0.1:{cls.port}';cls.base=app.BASE_URL;cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    cls.admin_opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    request=urllib.request.Request(cls.base+'/api/auth/login',data=json.dumps({'username':'admin','password':'TestPassword123!','portal':'admin'}).encode(),headers={'Content-Type':'application/json'})
    with cls.admin_opener.open(request) as response:assert response.status==200
 @classmethod
 def tearDownClass(cls):
    cls.server.shutdown();cls.server.server_close();data.CONFIG,data.INPUT,data.RUNTIME,data.EXPORT=cls.old;cls.tmp.cleanup()
 def call(self,path,body=None,opener=None,headers=None):
    request=urllib.request.Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json',**(headers or {})})
    try:
        with (opener or self.admin_opener).open(request) as r:return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
 def test_full_workflow(self):
    self.assertTrue(app.existing_service(self.port))
    status,s=self.call('/api/admin/state');self.assertEqual(status,200);self.assertIsNone(s['configError'])
    status,bad=self.call('/api/admin/launch',{'name':'BAD','deadline':'2000-01-01T00:00:00+08:00'});self.assertEqual(status,400)
    status,d=self.call('/api/admin/launch',{'name':'临时测试轮次','deadline':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()});self.assertEqual(status,200);rid=d['id']
    _,s=self.call('/api/admin/round?id='+rid);self.assertEqual(len(s['invitations']),4);snap=s['round']['snapshot'];invite=next(i for i in s['invitations'] if i['raterId']=='DEMO001');token=invite['url'].rsplit('/',1)[1]
    jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar));endpoint='/api/review/'+token
    self.assertEqual(self.call(endpoint,opener=opener)[0],401)
    self.assertEqual(self.call('/api/auth/login',{'username':'DEMO001','password':'TestPassword123!','portal':'user'},opener)[0],200)
    self.assertEqual(self.call(endpoint+'/verify',{'name':'错名','id':'DEMO001'},opener)[0],403)
    status,view=self.call(endpoint+'/verify',{'name':'林澄（演示）','id':'DEMO001'},opener);self.assertEqual(status,200);self.assertTrue(all(t['target']['id'] in ['DEMO001','DEMO003'] for t in view['tasks']));self.assertNotIn('employees',view)
    self.assertEqual(self.call(endpoint+'/save',{'targetId':'DEMO004','submit':False},opener)[0],403)
    t=next(t for t in view['tasks'] if t['target']['id']=='DEMO001');answers={q['id']:{'score':7} for q in t['questions']}
    wrong=copy.deepcopy(answers);wrong[next(iter(wrong))]['score']=11;self.assertEqual(self.call(endpoint+'/save',{'targetId':'DEMO001','answers':wrong,'submit':True},opener)[0],400)
    mismatch=copy.deepcopy(answers);mismatch[next(iter(mismatch))].update(score=9,level='中');self.assertEqual(self.call(endpoint+'/save',{'targetId':'DEMO001','answers':mismatch,'submit':True},opener)[0],400)
    self.assertEqual(self.call(endpoint+'/save',{'targetId':'DEMO001','answers':answers,'submit':False},opener)[0],200)
    body={'targetId':'DEMO001','answers':answers,'submit':True};self.assertEqual(self.call(endpoint+'/save',body,opener)[0],200);self.assertEqual(self.call(endpoint+'/save',body,opener)[0],409)
    _,s=self.call('/api/admin/round?id='+rid);response=s['responses'][0];self.assertEqual(response['status'],'submitted');self.assertTrue(all(v['level']=='中' and not v['evidence'] for v in response['answers'].values()));self.assertIsNotNone(individual(s['round'],s['responses'],'DEMO001')['questions'][0]['groups']['本人']);self.assertEqual(self.call('/api/admin/reopen',{'roundId':rid,'responseId':response['id']})[0],200)
    self.assertEqual(self.call(endpoint+'/save',body,opener)[0],200)
    self.assertEqual(self.call('/api/admin/calibrate',{'roundId':rid,'revision':s['round']['revision'],'employeeId':'DEMO001','score':80,'direction':'高级研究员','evidence':'已核实的新任务事例'})[0],200)
    self.assertEqual(self.call('/api/admin/calibrate',{'roundId':rid,'revision':s['round']['revision'],'employeeId':'DEMO001','score':90,'direction':'高级研究员','evidence':'并发更新'})[0],400)
    _,s=self.call('/api/admin/round?id='+rid);self.assertEqual(s['round']['snapshot'],snap)
    self.assertEqual(self.call('/api/admin/close',{'roundId':rid,'revision':s['round']['revision']})[0],200);self.assertEqual(self.call(endpoint+'/save',body,opener)[0],403)
    self.assertEqual(self.call('/api/admin/import',{'files':[{'name':'评价关系.csv','group':'input','text':'被评价人工号,评价人工号,评价关系\nDEMO001,UNKNOWN,平级\n'}]})[0],400)
    self.assertGreater(len(data.dataset()['assignments']),1)
    self.assertEqual(self.call('/api/admin/launch',{'name':'CSRF','deadline':'2099-01-01T00:00:00+08:00'},headers={'Origin':'http://evil.invalid'})[0],403)
 def test_role_permissions(self):
    anonymous=urllib.request.build_opener();self.assertEqual(self.call('/api/admin/state',opener=anonymous)[0],401)
    user=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    self.assertEqual(self.call('/api/auth/login',{'username':'DEMO001','password':'TestPassword123!','portal':'admin'},user)[0],403)
    self.assertEqual(self.call('/api/auth/login',{'username':'DEMO001','password':'TestPassword123!','portal':'user'},user)[0],200)
    self.assertEqual(self.call('/api/admin/state',opener=user)[0],403)
    self.assertEqual(self.call('/api/portal/reports',opener=user)[0],403)
    self.assertEqual(self.call('/report/person?round=missing&employee=DEMO001',opener=user)[0],403)
    status,tasks=self.call('/api/portal/tasks',opener=user);self.assertEqual(status,200);self.assertNotIn('config',tasks)
    leader=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    self.assertEqual(self.call('/api/auth/login',{'username':'leader','password':'TestPassword123!','portal':'user'},leader)[0],200)
    self.assertEqual(self.call('/api/admin/launch',{'name':'forbidden'},leader)[0],403)
    _,view=self.call('/api/portal/reports',opener=leader)
    scope=next(a for a in auth.accounts() if a['账号']=='leader')['可查看部门']
    self.assertTrue(all(e['dept']==scope for r in view['rounds'] for e in r['employees']))
    with data.connect() as db:
        round_ids=[r['id'] for r in db.execute('SELECT id FROM rounds')]
    if round_ids:
        self.assertEqual(self.call('/report/person?round='+round_ids[0]+'&employee=DEMO002',opener=leader)[0],403)
    rows=auth.accounts();next(a for a in rows if a['账号']=='leader')['启用']='否';auth.save_accounts(rows)
    self.assertEqual(self.call('/api/portal/reports',opener=leader)[0],401)
 def test_model_and_account_maintenance(self):
    c=data.configuration();p=c['profiles'][0];weights={k:v*100 for k,v in p['weights'].items()};keys=list(weights);weights[keys[0]]+=5;weights[keys[1]]-=5
    with data.connect() as db:before=[row['json'] for row in db.execute('SELECT json FROM rounds')]
    body=dict(modelId=p['id'],weights=weights,target=8,fingerprint=c['fingerprint'])
    self.assertEqual(self.call('/api/admin/model',body)[0],200)
    fresh=data.configuration();updated=next(q for q in fresh['profiles'] if q['id']==p['id']);self.assertEqual(updated['target'],8);self.assertAlmostEqual(updated['weights'][keys[0]],weights[keys[0]]/100)
    self.assertEqual(self.call('/api/admin/model',body)[0],400)
    invalid=copy.deepcopy(body);invalid['fingerprint']=fresh['fingerprint'];invalid['weights'][keys[0]]-=1
    self.assertEqual(self.call('/api/admin/model',invalid)[0],400);self.assertEqual(data.configuration()['fingerprint'],fresh['fingerprint'])
    with data.connect() as db:self.assertEqual([row['json'] for row in db.execute('SELECT json FROM rounds')],before)
    original=auth.accounts()
    self.assertEqual(self.call('/api/admin/account',{'account':'admin','role':'管理员','enabled':'否','scope':'*'})[0],400)
    self.assertEqual(next(a for a in auth.accounts() if a['账号']=='admin')['启用'],'是')
    self.assertEqual(self.call('/api/admin/account',{'account':'DEMO001','role':'领导','enabled':'是','scope':'量子研究部'})[0],200)
    user=next(a for a in auth.accounts() if a['账号']=='DEMO001');self.assertEqual(user['可查看部门'],'量子研究部');self.assertEqual(user['角色'],'领导');auth.save_accounts(original)
 def test_scoped_successor_privacy_and_coverage(self):
    original=auth.accounts();r,rs=demo_data();r['id']='SCOPED-PRIVACY';outside=next(e for e in r['snapshot']['employees'] if e['id']=='DEMO002')
    record=r['snapshot']['successions'][0];record.update(candidateId=outside['id'],readiness='立即可任',evidence='OUTSIDE_EVIDENCE_SECRET',gap='OUTSIDE_GAP_SECRET',action='OUTSIDE_ACTION_SECRET')
    with data.connect() as db:
        db.execute('INSERT INTO rounds(id,json) VALUES(?,?)',(r['id'],json.dumps(r,ensure_ascii=False)))
        for response in rs:
            response['id']='PRIVACY-'+response['id'];response['roundId']=r['id']
            db.execute('INSERT INTO responses VALUES(?,?,?,?,?,?,?)',(response['id'],r['id'],response['targetId'],response['raterId'],response['status'],json.dumps(response,ensure_ascii=False),data.utcnow()))
    account=dict(zip(auth.FIELDS,['scope_test','范围验证','DEMO001','领导','是','量子研究部',auth.password_hash('ScopeTestPassword123!')]))
    auth.save_accounts(original+[account])
    try:
        user=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.assertEqual(self.call('/api/auth/login',{'username':'scope_test','password':'ScopeTestPassword123!','portal':'user'},user)[0],200)
        with user.open(self.base+'/report/team?round='+r['id']) as response:
            html=response.read().decode();self.assertEqual(response.headers['X-Frame-Options'],'SAMEORIGIN')
        self.assertIn('范围外候选人',html);self.assertIn('<strong>100%</strong>',html)
        for secret in [outside['id'],outside['name'],'OUTSIDE_EVIDENCE_SECRET','OUTSIDE_GAP_SECRET','OUTSIDE_ACTION_SECRET']:self.assertNotIn(secret,html)
        self.assertEqual(self.call('/report/person?round='+r['id']+'&employee='+outside['id'],opener=user)[0],403)
    finally:auth.save_accounts(original)
 def test_round_cache_refresh_and_filtered_responses(self):
    r,rs=demo_data();r['id']='CACHE-READ-TEST'
    with data.connect() as db:
        db.execute('INSERT INTO rounds(id,json) VALUES(?,?)',(r['id'],json.dumps(r,ensure_ascii=False)))
        for response in rs:
            response['id']='CACHE-'+response['id'];response['roundId']=r['id']
            db.execute('INSERT INTO responses VALUES(?,?,?,?,?,?,?)',(response['id'],r['id'],response['targetId'],response['raterId'],response['status'],json.dumps(response,ensure_ascii=False),data.utcnow()))
        first=app.get_round(db,r['id']);first['calibrations'].pop('DEMO001');self.assertIn('DEMO001',app.get_round(db,r['id'])['calibrations'])
        filtered=app.get_responses(db,r['id'],'DEMO001');self.assertTrue(filtered);self.assertTrue(all(v['raterId']=='DEMO001' for v in filtered));self.assertLess(len(filtered),len(app.get_responses(db,r['id'])))
        r['name']='已更新缓存版本';db.execute('UPDATE rounds SET json=?,revision=revision+1 WHERE id=?',(json.dumps(r,ensure_ascii=False),r['id']))
        fresh=app.get_round(db,r['id']);self.assertEqual(fresh['name'],'已更新缓存版本');self.assertEqual(fresh['revision'],2)
if __name__=='__main__':unittest.main(verbosity=2)
