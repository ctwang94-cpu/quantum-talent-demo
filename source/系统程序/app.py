#!/usr/bin/env python3
"""只依赖Python标准库的多评价人人才盘点服务。运行 python3 系统程序/app.py。"""
import argparse,csv,hashlib,io,json,math,os,secrets,socket,threading,time,traceback,uuid,webbrowser
import urllib.request
from collections import OrderedDict
from contextlib import nullcontext
from datetime import datetime,timezone
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs
import data,auth,organization
from analysis import individual,team
from demo import demo_data
from reports import individual_html,team_html,save_report

LOCK=threading.RLock();STATIC=Path(__file__).parent/'static';ADMIN_SESSIONS={};BASE_URL='';ALLOWED_HOSTS=set();MAX_BODY=20_000_000
ROUND_CACHE=OrderedDict();CACHE_LOCK=threading.RLock()
def get_round(db,id):
    row=db.execute('SELECT revision FROM rounds WHERE id=?',(id,)).fetchone()
    if not row:return None
    key=(str(data.RUNTIME),id)
    with CACHE_LOCK:
        cached=ROUND_CACHE.get(key)
        if not cached or cached['revision']!=row['revision']:
            raw=db.execute('SELECT json,revision FROM rounds WHERE id=?',(id,)).fetchone()
            cached={**json.loads(raw['json']),'revision':raw['revision']};ROUND_CACHE[key]=cached
            while len(ROUND_CACHE)>16:ROUND_CACHE.popitem(last=False)
        ROUND_CACHE.move_to_end(key)
        # 快照只读；校准和状态在返回副本上修改，保存时递增revision。
        return {**cached,'calibrations':dict(cached.get('calibrations',{}))}
def get_responses(db,id,rater_id=None):
    sql='SELECT * FROM responses WHERE round_id=?'+(' AND rater_id=?' if rater_id else '')
    args=(id,rater_id) if rater_id else (id,)
    return [{**json.loads(r['json']),'status':r['status'],'updatedAt':r['updated']} for r in db.execute(sql,args)]
def open_round(r):return r and r['status']=='active' and datetime.fromisoformat(r['deadline']).timestamp()>time.time()
def visible(i,r,responses):
    c=r['snapshot'];tasks=[];raters={e['id']:e for e in c['employees']}
    for a in c['assignments']:
        if a['raterId']!=i['rater_id']:continue
        e=raters[a['targetId']];profile=next(p for p in c['profiles'] if p['id']==e['profile'])
        tasks.append(dict(target={k:e[k] for k in ['id','name','dept']},profile=profile['name'],relation=a['relation'],questions=[q for q in data.questions(c,e) if q['weight']>0],potentialQuestions=[q for q in c['potentialQuestions'] if q['weight']>0] if a['relation']=='直接上级' else [],response=next((v for v in responses if v['targetId']==a['targetId'] and v['raterId']==i['rater_id']),None)))
    return dict(round={k:r[k] for k in ['id','name','deadline','status']},rater=raters[i['rater_id']]['name'],tasks=tasks,defaults={k:c['defaults'][k] for k in ['ratingMin','ratingMax','levelCuts','observationMonths']},expired=not open_round(r))
