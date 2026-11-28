"""人才统计与建议规则。直接修改本文件可以调整报告计算与组织诊断。"""
from collections import Counter, defaultdict
from datetime import date
from statistics import mean
from decimal import Decimal,ROUND_HALF_UP
from data import ROLES, questions

BOXES=[['重点支持','稳定贡献','专业骨干'],['发展验证','稳健成长','骨干发展'],['潜力待转化','加速培养','重点发展']]
def band(n,cuts):return None if n is None else 0 if n<cuts[0] else 1 if n<cuts[1] else 2
def target_behavior(question,target,defaults):
    field='high' if target>=defaults['levelCuts'][1] else 'mid' if target>=defaults['levelCuts'][0] else 'low'
    return question[field]
def tenure_years(employee,baseline):
    """与填报模板一致，按完整月计算；未填入职日时采用档案司龄。"""
    if employee.get('hireDate'):
        try:
            hired=date.fromisoformat(employee['hireDate']);as_of=date.fromisoformat(baseline)
            if hired>as_of:return None
            months=(as_of.year-hired.year)*12+as_of.month-hired.month-(as_of.day<hired.day)
            return months/12
        except (ValueError,TypeError):return None
    value=employee.get('tenureInput')
    return value if isinstance(value,(int,float)) and not isinstance(value,bool) and value>=0 else None
def displayed_tenure(employee,baseline):
    value=tenure_years(employee,baseline)
    return float(Decimal(str(value)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)) if value is not None else None
def valid(answer,c):
    v=(answer or {}).get('score')
    return isinstance(v,(int,float)) and not isinstance(v,bool) and c['defaults']['ratingMin']<=v<=c['defaults']['ratingMax'] and v==int(v)
