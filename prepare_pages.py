"""把Python构建的演示适配到GitHub Pages项目路径。只处理合成演示输出。"""
import argparse,json,re,zipfile
from pathlib import Path

def prepare(source,output,base):
    source=Path(source).resolve();output=Path(output).resolve()
    if not re.fullmatch(r'/[A-Za-z0-9_-]+',base):raise ValueError('base-path应为/repository-name')
    sample=json.loads((source/'data.json').read_text())
    assert all(e['id'].startswith('SIM') and '模拟' in e['name'] for e in sample['employees'])
    count=0
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for file in source.rglob('*'):
            if not file.is_file():continue
            relative=file.relative_to(source).as_posix()
            if relative=='downloads/quantum-talent-source.zip':continue
            content=file.read_bytes()
            if file.suffix in ['.html','.js','.css','.json']:
                text=content.decode('utf8')
                text=text.replace('href="/downloads/quantum-talent-source.zip" download>下载ZIP','href="https://github.com/ctwang94-cpu/quantum-talent-demo" target="_blank" rel="noopener">查看GitHub')
                text=text.replace('完整Python系统与网页源码','演示项目与发布文件').replace('下载可修改模型、模板与Python源码。','下载模型、参数和数据模板。')
                text=re.sub(r'''(["'])(/(?:reports/|downloads/|data\.json|site\.js|site\.css))''',lambda m:m[1]+base+m[2],text)
                text=text.replace('href="/"','href="'+base+'/"')
                content=text.encode('utf8')
            archive.writestr(relative,content);count+=1
        archive.writestr('.nojekyll','')
    with zipfile.ZipFile(output) as archive:
        names=set(archive.namelist());assert count>=599
        assert not any('登录账号' in n or 'talent.sqlite' in n or '08_账号权限' in n for n in names)
        assert 'downloads/quantum-talent-source.zip' not in names
        data=json.loads(archive.read('data.json'));assert all(e['report'].startswith(base+'/reports/') for e in data['employees'])
        checked=0
        for name in names:
            if not name.endswith('.html'):continue
            content=archive.read(name).decode('utf8')
            for path in re.findall(r'(?:href|src)="('+re.escape(base)+r'/[^"#?]*)',content):
                assert path[len(base)+1:] in names or path==base+'/',(name,path)
                checked+=1
        assert "fetch('"+base+"/data.json')" in archive.read('site.js').decode()
    return {'files':count+1,'adaptedLocalLinks':checked,'basePath':base,'projectRepository':'https://github.com/ctwang94-cpu/quantum-talent-demo'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--output',default='site.zip');p.add_argument('--base-path',default='/quantum-talent-demo');a=p.parse_args()
    print(json.dumps(prepare(a.source,a.output,a.base_path),ensure_ascii=False))
