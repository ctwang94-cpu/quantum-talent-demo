#!/usr/bin/env python3
"""本机运行：python3 系统程序/管理账号.py；密码在终端隐藏输入。"""
import argparse,getpass
import auth,data
def main():
    p=argparse.ArgumentParser();p.add_argument('--employees',help='批量开通员工CSV路径；初始密码只写本机文件');a=p.parse_args()
    if a.employees:
        count=auth.provision([dict(id=r['员工编号'],name=r['姓名']) for r in data.rows(a.employees)])
        print(f'已创建{count}个账号；初始密码见本机“登录账号_本机保存.csv”。');return
    rows=auth.accounts();username=input('账号：').strip();old=next((a for a in rows if a['账号']==username),None)
    if not username:raise ValueError('账号必填')
    name=input(f'姓名 [{old["姓名"] if old else ""}]：').strip() or (old['姓名'] if old else username)
    employee=input(f'员工编号 [{old["员工编号"] if old else ""}]：').strip() or (old['员工编号'] if old else '')
    role=input(f'角色：管理员/领导/用户 [{old["角色"] if old else "用户"}]：').strip() or (old['角色'] if old else '用户')
    if role not in auth.ROLES or (role!='管理员' and not employee):raise ValueError('角色无效或缺少工号')
    scope=input('领导可查看部门（*表示全部；多个部门用|分隔）：').strip() if role=='领导' else '*' if role=='管理员' else ''
    password=getpass.getpass('新密码（至少10位；留空保留原密码）：')
    if password:
        if len(password)<10 or getpass.getpass('再次输入新密码：')!=password:raise ValueError('密码长度不足或两次不一致')
        encoded=auth.password_hash(password)
    elif old:encoded=old['密码哈希']
    else:raise ValueError('新账号必须设置密码')
    row=dict(zip(auth.FIELDS,[username,name,employee,role,'是',scope,encoded]))
    rows=[r for r in rows if r['账号']!=username]+[row];auth.save_accounts(rows);auth.accounts();print('账号已保存，原会话自动失效。')
if __name__=='__main__':main()