class Handler(BaseHTTPRequestHandler):
    server_version='TalentReview/0.1';protocol_version='HTTP/1.1'
    def log_message(self,format,*args):
        # 邀请token不写请求日志。
        if int(args[1])>=500 if len(args)>1 and str(args[1]).isdigit() else False:print('请求处理失败',flush=True)
    def send(self,value,status=200,content='application/json; charset=utf-8',headers=None):
        payload=json.dumps(value,ensure_ascii=False,allow_nan=False).encode() if content.startswith('application/json') else value.encode() if isinstance(value,str) else value
        self.send_response(status)
        for k,v in {'Content-Type':content,'Content-Length':str(len(payload)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer',**(headers or {})}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(payload)
    def cookie(self,name):
        try:c=SimpleCookie(self.headers.get('Cookie',''));return c[name].value if name in c else None
        except Exception:return None
    def local(self):return self.client_address[0] in ('127.0.0.1','::1') and self.headers.get('Host','').split(':')[0] in ('127.0.0.1','localhost') and not self.headers.get('X-Forwarded-For')
    def account(self):return auth.current(self.cookie('qt_auth'))
    def admin(self):return bool(self.account() and self.account()['角色']=='管理员')
    def redirect(self,url):self.send('',302,content='text/html; charset=utf-8',headers={'Location':url})
    def body(self):
        size=int(self.headers.get('Content-Length','0'))
        if size<0 or size>MAX_BODY:raise ValueError('请求内容过大')
        return json.loads(self.rfile.read(size))
    def guard(self):
        host=self.headers.get('Host','').split(':')[0].lower()
        if host not in ALLOWED_HOSTS:self.send({'error':'访问主机不在服务配置中'},403);return False
        if self.command=='POST':
            origin=self.headers.get('Origin')
            if origin and urlparse(origin).netloc!=self.headers.get('Host'):self.send({'error':'请求来源不匹配'},403);return False
        return True
    def do_GET(self):self.route()
    def do_POST(self):self.route()
    def route(self):
        if not self.guard():return
        try:self.dispatch()
        except (ValueError,KeyError,TypeError,UnicodeError) as e:self.send({'error':str(e)},400)
        except Exception:
            traceback.print_exc();self.send({'error':'服务处理失败，请查看本地终端日志'},500)
    def dispatch(self):
        parsed=urlparse(self.path);p=parsed.path;query=parse_qs(parsed.query)
        if p=='/login':self.send((STATIC/'login.html').read_text(),content='text/html; charset=utf-8');return
        if p in ['/','/admin','/workspace']:
            a=self.account()
            if not a:self.redirect('/login');return
            if p=='/admin' and a['角色']!='管理员':self.send({'error':'仅管理员可访问'},403);return
            self.send((STATIC/('admin.html' if a['角色']=='管理员' and p!='/workspace' else 'portal.html')).read_text(),content='text/html; charset=utf-8');return
        if p.startswith('/r/') and self.command=='GET':
            if not self.account():self.redirect('/login?next='+p);return
            self.send((STATIC/'review.html').read_text(),content='text/html; charset=utf-8');return
        if p in ['/static/style.css','/static/fonts.css','/static/review.css','/static/login.css','/static/workspace.css','/static/admin.js','/static/review.js','/static/login.js','/static/portal.js']:
            file=STATIC/p.split('/')[-1];self.send(file.read_bytes(),content='text/css; charset=utf-8' if p.endswith('.css') else 'text/javascript; charset=utf-8');return
        if p=='/api/auth/login' and self.command=='POST':
            b=self.body();token,a=auth.login(str(b.get('username','')).strip(),str(b.get('password','')),b.get('portal'),self.client_address[0])
            if not a:self.send({'error':'账号、密码或登录入口不匹配'},403);return
            self.send({'ok':True,'account':auth.public(a)},headers={'Set-Cookie':f'qt_auth={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=28800'});return
        if p=='/api/auth/logout' and self.command=='POST':
            auth.SESSIONS.pop(self.cookie('qt_auth'),None);self.send({'ok':True},headers={'Set-Cookie':'qt_auth=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'});return
        if p=='/api/auth/me':
            a=self.account();self.send(auth.public(a) if a else {'error':'请先登录'},200 if a else 401);return
        if p.startswith('/api/portal/'):
            if not self.account():self.send({'error':'请先登录'},401);return
            return self.portal_route(p)
        if p.startswith('/report/'):
            a=self.account()
            if not a or a['角色'] not in ['管理员','领导']:self.send({'error':'没有报告查看权限'},403);return
            return self.report_route(p,query,a)
        if p.startswith('/api/admin') or p.startswith('/demo/'):
            if not self.admin():self.send({'error':'请先登录' if not self.account() else '仅管理员可访问'},401 if not self.account() else 403);return
            return self.admin_route(p,query)
        if p.startswith('/api/review/'):
            if not self.account():self.send({'error':'请先登录'},401);return
            return self.review_route(p)
        self.send({'error':'页面不存在'},404)
    def admin_route(self,p,query):
        if p=='/api/admin/accounts' and self.command=='GET':
            self.send({'accounts':[{**auth.public(a),'启用':a['启用']} for a in auth.accounts()]});return
        if p=='/api/admin/account' and self.command=='POST':
            b=self.body()
            with LOCK:
                rows=auth.accounts();a=next((a for a in rows if a['账号']==b.get('account')),None)
                if not a:raise ValueError('账号不存在')
                old=auth.public(a);a['角色']=b.get('role');a['启用']=b.get('enabled');a['可查看部门']=str(b.get('scope','')).strip() if a['角色']=='领导' else '*' if a['角色']=='管理员' else ''
                auth.save_accounts(rows)
                with data.connect() as db:data.audit(db,'account-updated',{'actor':self.account()['账号'] if self.account() else old['账号'],'previous':old,'current':auth.public(a),'enabled':a['启用']})
            self.send({'ok':True});return
        if p=='/api/admin/model' and self.command=='POST':
            b=self.body()
            with LOCK:
                c=data.configuration()
                if b.get('fingerprint')!=c['fingerprint']:raise ValueError('模型已更新，请刷新后再保存')
                profile=next((v for v in c['profiles'] if v['id']==b.get('modelId')),None)
                if not profile:raise ValueError('模型不存在')
                weights=b.get('weights',{})
                if set(weights)!=set(profile['weights']):raise ValueError('能力项不完整，请刷新模型')
                normalized={key:data.num(value) for key,value in weights.items()};target=data.num(b.get('target'))
                if any(v is None or v<0 or v>100 for v in normalized.values()) or abs(sum(normalized.values())-100)>.0001:raise ValueError('能力项权重须在0—100之间，合计100%')
                if target is None or not c['defaults']['ratingMin']<=target<=c['defaults']['ratingMax']:raise ValueError('目标分超出评分范围')
                files=[data.CONFIG/'02_模型配置.csv',data.CONFIG/'03_能力项权重.csv'];originals={f:f.read_bytes() for f in files}
                try:
                    for file in files:
                        records=data.rows(file)
                        for row in records:
                            if file.name.startswith('02') and row['能力模型ID']==profile['id']:row['目标分（10分制）']=target
                            if file.name.startswith('03') and row['模型ID']==profile['id']:row['权重（%）']=normalized[row['能力ID']]
                        temp=file.with_suffix('.csv.tmp')
                        with temp.open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
                        temp.replace(file)
                    data.configuration()
                except Exception:
                    for file,raw in originals.items():file.write_bytes(raw)
                    raise
                backup=data.RUNTIME/'CSV备份'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True)
                for file,raw in originals.items():(backup/file.name).write_bytes(raw)
                with data.connect() as db:data.audit(db,'model-weights-updated',{'actor':self.account()['账号'],'model':profile['id'],'weights':normalized,'target':target})
            self.send({'ok':True,'message':'权重已保存，下轮盘点生效。'});return
        if p=='/api/admin/simulation/reload' and self.command=='POST':
            from 生成模拟数据 import install
            with LOCK:summary=install(BASE_URL)
            self.send({'ok':True,'summary':summary});return
        if p=='/api/admin/demo-review':
            r,rr=demo_data(full=True);c=r['snapshot'];tasks=[]
            for profile in c['profiles']:
                e=next(e for e in c['employees'][1:] if e['profile']==profile['id'])
                tasks.append(dict(target={k:e[k] for k in ['id','name','dept']},profile=profile['name'],relation='直接上级',questions=[q for q in data.questions(c,e) if q['weight']>0],potentialQuestions=c['potentialQuestions'],response=None))
            self.send(dict(round=dict(id='PREVIEW',name='四类共性模型试填演示',deadline='2099-01-01T00:00:00+08:00',status='active'),rater='演示评价人',tasks=tasks,defaults={k:c['defaults'][k] for k in ['ratingMin','ratingMax','levelCuts','observationMonths']},expired=False));return
        if p=='/demo/review':self.send((STATIC/'review.html').read_text(),content='text/html; charset=utf-8');return
        if p=='/api/admin/state':
            try:
                with LOCK:c=data.dataset();error=None
            except Exception as e:c=None;error=str(e)
            with data.connect() as db:
                rounds=[{k:r.get(k) for k in ['id','name','status','createdAt','deadline','revision','isSimulation']} for row in db.execute('SELECT id FROM rounds ORDER BY rowid DESC') for r in [get_round(db,row['id'])]]
            sim=data.ROOT/'模拟数据_500人';summary=json.loads((sim/'测算摘要.json').read_text()) if (sim/'测算摘要.json').exists() else None
            research=data.ROOT/'能力模型研究'
            self.send(dict(config=c,configError=error,rounds=rounds,simulationSummary=summary,baseUrl=BASE_URL,paths={'config':str(data.CONFIG),'input':str(data.INPUT),'reports':str(data.EXPORT),'simulation':str(sim)},files={'config':[f.name for f in data.CONFIG.glob('*.csv')],'input':list(data.TABLES),'simulation':[f.name for f in sim.glob('*.csv')],'research':[f.name for f in research.glob('*') if f.suffix in ['.csv','.txt','.xlsx']]}));return
        if p=='/api/admin/file':
            group=query.get('group',['input'])[0];name=query.get('name',[''])[0];folder=data.CONFIG if group=='config' else data.ROOT/'模拟数据_500人' if group=='simulation' else data.ROOT/'能力模型研究' if group=='research' else data.INPUT
            allowed={f.name for f in folder.glob('*') if f.suffix in ['.csv','.txt','.xlsx']} if group in ['config','simulation','research'] else set(data.TABLES)
            if name not in allowed:raise ValueError('文件不在允许范围')
            self.send((folder/name).read_bytes(),content=__import__('mimetypes').guess_type(name)[0] or 'application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+__import__('urllib.parse',fromlist=['quote']).quote(name)});return
        if p=='/api/admin/import' and self.command=='POST':
            b=self.body();files=b.get('files',[])
            if not files or len(files)>24:raise ValueError('请选择CSV文件（最多24份）')
            with LOCK:
                originals={};targets=[]
                try:
                    for item in files:
                        name=item['name'];group=item['group'];folder=data.CONFIG if group=='config' else data.ROOT/'模拟数据_500人' if group=='simulation' else data.INPUT;allowed={f.name for f in folder.glob('*.csv')} if group in ['config','simulation'] else set(data.TABLES)
                        if name not in allowed:raise ValueError('请使用原模板文件名：'+name)
                        dest=folder/name
                        if dest in originals:raise ValueError('重复导入文件：'+name)
                        originals[dest]=dest.read_bytes();content=item['text']
                        if len(content)>10_000_000:raise ValueError('单文件最多10MB')
                        if '\x00' in content:raise ValueError('请使用UTF-8 CSV')
                        temp=dest.with_suffix('.csv.tmp');temp.write_text(content,encoding='utf-8-sig');temp.replace(dest);targets.append(str(dest))
                    data.dataset();auth.accounts()
                    if any(item['group']=='simulation' for item in files):
                        from 生成模拟数据 import load_round_data
                        load_round_data()
                except Exception:
                    for dest,raw in originals.items():dest.write_bytes(raw)
                    raise
                backup=data.RUNTIME/'CSV备份'/datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True)
                for dest,raw in originals.items():
                    group=backup/dest.parent.name;group.mkdir(exist_ok=True);(group/dest.name).write_bytes(raw)
                with data.connect() as db:data.audit(db,'csv-imported',{'files':targets})
            self.send({'ok':True,'message':'CSV已读取并校验；新轮次使用当前配置，历史轮次不变。'});return
        if p=='/api/admin/launch' and self.command=='POST':
            b=self.body()
            with LOCK:
                c=data.dataset();data.validate_launch(c)
                if not str(b.get('name','')).strip():raise ValueError('轮次名称必填')
                deadline=datetime.fromisoformat(b['deadline'])
                if deadline.tzinfo is None or deadline.timestamp()<=time.time():raise ValueError('请设置未来截止时间并含时区')
                id=str(uuid.uuid4());r=dict(id=id,name=b['name'].strip()[:100],createdAt=data.utcnow(),deadline=deadline.isoformat(),status='active',snapshot=c,calibrations={})
                auth.provision([e for e in c['employees'] if e['id'] in {a['raterId'] for a in c['assignments']}])
                with data.connect() as db:
                    db.execute('INSERT INTO rounds(id,json) VALUES(?,?)',(id,json.dumps(r,ensure_ascii=False)))
                    for rater in dict.fromkeys(a['raterId'] for a in c['assignments']):db.execute('INSERT INTO invites(token,round_id,rater_id) VALUES(?,?,?)',(secrets.token_hex(32),id,rater))
                    data.audit(db,'round-launched',{'id':id,'name':r['name'],'fingerprint':c['fingerprint']})
            self.send({'id':id});return
        if p=='/api/admin/round':
            id=query.get('id',[''])[0]
            with data.connect() as db:
                r=get_round(db,id)
                if not r:raise ValueError('轮次不存在')
                invitations=[dict(raterId=i['rater_id'],url=BASE_URL+'/r/'+i['token']) for i in db.execute('SELECT * FROM invites WHERE round_id=?',(id,))]
                rr=get_responses(db,id)
            self.send(dict(round=r,responses=rr,invitations=invitations));return
        if p in ['/api/admin/calibrate','/api/admin/close','/api/admin/reopen'] and self.command=='POST':
            b=self.body()
            with LOCK,data.connect() as db:
                r=get_round(db,b['roundId'])
                if not r:raise ValueError('轮次不存在')
                if p.endswith('calibrate'):
                    if r['revision']!=b.get('revision'):raise ValueError('本轮已更新，请刷新再校准')
                    score=data.num(b.get('score'))
                    if score is None or not 0<=score<=100 or not b.get('evidence','').strip() or not b.get('direction','').strip():raise ValueError('需填写潜力分0-100、目标发展方向和证据')
                    if not any(e['id']==b['employeeId'] for e in r['snapshot']['employees']):raise ValueError('员工不在本轮')
                    old=r['calibrations'].get(b['employeeId']);r['calibrations'][b['employeeId']]=dict(score=score,direction=b['direction'][:300],evidence=b['evidence'][:5000],confirmed=True,at=data.utcnow());data.audit(db,'potential-calibrated',{'round':r['id'],'employee':b['employeeId'],'previous':old,'current':r['calibrations'][b['employeeId']]})
                elif p.endswith('close'):
                    if r['revision']!=b.get('revision'):raise ValueError('轮次已更新，请刷新')
                    r['status']='closed';data.audit(db,'round-closed',{'id':r['id']})
                else:
                    if not open_round(r):raise ValueError('轮次不在开放期')
                    row=db.execute('SELECT * FROM responses WHERE id=? AND round_id=?',(b['responseId'],r['id'])).fetchone()
                    if not row:raise ValueError('评价不存在')
                    data.audit(db,'response-reopened',dict(row));db.execute("UPDATE responses SET status='draft' WHERE id=?",(b['responseId'],));self.send({'ok':True});return
                db.execute('UPDATE rounds SET json=?,revision=revision+1 WHERE id=?',(json.dumps(r,ensure_ascii=False),r['id']))
            self.send({'ok':True});return
        if p.startswith('/report/') or p.startswith('/demo/'):
            demo=p.startswith('/demo/')
            if demo:r,rr=demo_data(full=True)
            else:
                with data.connect() as db:r=get_round(db,query.get('round',[''])[0]);rr=get_responses(db,r['id']) if r else []
                if not r:raise ValueError('轮次不存在')
            if p.endswith('person'):
                default_id=next(iter(a['targetId'] for a in r['snapshot']['assignments']), '') if demo else ''
                id=query.get('employee',[default_id])[0];html=individual_html(r,rr,id,demo);name=id+'_个人报告'
            else:
                dept=query.get('dept',['全部部门'])[0];html=team_html(r,rr,dept,demo);name=dept+'_团队报告'
            save_report(r,name,html,'http://'+self.headers['Host']);self.send(html,content='text/html; charset=utf-8');return
        if p=='/api/admin/team-csv':
            with data.connect() as db:r=get_round(db,query.get('round',[''])[0]);rr=get_responses(db,r['id']) if r else []
            if not r:raise ValueError('轮次不存在')
            if query.get('org',[''])[0]:r=organization.subset(r,query['org'][0])
            t=team(r,rr,query.get('dept',['全部部门'])[0]);s=io.StringIO();w=csv.writer(s);w.writerow(['工号','姓名','部门','能力分','绩效分','潜力分','九宫格','待补事项'])
            def safe(v):return "'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v
            for a in t['reports']:w.writerow([safe(v) for v in [a['employee']['id'],a['employee']['name'],a['employee']['dept'],a['score'],a['performance'],a['potential'],a['box']['name'] if a['box'] else '待落位','；'.join(a['pending'])]])
            self.send(('\ufeff'+s.getvalue()).encode(),content='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=talent-summary.csv'});return
        self.send({'error':'接口不存在'},404)
    def portal_route(self,p):
        a=self.account()
        if p=='/api/portal/tasks':
            tasks=[];seen_simulations=set()
            with data.connect() as db:
                for i in db.execute('SELECT invites.* FROM invites JOIN rounds ON rounds.id=invites.round_id WHERE rater_id=? ORDER BY rounds.rowid DESC',(a['员工编号'],)):
                    r=get_round(db,i['round_id'])
                    if r.get('isSimulation'):
                        if r['name'] in seen_simulations:continue
                        seen_simulations.add(r['name'])
                    if not open_round(r):continue
                    rr=get_responses(db,r['id'],a['员工编号']);assigned=[v for v in r['snapshot']['assignments'] if v['raterId']==a['员工编号']];submitted=sum(v['status']=='submitted' for v in rr)
                    if submitted>=len(assigned):continue
                    tasks.append(dict(name=r['name'],deadline=r['deadline'],open=True,count=len(assigned),submitted=submitted,url='/r/'+i['token']))
            self.send({'account':auth.public(a),'tasks':tasks});return
        if p=='/api/portal/reports':
            if a['角色'] not in ['管理员','领导']:self.send({'error':'没有报告查看权限'},403);return
            result=[]
            with data.connect() as db:
                for row in db.execute('SELECT id FROM rounds ORDER BY rowid DESC'):
                    r=get_round(db,row['id']);ids={v['targetId'] for v in r['snapshot']['assignments']};employees=[{k:e[k] for k in ['id','name','dept']} for e in r['snapshot']['employees'] if e['id'] in ids and auth.can_report(a,e)]
                    allowed_ids={e['id'] for e in employees}
                    organizations=[dict(id=n['id'],name=('　'*depth)+n['name'],kind=n['kind']) for n,depth in organization.ordered(organization.nodes_for(r['snapshot'])) if organization.members(r['snapshot'],n['id']) & allowed_ids]
                    if employees:result.append(dict(id=r['id'],name=r['name'],createdAt=r['createdAt'],isSimulation=bool(r.get('isSimulation')),employees=employees,departments=sorted({e['dept'] for e in employees}),organizations=organizations))
            self.send({'account':auth.public(a),'rounds':result});return
        self.send({'error':'接口不存在'},404)
    def report_route(self,p,query,a):
        if p not in ['/report/person','/report/team']:self.send({'error':'报告不存在'},404);return
        with data.connect() as db:r=get_round(db,query.get('round',[''])[0]);rr=get_responses(db,r['id']) if r else []
        if not r:raise ValueError('轮次不存在')
        allowed=[e for e in r['snapshot']['employees'] if auth.can_report(a,e)];ids={e['id'] for e in allowed}
        if p.endswith('person'):
            id=query.get('employee',[''])[0]
            if id not in ids:self.send({'error':'该员工不在可查看范围'},403);return
            html=individual_html(r,rr,id,bool(r.get('isSimulation')));name=id+'_个人报告'
        else:
            dept=query.get('dept',['全部部门'])[0]
            if dept!='全部部门' and dept not in {e['dept'] for e in allowed}:self.send({'error':'该部门不在可查看范围'},403);return
            if a['角色']=='领导':
                import copy
                r=copy.deepcopy(r);c=r['snapshot'];c['eligibleCandidateIds']=[e['id'] for e in c['employees'] if e.get('status')!='离职'];c['redactedCandidateIds']=[e['id'] for e in c['employees'] if e['id'] not in ids];c['employees']=allowed;c['assignments']=[v for v in c['assignments'] if v['targetId'] in ids];c['performance']=[v for v in c['performance'] if v['employeeId'] in ids]
                c['successions']=[{**v,**({} if v['candidateId'] in ids else dict(hasEvidence=bool(v['evidence']),evidence='',gap='',action=''))} for v in c['successions'] if v['dept'] in {e['dept'] for e in allowed}]
            org=query.get('org',[''])[0]
            if not org and a['角色']=='领导' and dept=='全部部门':
                departments={e['dept'] for e in allowed}
                if len(departments)==1:
                    node=next((n for n in organization.nodes_for(r['snapshot']) if n['kind']=='部门' and n['dept'] in departments),None)
                    if node:org=node['id']
                else:r={**r,'reportScopeLabel':'授权组织'}
            if org:
                if not organization.members(r['snapshot'],org):self.send({'error':'该组织不在可查看范围'},403);return
                r=organization.subset(r,org);dept='全部部门'
            html=team_html(r,rr,dept,bool(r.get('isSimulation')));name=r.get('organizationScope',{}).get('name',dept)+'_团队报告'
        if a['角色']=='管理员':save_report(r,name,html,BASE_URL if BASE_URL.startswith('https://') else 'http://'+self.headers['Host'])
        self.send(html,content='text/html; charset=utf-8',headers={'X-Frame-Options':'SAMEORIGIN'})
    def review_route(self,p):
        parts=p.strip('/').split('/');token=parts[2] if len(parts)>2 else '';action=parts[3] if len(parts)>3 else ''
        if len(token)!=64 or any(c not in '0123456789abcdef' for c in token):self.send({'error':'链接无效'},404);return
        with (LOCK if self.command=='POST' else nullcontext()),data.connect() as db:
            i=db.execute('SELECT * FROM invites WHERE token=?',(token,)).fetchone()
            if not i:self.send({'error':'链接无效或已失效'},404);return
            if self.account()['员工编号']!=i['rater_id']:self.send({'error':'该评分链接不属于当前账号'},403);return
            r=get_round(db,i['round_id']);raters={e['id']:e for e in r['snapshot']['employees']}
            if action=='verify' and self.command=='POST':
                b=self.body();a=db.execute('SELECT * FROM attempts WHERE token=?',(token,)).fetchone()
                if a and a['until']>time.time() and a['count']>=10:self.send({'error':'核验次数过多，请15分钟后重试'},429);return
                e=raters[i['rater_id']]
                if str(b.get('id','')).strip()!=e['id'] or str(b.get('name','')).strip()!=e['name']:
                    count=a['count']+1 if a and a['until']>time.time() else 1;db.execute('INSERT INTO attempts VALUES(?,?,?) ON CONFLICT(token) DO UPDATE SET count=excluded.count,until=excluded.until',(token,count,time.time()+900));self.send({'error':'姓名、工号与专属链接不匹配'},403);return
                if not open_round(r):self.send({'error':'本轮已截止'},403);return
                session=secrets.token_urlsafe(32);db.execute('INSERT INTO sessions VALUES(?,?,?)',(session,token,min(time.time()+604800,datetime.fromisoformat(r['deadline']).timestamp())));db.execute('DELETE FROM attempts WHERE token=?',(token,));self.send(visible(i,r,get_responses(db,r['id'],i['rater_id'])),headers={'Set-Cookie':f'qt_review={session}; HttpOnly; SameSite=Strict; Path=/; Max-Age=604800'});return
            session=db.execute('SELECT id FROM sessions WHERE id=? AND token=? AND expires>?',(self.cookie('qt_review') or '',token,time.time())).fetchone()
            # 登录账号已与邀请评价人工号一致，无需重复填写姓名和工号。
            if self.command=='GET':self.send(visible(i,r,get_responses(db,r['id'],i['rater_id'])));return
            if action!='save':self.send({'error':'接口不存在'},404);return
            if not open_round(r):self.send({'error':'本轮已截止'},403);return
            b=self.body();a=next((a for a in r['snapshot']['assignments'] if a['targetId']==b.get('targetId') and a['raterId']==i['rater_id']),None)
            if not a:self.send({'error':'没有该对象的评价权限'},403);return
            c=r['snapshot'];e=raters[a['targetId']];qq=[q for q in data.questions(c,e) if q['weight']>0];pot=[q for q in c['potentialQuestions'] if q['weight']>0] if a['relation']=='直接上级' else []
            answers={};potential={};submit=b.get('submit') is True
            for items,source,target in [(qq,b.get('answers',{}),answers),(pot,b.get('potential',{}),potential)]:
                for q in items:
                    v=source.get(q['id'])
                    if not v:
                        if submit:raise ValueError(q['name']+'未评分')
                        continue
                    target[q['id']]=data.validate_rating(v,c['defaults'],submit,q['name'])
            id=r['id']+'|'+a['targetId']+'|'+a['raterId'];old=db.execute('SELECT status FROM responses WHERE id=?',(id,)).fetchone()
            if old and old['status']=='submitted':self.send({'error':'已提交不能覆盖，请联系管理员重新开放'},409);return
            value=dict(id=id,roundId=r['id'],targetId=a['targetId'],raterId=a['raterId'],relation=a['relation'],answers=answers,potential=potential)
            db.execute('INSERT INTO responses VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,json=excluded.json,updated=excluded.updated',(id,r['id'],a['targetId'],a['raterId'],'submitted' if submit else 'draft',json.dumps(value,ensure_ascii=False),data.utcnow()));self.send({'ok':True,'status':'submitted' if submit else 'draft'})
