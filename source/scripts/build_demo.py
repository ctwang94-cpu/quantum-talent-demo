"""用本地Python计算和绘图生成免费静态演示，不包含真实员工及本机账号。"""
import html,json,re,shutil,sys,zipfile
from pathlib import Path
from urllib.parse import urlparse,parse_qs
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'系统程序'))
import data,organization
from 生成模拟数据 import load_round_data
from analysis import individual,team
from reports import individual_html,team_html

def report_links(content):
    def replace(match):
        query=parse_qs(urlparse(html.unescape(match[1])).query)
        employee=query.get('employee',[''])[0]
        return 'href="/reports/people/'+employee+'.html"'
    return re.sub(r'href="(/(?:report|demo)/person[^\"]*)"',replace,content)

def build():
    r,responses=load_round_data();c=r['snapshot'];t=team(r,responses)
    assert len(c['employees'])==500 and len(c['profiles'])==4 and len(c['items'])==32
    assert all(e['id'].startswith('SIM') and '模拟' in e['name'] for e in c['employees'])
    dist=ROOT/'dist'
    if dist.exists():shutil.rmtree(dist)
    shutil.copytree(ROOT/'web',dist)
    (dist/'reports/people').mkdir(parents=True);(dist/'reports/teams').mkdir(parents=True)
    people=[]
    for person in t['reports']:
        e=person['employee'];output=dist/'reports/people'/(e['id']+'.html')
        output.write_text(report_links(individual_html(r,responses,e['id'],True)),encoding='utf8')
        people.append({**{k:e.get(k,'') for k in ['id','name','dept','job','profile','orgId']},'score':person['score'],'performance':person['performance'],'potential':person['potential'],'box':person['box']['name'] if person['box'] else '待落位','report':'/reports/people/'+e['id']+'.html'})
    (dist/'reports/teams/all.html').write_text(report_links(team_html(r,responses,'全部部门',True)),encoding='utf8')
    scopes=[dict(id='',name='全公司',kind='公司',report='/reports/teams/all.html')]
    for node,depth in organization.ordered(organization.nodes_for(c)):
        if node['kind']=='公司' or not organization.members(c,node['id']):continue
        scope=organization.subset(r,node['id'])
        name=node['id']+'.html';(dist/'reports/teams'/name).write_text(report_links(team_html(scope,responses,'全部部门',True)),encoding='utf8')
        scopes.append(dict(id=node['id'],name=node['name'],kind=node['kind'],depth=depth,dept=node['dept'],report='/reports/teams/'+name))
    models=[{**p,'questions':data.questions(c,{'profile':p['id']})} for p in c['profiles']]
    package={'asOfDate':c['defaults']['asOfDate'],'version':c['version'],'employees':people,'organization':scopes,'models':models,'defaults':c['defaults'],'metrics':{'employees':500,'targets':len(people),'completed':t['completed'],'placed':t['placed'],'pending':len(people)-t['placed'],'departments':len({e['dept'] for e in c['employees']}),'teams':sum(n['kind']=='团队' for n in c['organization'])}}
    (dist/'data.json').write_text(json.dumps(package,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    downloads=dist/'downloads';downloads.mkdir()
    for source in (ROOT/'系统配置').glob('*.csv'):
        assert source.name!='08_账号权限.csv';shutil.copy2(source,downloads/source.name)
    for source in (ROOT/'templates').glob('*.xlsx'):shutil.copy2(source,downloads/source.name)
    shutil.copy2(ROOT/'能力模型研究/企业访谈问题与答案.csv',downloads/'企业访谈问题与答案.csv')
    shutil.copy2(ROOT/'能力模型研究/研究摘要与建模方法.txt',downloads/'研究摘要与建模方法.txt')
    # 发布源代码中仅包含明确允许的目录；不打包账号、数据库或任何邀请token。
    with zipfile.ZipFile(downloads/'quantum-talent-source.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for folder in ['系统程序','系统配置','数据文件','模拟数据_500人','能力模型研究','templates','web','scripts','.github']:
            for source in (ROOT/folder).rglob('*'):
                if not source.is_file() or '__pycache__' in source.parts:continue
                if source.name in ['08_账号权限.csv','评分链接.csv','四类试填入口.csv','测算摘要.json']:continue
                archive.write(source,source.relative_to(ROOT))
        for name in ['README.md','.gitignore','.dockerignore','Dockerfile','compose.yaml','四类能力模型说明.txt']:
            archive.write(ROOT/name,name)
    (dist/'robots.txt').write_text('User-agent: *\nDisallow: /\n',encoding='utf8')
    print(json.dumps({'employees':500,'reports':len(people),'organizationReports':len(scopes),'models':len(models),'files':sum(f.is_file() for f in dist.rglob('*'))},ensure_ascii=False))
if __name__=='__main__':build()
