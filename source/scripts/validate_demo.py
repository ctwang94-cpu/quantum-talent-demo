"""校验静态报告、下载文件、模型数据与敏感文件排除。"""
import json,re,zipfile
from html import unescape
from pathlib import Path
from urllib.parse import urlparse,unquote
ROOT=Path(__file__).resolve().parent.parent;DIST=ROOT/'dist'
d=json.loads((DIST/'data.json').read_text());assert len(d['employees'])==499 and len(d['models'])==4
assert len(list((DIST/'reports/people').glob('*.html')))==499
assert len(d['organization'])==82
for m in d['models']:
    assert len(m['questions'])==8 and abs(sum(q['weight'] for q in m['questions'])-1)<1e-8
missing=[];checked=0
for f in DIST.rglob('*.html'):
    text=f.read_text()
    assert 'http://127.0.0.1' not in text and '192.168.' not in text,f
    assert '/report/person?' not in text and '/demo/person?' not in text,f
    for url in re.findall(r'(?:href|src)="([^\"]+)"',text):
        url=unescape(url);parts=urlparse(url)
        if parts.scheme or not parts.path or parts.path.startswith('data:'):continue
        target=DIST/unquote(parts.path).lstrip('/') if parts.path.startswith('/') else f.parent/unquote(parts.path)
        if not target.exists():missing.append((str(f.relative_to(DIST)),url))
        checked+=1
assert not missing,missing[:10]
with zipfile.ZipFile(DIST/'downloads/quantum-talent-source.zip') as archive:
    names=archive.namelist()
    forbidden=['08_账号权限.csv','登录账号_本机保存.csv','talent.sqlite3','评分链接.csv','四类试填入口.csv','测算摘要.json']
    assert not any(any(part in name for part in forbidden) for name in names)
    assert not any(name.startswith(('运行数据/','报告导出/','.git/','.build/')) for name in names)
for name in ['01_员工档案与绩效.xlsx','02_四类能力模型与权重.xlsx','03_评价关系与梯队维护.xlsx','企业访谈与模型验证.xlsx']:
    assert (DIST/'downloads'/name).exists()
print(json.dumps({'peopleReports':499,'organizationScopes':82,'models':4,'localLinksChecked':checked,'missingLinks':0,'sourceArchive':'no local accounts, database or invitations'},ensure_ascii=False))
