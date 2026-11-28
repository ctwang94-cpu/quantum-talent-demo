"""公司—部门—团队结构、组织范围与梯队统计；组织ID与人员归属均读取CSV。"""
import copy,csv,math
from collections import defaultdict
from pathlib import Path

FIELDS=['组织单元ID','组织名称','上级组织ID','组织类型','部门名称','负责人工号','排序']
def load(file,employees,read_rows):
    nodes=[]
    for r in read_rows(file) if file.exists() else []:
        try:order=float(r['排序'] or 0)
        except ValueError:raise ValueError(r['组织单元ID']+'：组织排序请填写整数') from None
        if not math.isfinite(order) or order!=int(order):raise ValueError(r['组织单元ID']+'：组织排序请填写整数')
        nodes.append(dict(id=r['组织单元ID'],name=r['组织名称'],parent=r['上级组织ID'],kind=r['组织类型'],dept=r['部门名称'],manager=r['负责人工号'],order=int(order)))
    if not nodes:return []
    by_id={n['id']:n for n in nodes};emp={e['id'] for e in employees}
    if len(by_id)!=len(nodes) or any(not n['id'] or not n['name'] for n in nodes):raise ValueError('组织编号、名称必填且编号不能重复')
    if sum(not n['parent'] for n in nodes)!=1:raise ValueError('组织结构须有且仅有一个公司根节点')
    if any((not n['parent'])!=(n['kind']=='公司') for n in nodes):raise ValueError('公司须为唯一根节点，其他组织需填写上级')
    for n in nodes:
        if n['kind'] not in ['公司','部门','团队']:raise ValueError('组织类型须为公司、部门或团队')
        if n['parent'] and n['parent'] not in by_id:raise ValueError('组织上级不存在：'+n['id'])
        if n['kind'] in ['部门','团队'] and not n['dept']:raise ValueError(n['id']+'：请填写所属部门名称')
        if n['kind']=='团队' and by_id[n['parent']]['kind']=='公司':raise ValueError(n['id']+'：团队须归属部门或上级团队')
        if n['manager'] and n['manager'] not in emp:raise ValueError('组织负责人不存在：'+n['id'])
        seen=set();cursor=n
        while cursor:
            if cursor['id'] in seen:raise ValueError('组织结构存在循环：'+n['id'])
            seen.add(cursor['id']);cursor=by_id.get(cursor['parent'])
    for e in employees:
        node=by_id.get(e.get('orgId'))
        if not node:raise ValueError(e['id']+'：请填写有效组织单元ID')
        if node['dept'] and node['dept']!=e['dept']:raise ValueError(e['id']+'：组织归属与部门不一致')
    return nodes
def nodes_for(c):
    if c.get('organization'):return c['organization']
    return [dict(id='ROOT',name='量子科技',parent='',kind='公司',dept='',manager='',order=0)]+[dict(id='DEPT:'+d,name=d,parent='ROOT',kind='部门',dept=d,manager='',order=i+1) for i,d in enumerate(dict.fromkeys(e['dept'] for e in c['employees']))]
def descendants(nodes,id):
    result={id}
    for _ in nodes:
        added={n['id'] for n in nodes if n['parent'] in result}
        if added<=result:break
        result|=added
    return result
def members(c,id):
    nodes=nodes_for(c);by_id={n['id']:n for n in nodes}
    if id not in by_id:raise ValueError('组织单元不存在')
    if not c.get('organization'):return {e['id'] for e in c['employees'] if id=='ROOT' or e['dept']==by_id[id]['dept']}
    ids=descendants(nodes,id);return {e['id'] for e in c['employees'] if e.get('orgId') in ids}
def ordered(nodes):
    children=defaultdict(list)
    for n in nodes:children[n['parent']].append(n)
    result=[]
    def walk(parent,depth):
        for n in sorted(children[parent],key=lambda n:(n['order'],n['id'])):result.append((n,depth));walk(n['id'],depth+1)
    walk('',0);return result
