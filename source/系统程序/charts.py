"""全部图形由Python生成SVG；无外部JS绘图库，可本地修改颜色、布局与算法。"""
from html import escape
from math import sin, cos, pi
from analysis import BOXES

def svg(w,h,body,label):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}" style="font-family:PingFang SC,Microsoft YaHei,Noto Sans SC,Arial,sans-serif">{body}</svg>'
def text(x,y,s,size=14,color='#596981',anchor='start',weight='normal'):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>'
def nine_box(boxes=None,highlight=None,mode='count',total=None):
    if mode not in ('count','percentage'):raise ValueError('九宫格显示方式不合法')
    if total is None:total=sum(len(cell) for row in boxes for cell in row) if boxes is not None else (1 if highlight else 0)
    colors=[['#f0f3f8','#e8eef9','#e0eaf9'],['#f6f0e3','#e8f0ee','#d9eae3'],['#eef0fb','#e3e9fb','#d2def8']];body=text(16,24,'潜力：上高、下低',13)
    for y in [2,1,0]:
        for x in range(3):
            xx=12+x*162;yy=38+(2-y)*130;sel=highlight and highlight['x']==x and highlight['y']==y
            people=boxes[y][x] if boxes else [];count=len(people) if boxes is not None else (1 if sel else 0)
            body+=f'<rect x="{xx}" y="{yy}" width="151" height="118" rx="10" fill="{colors[y][x]}" stroke="{"#426bd0" if sel else colors[y][x]}" stroke-width="3"/>'
            value=('当前落位' if sel else '') if boxes is None else str(count)+' 人' if mode=='count' else f'{count/total*100:.1f}%' if total else '—'
            body+=text(xx+13,yy+26,BOXES[y][x],14,'#344963')
            number=text(xx+13,yy+68,value,15 if boxes is None else 26,'#426bd0' if sel else '#233a60',weight='bold')
            body+=(f'<a href="#box-{y}-{x}" data-box-open="{y}-{x}" aria-label="查看{escape(BOXES[y][x])}员工名单"><title>{escape(BOXES[y][x])}：{count}人，点击查看员工名单及信息</title>{number}</a>' if boxes is not None else number)
    body+=text(248,450,'绩效：低　　　　　　　　中　　　　　　　　高',13,anchor='middle')
    return svg(510,470,body,'绩效与潜力九宫格 · '+('人数' if mode=='count' else '占纳入盘点人数比例'))