def composite_performance(c,history):
    d=c['defaults'];last_year=int(d['perfYear'])
    if 'performanceAnnualWeight' not in d:
        values=[p['score'] for p in history if p['period']=='年度' and p['year']==last_year and p['confirmed'] and p['score'] is not None]
        return dict(score=values[0] if len(values)==1 else None,legacy=True)
    baseline=date.fromisoformat(d['asOfDate']);latest=baseline.year*4+(baseline.month-1)//3-1
    annual_keys=[(y,None) for y in range(last_year-2,last_year+1)]
    quarter_keys=[(idx//4,idx%4+1) for idx in range(latest-3,latest+1)]
    def component(period,keys,weights,minimum):
        records=[]
        for (year,quarter),weight in zip(keys,weights):
            row=next((p for p in history if p['period']==period and p['year']==year and p.get('quarter')==quarter),None)
            score=row['score'] if row and row['confirmed'] and row['score'] is not None else None
            records.append(dict(period=f'{year}年度' if quarter is None else f'{year} Q{quarter}',score=score,weight=weight))
        available=[r for r in records if r['score'] is not None and r['weight']>0];den=sum(r['weight'] for r in available)
        score=sum(r['score']*r['weight'] for r in available)/den if len(available)>=minimum and den else None
        return dict(score=score,available=len(available),expected=len(keys),records=records,coverage=den/100)
    annual=component('年度',annual_keys,d['annualPeriodWeights'],d['minAnnualPeriods'])
    quarter=component('季度',quarter_keys,d['quarterPeriodWeights'],d['minQuarterPeriods'])
    score=(annual['score']*d['performanceAnnualWeight']+quarter['score']*d['performanceQuarterWeight'])/100 if annual['score'] is not None and quarter['score'] is not None else None
    return dict(score=score,level=['低','中','高'][band(score,d['performanceCuts'])] if score is not None else '待补评',annual=annual,quarter=quarter,annualWeight=d['performanceAnnualWeight'],quarterWeight=d['performanceQuarterWeight'],asOfDate=d['asOfDate'],partial=annual['available']<3 or quarter['available']<4,legacy=False)
def individual(round,responses,id):
    c=round['snapshot'];e=next((e for e in c['employees'] if e['id']==id),None)
    if not e:return None
    assignments=[a for a in c['assignments'] if a['targetId']==id]
    if not assignments:return None
    matched={(r['targetId'],r['raterId']):r for r in responses if r['status']=='submitted'}
    submitted=[{**a,'response':matched[(id,a['raterId'])]} for a in assignments if (id,a['raterId']) in matched]
    planned=[role for role in ROLES if any(a['relation']==role for a in assignments)]
    den=sum(c['defaults']['roleWeights'][role] for role in planned)
    role_weights={role:c['defaults']['roleWeights'][role]/den for role in planned}
    qlist=[]
    for q in questions(c,e):
        if q['weight']<=0:continue
        groups={};evidence=[]
        for role in planned:
            observed=[a['response']['answers'].get(q['id']) for a in submitted if a['relation']==role]
            observed=[a for a in observed if valid(a,c)]
            groups[role]=mean(a['score'] for a in observed) if observed else None
            evidence.extend({'relation':role,**a} for a in observed)
        missing=[role for role in planned if role_weights[role]>0 and groups[role] is None]
        score=None if missing else sum((groups[role] or 0)*role_weights[role] for role in planned)
        others=[role for role in planned if role!='本人' and role_weights[role]>0 and groups[role] is not None]
        other_den=sum(role_weights[role] for role in others)
        other=sum(groups[role]*role_weights[role] for role in others)/other_den if other_den else None
        qlist.append({**q,'evidenceGuide':q['evidence'],'score':score,'groups':groups,'self':groups.get('本人'),'other':other,'validCount':len(evidence),'evidence':evidence,'missing':missing})
    complete=len(submitted)==len(assignments) and all(q['score'] is not None for q in qlist)
    score=sum(q['score']*q['weight'] for q in qlist) if complete else None
    dimensions=[]
    for name in dict.fromkeys(q['dimension'] for q in qlist):
        qq=[q for q in qlist if q['dimension']==name];weight=sum(q['weight'] for q in qq)
        dimension={'name':name}
        for key in ['score','self','other']:dimension[key]=sum(q[key]*q['weight'] for q in qq)/weight if all(q[key] is not None for q in qq) else None
        dimensions.append(dimension)
    history=[p for p in c['performance'] if p['employeeId']==id]
    performance_details=composite_performance(c,history);performance=performance_details['score']
    supervisor=next((a for a in submitted if a['relation']=='直接上级'),None)
    pot=supervisor['response'].get('potential',{}) if supervisor else {}
    pp=[q for q in c['potentialQuestions'] if q['weight']>0]
    proposed=sum(pot[q['id']]['score']/c['defaults']['ratingMax']*100*q['weight'] for q in pp) if pp and all(valid(pot.get(q['id']),c) for q in pp) else None
    cal=round.get('calibrations',{}).get(id,{})
    potential=cal.get('score') if cal.get('confirmed') and cal.get('evidence') and cal.get('direction') else None
    x,y=band(performance,c['defaults']['performanceCuts']),band(potential,c['defaults']['potentialCuts'])
    box={'x':x,'y':y,'name':BOXES[y][x]} if x is not None and y is not None else None
    profile=next(p for p in c['profiles'] if p['id']==e['profile']);target=profile['target']
    gaps=sorted([{**q,'priority':(target-q['score'])*q['weight']} for q in qlist if q['score'] is not None and q['score']<target],key=lambda q:-q['priority'])
    strengths=sorted([q for q in qlist if q['score'] is not None and q['score']>=target],key=lambda q:-q['score'])[:3]
    threshold=c['defaults']['disagreementThreshold']/100*c['defaults']['ratingMax']
    disagreements=[q for q in qlist if q['self'] is not None and q['other'] is not None and abs(q['self']-q['other'])>=threshold]
    pending=[]
    if len(submitted)<len(assignments):pending.append(f'{len(assignments)-len(submitted)}份评价未提交')
    if any(q['missing'] for q in qlist):pending.append('部分能力缺少有效类别评分')
    if performance is None:pending.append('近三年年度或最近一年季度绩效有效记录不足')
    if potential is None:pending.append('潜力待独立校准确认')
    suggestions=[]
    for q in gaps[:3]:
        goal=target_behavior(q,target,c['defaults'])
        suggestions.append({'name':q['name'],'score':q['score'],'target':target,'goal':goal,'thirty':'直属上级核实行为事例，选择一个真实工作任务，并明确观察者。','sixty':'在任务中实践，保存'+q['evidenceGuide']+'，每两周反馈一次。','ninety':'由上级和协作者对照同一行为锚点复评，记录结果与继续行动。'})
    tenure=displayed_tenure(e,c['defaults'].get('asOfDate',round['createdAt'][:10]))
    return dict(employee=e,profile=profile,score=score,score100=score/c['defaults']['ratingMax']*100 if score is not None else None,complete=complete,submitted=len(submitted),expected=len(assignments),questions=qlist,dimensions=dimensions,performance=performance,performanceDetails=performance_details,potential=potential,proposed=proposed,calibration=cal,box=box,history=history,target=target,gaps=gaps,strengths=strengths,disagreements=disagreements,pending=pending,roleWeights=role_weights,suggestions=suggestions,tenure=tenure,potentialEvidence=pot)
def team(round,responses,department='全部部门'):
    c=round['snapshot'];employees=[e for e in c['employees'] if e.get('status')!='离职' and (department=='全部部门' or e['dept']==department)];ids={e['id'] for e in employees}
    targets=list(dict.fromkeys(a['targetId'] for a in c['assignments'] if a['targetId'] in ids));reports=[individual(round,responses,id) for id in targets];reports=[r for r in reports if r]
    boxes=[[[] for _ in range(3)] for _ in range(3)]
    for r in reports:
        if r['box']:boxes[r['box']['y']][r['box']['x']].append(r['employee'])
    assigned=[a for a in c['assignments'] if a['targetId'] in ids];done={(r['targetId'],r['raterId']) for r in responses if r['status']=='submitted'}
    submitted=sum((a['targetId'],a['raterId']) in done for a in assigned)
    groups={k:dict(Counter(e.get(k) or '未维护' for e in employees)) for k in ['board','role','grade','degree']}
    tenures=[tenure_years(e,c['defaults'].get('asOfDate',round['createdAt'][:10])) for e in employees]
    groups['tenure']=dict(Counter('未维护或待核实' if value is None else '1年以内' if value<1 else '1年及以上' for value in tenures))
    gaps={}
    for r in reports:
        if not r['complete']:continue
        for q in r['gaps']:
            key=r['profile']['id']+'|'+q['id'];g=gaps.setdefault(key,dict(profile=r['profile']['name'],name=q['name'],count=0,priority=0,goal=target_behavior(q,r['target'],c['defaults']),denominator=sum(x['profile']['id']==r['profile']['id'] and x['complete'] for x in reports)))
            g['count']+=1;g['priority']+=q['priority']
    gaps=sorted(gaps.values(),key=lambda g:-g['priority'])
    succession=[s for s in c['successions'] if department=='全部部门' or s['dept']==department];keys={s['keyRoleId'] for s in succession};emp={e['id']:e for e in c.get('successionPeople',c['employees'])}
    eligible=lambda s:s['confirmed'] and bool(s.get('hasEvidence',s['evidence'])) and s['willing']=='愿意' and (s['candidateId'] in emp and emp[s['candidateId']].get('status')!='离职' or s['candidateId'] in c.get('eligibleCandidateIds',[]))
    ready={s['keyRoleId'] for s in succession if eligible(s) and s['readiness']=='立即可任'}
    near={s['keyRoleId'] for s in succession if eligible(s) and s['readiness'] in ['立即可任','1—2年','1-2年']}
    candidate_roles=defaultdict(set)
    for s in succession:
        if eligible(s):candidate_roles[s['candidateId']].add(s['keyRoleId'])
    conflicts={id:sorted(roles) for id,roles in candidate_roles.items() if len(roles)>1}
    role_stats={role:{'planned':sum(a['relation']==role for a in assigned),'done':sum(a['relation']==role and (a['targetId'],a['raterId']) in done for a in assigned)} for role in ROLES}
    rater_load=Counter(a['raterId'] for a in assigned);manager_span=Counter(e.get('managerId') for e in employees if e.get('managerId'))
    annuals=defaultdict(list);quarters=defaultdict(list)
    for p in c['performance']:
        if p['employeeId'] in ids and p['confirmed'] and p['score'] is not None:
            (annuals if p['period']=='年度' else quarters)[str(p['year']) if p['period']=='年度' else f"{p['year']} Q{p['quarter']}"].append(p['score'])
    annual_series=[{'period':k,'mean':mean(v),'n':len(v)} for k,v in sorted(annuals.items())]
    quarter_series=[{'period':k,'mean':mean(v),'n':len(v)} for k,v in sorted(quarters.items())]
    complete=sum(r['complete'] for r in reports);placed=sum(r['box'] is not None for r in reports)
    diagnoses=[dict(title='评价覆盖',fact=f'{len(reports)}人纳入，{complete}人能力评价完整；回收{submitted}/{len(assigned)}份。',hypothesis='优先核实未交卷和未观察原因，区分观察机会不足与实际能力差距。',action='30天补齐缺失；60天复核标准；90天检查发展任务。'),dict(title='关键岗位接续',fact=f'已登记{len(keys)}个关键岗位，{len(ready)}个有确认且愿意的立即可任候选人，{len(near)}个在两年内有准备人选。' if keys else '关键岗位与候选人尚未维护，不能判断梯队断层。',hypothesis='覆盖率仅针对已登记岗位。九宫格右上角不自动等于可任接班人。',action='由部门负责人确认关键岗位、候选意愿与准备度，安排实践和补位计划。'),dict(title='评价分歧',fact=f"{sum(bool(r['disagreements']) for r in reports)}人存在自评与他评达到配置阈值的差异。",hypothesis='差异可能来自观察范围、任务难度或尺度，需要对照事例核实。',action='组织校准会，先对齐事实，再确定发展任务。')]
    if complete==len(reports):
        diagnoses[0].update(hypothesis='评价回收完整；仍需复核评分尺度和实际观察机会。',action='复核重点分歧，将能力差距转成发展任务并安排跟进。')
    if not any(r['disagreements'] for r in reports):diagnoses[2].update(fact='未发现达到配置阈值的自评与他评差异。',action='抽查评分理解与观察机会，按计划开展反馈。')
    if gaps:diagnoses.insert(1,dict(title='岗位能力缺口',fact=f"{gaps[0]['profile']}的“{gaps[0]['name']}”有{gaps[0]['count']}人低于岗位目标。",hypothesis='可能涉及经验、辅导、职责或流程条件，不能单凭分数判定根因。',action='核实具体任务与差距，安排实践和辅导，再按目标行为复评。'))
    if conflicts:diagnoses.append(dict(title='候选人配置冲突',fact=f'{len(conflicts)}位候选人同时覆盖多个关键岗位。',hypothesis='发生同时补位需求时，名义覆盖率可能高于实际可用能力。',action='明确候选优先岗位，增加替补或跨岗训练，按情景复核覆盖。'))
    if len(reports)<c['defaults']['minGroupSize']:diagnoses.append(dict(title='样本范围',fact=f"盘点人数少于配置的{int(c['defaults']['minGroupSize'])}人参考样本量。",hypothesis='本报告只描述本轮记录，不作统计显著性或全组织推广结论。',action='结合逐人案例与访谈判断，不按小样本排名分配人才标签。'))
    return dict(employees=employees,reports=reports,boxes=boxes,placed=placed,completed=complete,assigned=len(assigned),submitted=submitted,groups=groups,gaps=gaps,successions=succession,keyRoles=len(keys),readyRoles=len(ready),nearRoles=len(near),conflicts=conflicts,roleStats=role_stats,raterLoad=dict(rater_load),managerSpan=dict(manager_span),annualSeries=annual_series,quarterSeries=quarter_series,diagnostics=diagnoses)
