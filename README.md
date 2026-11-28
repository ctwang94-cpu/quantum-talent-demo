# 量子科技人才盘点 · GitHub Pages演示

网站地址：https://ctwang94-cpu.github.io/quantum-talent-demo/

使用GitHub Actions从Python源码和CSV配置自动构建并发布到GitHub Pages，不依赖付费服务器或域名。

网站演示包括四套共性能力模型、500人合成数据、499份个人报告、82个公司/部门/团队报告、九宫格人数及占比切换、组织梯队、姓名/工号搜索和1—10分试填。

所有人员均为虚构。演示身份仅切换界面；试填只保存在当前浏览器，模拟报告不会随试填改变。完整Python系统包含登录授权、集中回收及动态报告，源码位于 `source/`，也可从演示网站下载。GitHub Pages 承载静态演示，Python服务需在本地运行。

## 文件

- `site.zip`：已经核验的静态网站，GitHub Actions将其解压并发布，不要把它作为普通源码ZIP直接改名替代。
- `prepare_pages.py`：将Python生成的网站适配GitHub Pages项目路径。
- `.github/workflows/pages.yml`：Pages发布工作流。
- `source/`：完整Python代码、CSV配置、空白模板和500人合成测算数据，不包含真实账号、密码或运行数据库。

## 更新网站

修改 `source/系统配置/` 下的CSV或 `source/系统程序/` 下的Python代码，提交并推送到 `main`。GitHub Actions会运行测试、生成报告并重新部署。原始数据可维护在 `source/模拟数据_500人/`；公开演示仅允许合成数据。

需要手动构建时运行：

```sh
cd source
python3 scripts/build_demo.py
python3 scripts/validate_demo.py
cd ..
python3 prepare_pages.py --source source/dist --output site.zip --base-path /quantum-talent-demo
```

`site.zip`保留一份发布快照；线上工作流每次都会从 `source/` 重新构建。

使用GitHub提供的HTTPS域名。发布成功不代表已验证所有国家或运营商线路，中国大陆直连情况需单独测试。
