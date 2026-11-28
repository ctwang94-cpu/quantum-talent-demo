"""演示数据只存在内存；绝不写入正式员工CSV或评价数据库。"""
from copy import deepcopy
from data import configuration,questions,utcnow
def demo_data(full=False):
    if full:
        from 生成模拟数据 import load_round_data
        return load_round_data()
    c=deepcopy(configuration());c['employees']=[dict(id=f'DEMO00{i+1}',name=name+'（演示）',dept=dept,profile=profile,board=board,role='一线管理者' if i==3 else '一线员工',degree=degree,grade='演示职级',direction='量子技术',hireDate='2022-03-01',age=32,ageDate='2026-11-27',willing='专业发展',managerId='DEMO004' if i<3 else '',status='在职') for i,(name,dept,profile,board,degree) in enumerate([('林澄','量子研究部','MIDDLE','中台','博士研究生'),('周知','解决方案部','FRONT','前台','硕士研究生'),('许衡','职能支持部','BACK','后台','本科'),('陈远','量子研究部','MGR','中台','博士研究生')])]
    c['assignments']=[a for i,e in enumerate(c['employees'][:3]) for a in [dict(targetId=e['id'],raterId=e['id'],relation='本人'),dict(targetId=e['id'],raterId='DEMO004',relation='直接上级'),dict(targetId=e['id'],raterId=c['employees'][(i+1)%3]['id'],relation='平级')]]
    c['performance']=[dict(employeeId=e['id'],period=period,year=year,quarter=q,grade=grade,label=label,score=score,confirmed=True,scheme='演示') for i,e in enumerate(c['employees'][:3]) for period,year,q,grade,label,score in [('年度',2024,None,'B','称职',70+i*5),('年度',int(c['defaults']['perfYear']),None,['A','B','C'][i],['优秀','称职','基本称职'][i],[95,75,50][i]),('季度',2025,4,'B+','良好',85-i*3),('季度',2026,1,'B+','良好',85-i*3),('季度',2026,2,'B+','良好',85-i*3),('季度',2026,3,'B+','良好',85-i*3)]]
    c['successions']=[dict(keyRoleId='DEMO-K1',roleName='科研项目负责人（演示）',dept='量子研究部',incumbentId='DEMO004',candidateId='DEMO001',readiness='1—2年',willing='愿意',evidence='虚构：有跨任务实践与同行复核记录。',gap='需要更大范围协作实践。',action='承担一项跨学科项目。',owner='演示负责人',checkDate='2027-03-01',confirmed=True)]
    r=dict(id='DEMO',name='虚构演示盘点',createdAt=utcnow(),deadline='2099-01-01T00:00:00+08:00',status='active',revision=1,snapshot=c,calibrations={e['id']:dict(score=[88,72,86][i],direction='专业发展（演示）',evidence='此为虚构的潜力证据。',confirmed=True) for i,e in enumerate(c['employees'][:3])})
    responses=[]
    for i,a in enumerate(c['assignments']):
        e=next(e for e in c['employees'] if e['id']==a['targetId'])
        responses.append(dict(id='DEMO-'+str(i),roundId='DEMO',**a,status='submitted',answers={q['id']:dict(score=[5,7,8,9,6][(i+j)%5],evidence='虚构事例：明确任务前提，采取行动，保存验证结果。') for j,q in enumerate(questions(c,e))},potential={q['id']:dict(score=8,evidence='虚构事例：在新任务中调整方法，取得可验证的结果。') for q in c['potentialQuestions']}))
    return r,responses
