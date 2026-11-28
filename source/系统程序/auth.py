"""账号权限由CSV维护；密码仅存加盐哈希，会话在重启、禁用或权限修改后失效。"""
import csv,hashlib,hmac,json,secrets,time
from pathlib import Path
import data

FIELDS=['账号','姓名','员工编号','角色','启用','可查看部门','密码哈希']
ROLES=['管理员','领导','用户']
SESSIONS={};ATTEMPTS={}
def path():return data.CONFIG/'08_账号权限.csv'
def password_hash(password):
    salt=secrets.token_hex(16);iterations=600000
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),iterations).hex()
    return f'pbkdf2_sha256${iterations}${salt}${digest}'
def verify(password,encoded):
    try:
        kind,count,salt,digest=encoded.split('$')
        if kind!='pbkdf2_sha256' or not 100000<=int(count)<=2000000:return False
        actual=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),int(count)).hex()
        return hmac.compare_digest(actual,digest)
    except (ValueError,TypeError):return False
def accounts():
    if not path().exists():return []
    with path().open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=FIELDS:raise ValueError('账号权限CSV表头不正确')
        result=[{k:(v or '').strip() for k,v in row.items()} for row in reader if row.get('账号')]
    validate_accounts(result)
    return result
def validate_accounts(result):
    names=set()
    for row in result:
        if row['账号'] in names:raise ValueError('账号重复：'+row['账号'])
        names.add(row['账号'])
        if row['角色'] not in ROLES or row['启用'] not in ['是','否']:raise ValueError('账号角色或启用状态不正确')
        if row['角色']!='管理员' and not row['员工编号']:raise ValueError('用户和领导账号必须绑定员工编号')
        if row['启用']=='是' and not row['密码哈希'].startswith('pbkdf2_sha256$'):raise ValueError('启用账号需要有效密码哈希，请使用管理账号.py设置密码')
    if result and not any(a['角色']=='管理员' and a['启用']=='是' for a in result):raise ValueError('至少保留一个启用的管理员账号')
    return result
def save_accounts(rows):
    validate_accounts(rows)
    path().parent.mkdir(parents=True,exist_ok=True)
    temp=path().with_suffix('.csv.tmp')
    with temp.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
    temp.chmod(0o600);temp.replace(path())
def signature(account):return hashlib.sha256(json.dumps(account,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def current(token):
    session=SESSIONS.get(token)
    if not session or session['expires']<=time.time():return None
    a=next((a for a in accounts() if a['账号']==session['account']),None)
    return a if a and a['启用']=='是' and signature(a)==session['signature'] else None
def login(username,password,portal,address):
    key=(address,username);now=time.time();attempt=ATTEMPTS.get(key,(0,0))
    if attempt[1]>now and attempt[0]>=10:raise ValueError('登录失败次数过多，请15分钟后重试')
    a=next((a for a in accounts() if a['账号']==username),None)
    valid=a and a['启用']=='是' and ((portal=='admin' and a['角色']=='管理员') or (portal=='user' and a['角色'] in ['用户','领导']))
    if not valid or not verify(password,a['密码哈希']):
        ATTEMPTS[key]=(attempt[0]+1 if attempt[1]>now else 1,now+900)
        return None,None
    ATTEMPTS.pop(key,None);token=secrets.token_urlsafe(32)
    SESSIONS[token]=dict(account=a['账号'],signature=signature(a),expires=now+28800)
    return token,a
def can_report(a,e):return bool(a and (a['角色']=='管理员' or a['角色']=='领导' and (a['可查看部门']=='*' or e.get('dept') in {v.strip() for v in a['可查看部门'].split('|') if v.strip()})))
def public(a):return {k:a[k] for k in ['账号','姓名','员工编号','角色','可查看部门']}
def provision(employees=(),initial=False):
    """为新评价人创建账号；初始密码仅写入本机受限文件，不回传普通用户。"""
    existing=accounts();names={a['账号'] for a in existing};bound={a['员工编号'] for a in existing if a['员工编号']};created=[]
    def add(username,name,employee,role,scope=''):
        password=secrets.token_urlsafe(12)
        existing.append(dict(zip(FIELDS,[username,name,employee,role,'是',scope,password_hash(password)])))
        names.add(username);bound.add(employee);created.append([username,name,employee,role,password])
    if initial and not existing:add('admin','系统管理员','','管理员','*')
    for e in employees:
        if e['id'] in bound:continue
        username=e['id']
        if username in names:raise ValueError('账号名称已存在且绑定其他工号：'+username)
        role='领导' if initial and e['id']=='SIM0001' else '用户'
        add(username,e['name'],e['id'],role,'*' if role=='领导' else '')
    if created:
        save_accounts(existing)
        dest=data.RUNTIME/'登录账号_本机保存.csv';dest.parent.mkdir(parents=True,exist_ok=True)
        new=not dest.exists()
        with dest.open('a',encoding='utf-8-sig' if new else 'utf8',newline='') as f:
            w=csv.writer(f)
            if new:w.writerow(['账号','姓名','员工编号','角色','初始密码'])
            w.writerows(created)
        dest.chmod(0o600)
    return len(created)