def organization_tree(statistics,interactive=False):
    visible=[s for s in statistics if s['count']>0]
    if not visible:return svg(1060,140,text(530,70,'暂无组织资料',15,anchor='middle'),'组织梯队')
    ids={s['node']['id'] for s in visible};roots=[s for s in visible if s['node']['parent'] not in ids]
    single_level=len(roots)==1 and all(s in roots or s['node']['parent']==roots[0]['node']['id'] for s in visible)
    positions={};body=''
    if len(visible)==1:
        positions[visible[0]['node']['id']]=(230,12,600);height=140
    elif single_level:
        root=roots[0];positions[root['node']['id']]=(305,12,450)
        children=[s for s in visible if s is not root];rows=(len(children)+1)//2;height=138+rows*126
        body+='<path d="M530 112 V '+str(138+(rows-1)*126+52)+'" fill="none" stroke="#cfdaeb" stroke-width="1.6"/>'
        for i,s in enumerate(children):
            x=14 if i%2==0 else 570;y=138+(i//2)*126;positions[s['node']['id']]=(x,y,476)
            body+=f'<path d="M530 {y+52} H{490 if i%2==0 else 570}" fill="none" stroke="#cfdaeb" stroke-width="1.6"/>'
    else:
        depth=min(s['depth'] for s in visible);height=max(140,len(visible)*120+20)
        for i,s in enumerate(visible):positions[s['node']['id']]=(18+(s['depth']-depth)*190,12+i*120,620)
        for s in visible:
            n=s['node'];x,y,_=positions[n['id']]
            if n['parent'] in positions:
                px,py,_=positions[n['parent']];body+=f'<path d="M{px+10} {py+100} V{y+50} H{x}" fill="none" stroke="#cfdaeb" stroke-width="1.6"/>'
    for s in visible:
        n=s['node'];x,y,width=positions[n['id']];color={'公司':'#eaf0fb','部门':'#f1f5fc','团队':'#fafbfe'}.get(n['kind'],'#fafbfe')
        node=f'<rect x="{x}" y="{y}" width="{width}" height="102" rx="9" fill="{color}" stroke="#dce5f1"/>'
        node+=text(x+16,y+25,n['name'][:23],15,'#2c4366',weight='bold')+text(x+width-15,y+25,'查看团队' if interactive and n['kind']=='部门' else n['kind'],11,'#456baf' if interactive else '#5d6f88',anchor='end')
        node+=text(x+16,y+48,f"在岗 {s['count']} · 本级 {s.get('directCount',s['count'])} · 管理者 {s['managers']}",12)
        node+=text(x+16,y+68,f"高潜 {s['highPotential']} · 关键岗位 {s['keyRoles']}",12)
        node+=text(x+16,y+88,f"立即可任 {s['ready']} · 两年内可任（含立即） {s['near']}",12,'#5d6f88')
        body+=(f'<a href="#org-{escape(n["id"])}" data-org-open="{escape(n["id"])}" aria-label="查看{escape(n["name"])}下属团队"><title>查看下属团队</title>{node}</a>' if interactive and n['kind']=='部门' else node)
    return svg(1060,height,body,'公司、部门与团队人才梯队结构图')
def radar(dimensions,target,maximum):
    n=len(dimensions)
    if n<3:return svg(500,350,text(250,170,'有效维度不足，待补评',16,anchor='middle'),'能力雷达待补评')
    cx,cy,R=250,175,108
    def pos(i,v):return (cx+sin(i*2*pi/n)*R*v/maximum,cy-cos(i*2*pi/n)*R*v/maximum)
    def points(vals):return ' '.join(f'{x:.2f},{y:.2f}' for i,v in enumerate(vals) for x,y in [pos(i,v)])
    body=''
    for f in [.25,.5,.75,1]:body+=f'<polygon points="{points([maximum*f]*n)}" fill="none" stroke="#dce3ee"/>'
    for i,d in enumerate(dimensions):
        x,y=pos(i,maximum);lx,ly=pos(i,maximum*1.32)
        body+=f'<line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="#dce3ee"/>'+text(lx,ly,d['name'],14,anchor='middle')
    body+=f'<polygon points="{points([target]*n)}" fill="none" stroke="#7586a0" stroke-dasharray="5 4"/>'
    for key,color,fill in [('self','#7486b0','#7486b011'),('other','#426bd0','#426bd033')]:
        if all(d[key] is not None for d in dimensions):body+=f'<polygon points="{points([d[key] for d in dimensions])}" fill="{fill}" stroke="{color}" stroke-width="2.5"/>'
    body+=text(250,345,'蓝线：他评　灰蓝线：自评　虚线：岗位目标',13,anchor='middle')
    return svg(500,375,body,'能力雷达，自评、他评与岗位目标')
def bars(values,label,color='#5579cc'):
    entries=list(values.items());h=max(90,52+len(entries)*40);maxv=max(values.values(),default=1) or 1;body=''
    for i,(name,v) in enumerate(entries):
        y=28+i*40;body+=text(8,y+5,name,14)+f'<rect x="155" y="{y-11}" width="260" height="18" rx="5" fill="#eef2f8"/><rect x="155" y="{y-11}" width="{260*v/maxv}" height="18" rx="5" fill="{color}"/>'+text(438,y+4,v,14)
    if not entries:body=text(20,45,'尚无有效记录',15)
    return svg(490,h,body,label)
def trend(series,label):
    if not series:return svg(550,130,text(20,65,'尚无已确认的可比记录',15),label)
    w,h=550,220;left,right,top,bottom=42,520,22,160;n=len(series);body=''
    for val in [0,50,100]:
        y=bottom-(bottom-top)*val/100;body+=f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="#e6ebf4"/>'+text(30,y+5,val,12,anchor='end')
    coords=[(left+(right-left)*i/max(n-1,1),bottom-(bottom-top)*p['mean']/100) for i,p in enumerate(series)]
    body+=f'<polyline points="{" ".join(f"{x},{y}" for x,y in coords)}" stroke="#426bd0" stroke-width="2.5" fill="none"/>'
    for i,(p,(x,y)) in enumerate(zip(series,coords)):
        body+=f'<circle cx="{x}" cy="{y}" r="4" fill="#426bd0"/>'+text(x,y-10,f"{p['mean']:.1f}",12,anchor='middle')+text(x,190,p['period'],12,anchor='middle')+text(x,208,f"n={p['n']}",11,anchor='middle')
    return svg(w,h,body,label)
