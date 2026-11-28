"""读取可修改CSV，在500人合成数据副本上比较参数；不修改系统配置、正式数据或轮次。

运行：python3 系统程序/参数敏感性测算.py
场景：能力模型研究/参数敏感性场景.csv；留空的参数沿用当前系统CSV。
结果：模拟数据_500人/参数敏感性结果.csv。
"""
import copy,csv
import data
from analysis import team,band
from 生成模拟数据 import load_round_data,FOLDER

SCENARIOS=data.ROOT/'能力模型研究/参数敏感性场景.csv'
PARAMETERS={
 '年度占比':'performanceAnnualWeight','季度占比':'performanceQuarterWeight',
 '绩效低中分界':('performanceCuts',0),'绩效中高分界':('performanceCuts',1),
 '潜力低中分界':('potentialCuts',0),'潜力中高分界':('potentialCuts',1),
}
ROLE_FIELDS={'上级权重':'直接上级','平级权重':'平级','本人权重':'本人','下级权重':'下级'}
def read_scenarios():
 with SCENARIOS.open(encoding='utf-8-sig',newline='') as file:rows=list(csv.DictReader(file))
 ids=[r['场景ID'] for r in rows]
 if not ids or any(not id for id in ids) or len(ids)!=len(set(ids)):raise ValueError('场景ID不能为空或重复')
 return rows
def scenario_round(original,scenario):
 r=copy.deepcopy(original);c=r['snapshot'];d=c['defaults']
 for field,key in PARAMETERS.items():
  value=data.num(scenario.get(field))
  if value is None:continue
  if isinstance(key,tuple):d[key[0]][key[1]]=value
  else:d[key]=value
 for field,role in ROLE_FIELDS.items():
  value=data.num(scenario.get(field))
  if value is not None:d['roleWeights'][role]=value/100
 strategy=scenario.get('能力项权重方式','当前') or '当前'
 if strategy not in ['当前','等权']:raise ValueError('能力项权重方式只能是当前或等权')
 if strategy=='等权':
  for profile in c['profiles']:
   active=[key for key,weight in profile['weights'].items() if weight>0]
   profile['weights']={key:1/len(active) if key in active else 0 for key in profile['weights']}
 shift=data.num(scenario.get('潜力校准平移'),0)
 for cal in r['calibrations'].values():
  if cal.get('score') is not None:cal['score']=max(0,min(100,cal['score']+shift))
 data.validate_model(c);data.validate_launch(c)
 return r
def box_key(report):
 return (report['box']['x'],report['box']['y']) if report['box'] else None
def grade_changes(comparisons,base_defaults,scenario_defaults,key,cuts):
 return sum(band(a[key],base_defaults[cuts])!=band(b[key],scenario_defaults[cuts]) for a,b in comparisons)
def calculate():
 original,responses=load_round_data();baseline=team(original,responses);base={r['employee']['id']:r for r in baseline['reports']}
 output=[]
 for scenario in read_scenarios():
  r=scenario_round(original,scenario);t=team(r,responses);reports=t['reports'];comparisons=[(base[v['employee']['id']],v) for v in reports]
  deltas=[abs(a['score']-b['score']) for a,b in comparisons if a['score'] is not None and b['score'] is not None]
  row={
   '场景ID':scenario['场景ID'],'场景名称':scenario['场景名称'],'纳入人数':len(reports),'九宫格落位人数':t['placed'],
   '待落位人数':len(reports)-t['placed'],'落位变化人数':sum(box_key(a)!=box_key(b) for a,b in comparisons),
   '绩效档位变化人数':grade_changes(comparisons,original['snapshot']['defaults'],r['snapshot']['defaults'],'performance','performanceCuts'),
   '潜力档位变化人数':grade_changes(comparisons,original['snapshot']['defaults'],r['snapshot']['defaults'],'potential','potentialCuts'),
   '能力评分变化人数':sum(delta>1e-9 for delta in deltas),'能力平均绝对变化':round(sum(deltas)/len(deltas),3) if deltas else '',
   '能力最大绝对变化':round(max(deltas),3) if deltas else '',
   '能力达到目标人数':sum(v['score'] is not None and v['score']>=v['target'] for v in reports),
   '关键岗位数':t['keyRoles'],'立即可任覆盖岗位数':t['readyRoles'],'备注':scenario.get('说明',''),
  }
  for y in [2,1,0]:
   for x in range(3):row[f'潜力{y+1}_绩效{x+1}人数']=len(t['boxes'][y][x])
  output.append(row)
 dest=FOLDER/'参数敏感性结果.csv'
 with dest.open('w',encoding='utf-8-sig',newline='') as file:
  writer=csv.DictWriter(file,fieldnames=list(output[0]));writer.writeheader();writer.writerows(output)
 return output
if __name__=='__main__':
 results=calculate()
 print(f'已完成 {len(results)} 个场景；仅使用合成数据副本，未改动配置或轮次。')
 print('结果：'+str(FOLDER/'参数敏感性结果.csv'))