def subset(round,id):
    c=round['snapshot'];ids=members(c,id);n=next(n for n in nodes_for(c) if n['id']==id)
    r=copy.deepcopy(round);c=r['snapshot'];c['employees']=[e for e in c['employees'] if e['id'] in ids];c['assignments']=[a for a in c['assignments'] if a['targetId'] in ids];c['performance']=[p for p in c['performance'] if p['employeeId'] in ids]
    c['successionPeople']=round['snapshot'].get('successionPeople',round['snapshot']['employees'])
    c['successions']=[s for s in c['successions'] if s['incumbentId'] in ids or not s['incumbentId'] and s['dept']==n['dept'] and n['kind']=='部门']
    # 继任人选可能来自其他团队；保留已授权的候选背景，结构人数只用当前组织成员。
    c['organization']=nodes_for(round['snapshot']);r['organizationScope']=dict(id=id,name=n['name']);return r
def statistics(c,reports):
    nodes=nodes_for(c);result=[];targets={r['employee']['id']:r for r in reports};employees={e['id']:e for e in c['employees'] if e.get('status')!='离职'}
    for n,depth in ordered(nodes):
        ids=members(c,n['id']) & employees.keys();rr=[targets[id] for id in ids if id in targets]
        successions=[s for s in c['successions'] if s['incumbentId'] in ids or not s['incumbentId'] and n['kind']!='团队' and s['dept'] in {employees[id]['dept'] for id in ids}]
        candidates={e['id']:e for e in c.get('successionPeople',c['employees'])}
        eligible=lambda s:s['confirmed'] and s['willing']=='愿意' and bool(s.get('hasEvidence',s['evidence'])) and (s['candidateId'] in candidates and candidates[s['candidateId']].get('status')!='离职' or s['candidateId'] in c.get('eligibleCandidateIds',[]))
        ready={s['keyRoleId'] for s in successions if eligible(s) and s['readiness']=='立即可任'}
        near={s['keyRoleId'] for s in successions if eligible(s) and s['readiness'] in ['立即可任','1—2年','1-2年']}
        direct=sum(employees[id].get('orgId')==n['id'] for id in ids) if c.get('organization') else len(ids) if n['kind']=='部门' else 0
        result.append(dict(node=n,depth=depth,count=len(ids),directCount=direct,targets=len(rr),managers=sum(employees[id].get('role')=='一线管理者' for id in ids),highPotential=sum(r['potential'] is not None and r['potential']>=c['defaults']['potentialCuts'][1] for r in rr),ready=len(ready),near=len(near),keyRoles=len({s['keyRoleId'] for s in successions})))
    return result
def seed_simulation(folder,read_rows):
    """只为已有合成员工补全演示组织；存在组织CSV时绝不覆盖手工维护的结构。"""
    folder=Path(folder)
    if (folder/'组织结构.csv').exists():return
    employees=read_rows(folder/'员工档案.csv');nodes=[dict(zip(FIELDS,['SIM-ROOT','量子科技','', '公司','','SIM0001',0]))]
    for i,dept in enumerate(dict.fromkeys(e['部门名称'] for e in employees)):
        people=[e for e in employees if e['部门名称']==dept];managers=[e for e in people if e['管理角色']=='一线管理者'];staff=[e for e in people if e['管理角色']!='一线管理者'];did=f'SIM-D{i:02d}'
        nodes.append(dict(zip(FIELDS,[did,dept,'SIM-ROOT','部门',dept,managers[0]['员工编号'] if managers else '',i+1])))
        for e in people:e['组织单元ID']=did
        if not staff:continue
        leads=managers[1:] if len(managers)>1 else [];count=len(leads) if leads else max(2,math.ceil(len(staff)/12))
        for j in range(count):
            tid=did+f'-T{j+1:02d}';lead=leads[j] if leads else managers[0] if managers else None
            nodes.append(dict(zip(FIELDS,[tid,f'{dept}第{j+1}团队',did,'团队',dept,lead['员工编号'] if lead else '',j+1])))
            if leads:lead['组织单元ID']=tid
            for k,e in enumerate(staff):
                if leads and e['直属上级编号']==lead['员工编号'] or not leads and k%count==j:e['组织单元ID']=tid
    def write(name,fields,rows):
        with (folder/name).open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    write('组织结构.csv',FIELDS,nodes);write('员工档案.csv',list(employees[0]),employees)