def lan_ip():
    try:
        import subprocess
        ip=subprocess.check_output(['/usr/sbin/ipconfig','getifaddr','en0'],stderr=subprocess.DEVNULL,text=True).strip()
        if ip:return ip
    except (OSError,ValueError,__import__('subprocess').CalledProcessError):pass
    try:return socket.gethostbyname(socket.gethostname())
    except OSError:return '127.0.0.1'
def existing_service(port):
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/login',timeout=1) as response:return response.headers.get('Server','').startswith(Handler.server_version)
    except OSError:return False
def main():
    global BASE_URL,ALLOWED_HOSTS
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--host',default='0.0.0.0');parser.add_argument('--base-url',default='');parser.add_argument('--open',action='store_true');args=parser.parse_args()
    if existing_service(args.port):
        url=f'http://127.0.0.1:{args.port}/login';print('系统已在运行：'+url,flush=True)
        if args.open:webbrowser.open(url)
        return
    data.initialize()
    if not auth.path().exists():
        sim=data.ROOT/'模拟数据_500人'/'员工档案.csv';employees=[dict(id=e['员工编号'],name=e['姓名']) for e in data.rows(sim)] if sim.exists() else []
        print('正在创建初始账号，密码仅保存在本机文件…',flush=True);auth.provision(employees,initial=True)
    auth.accounts();ip=lan_ip();BASE_URL=args.base_url.rstrip('/') or f'http://{ip}:{args.port}';ALLOWED_HOSTS={'127.0.0.1','localhost',ip,urlparse(BASE_URL).hostname or ''}
    try:http=ThreadingHTTPServer((args.host,args.port),Handler)
    except OSError:print(f'无法使用端口 {args.port}，请检查已有服务，或用 --port 指定其他端口。',flush=True);return
    http.daemon_threads=True
    print(f'管理端：http://127.0.0.1:{args.port}\n员工链接基址：{BASE_URL}\n配置目录：{data.CONFIG}\n按 Ctrl+C 停止。',flush=True)
    (data.RUNTIME/'服务地址.txt').write_text(f'本机管理端：http://127.0.0.1:{args.port}\n员工链接基址：{BASE_URL}\n服务运行时可在同一局域网访问；公网需服务器、域名与HTTPS。\n',encoding='utf8')
    if args.open:threading.Timer(0.8,lambda:webbrowser.open(f'http://127.0.0.1:{args.port}')).start()
    try:http.serve_forever()
    except KeyboardInterrupt:pass
    finally:http.server_close()
if __name__=='__main__':main()
