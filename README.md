# 量子科技人才盘点 · GitHub Pages演示

网站地址：https://ctwang94-cpu.github.io/quantum-talent-demo/

使用GitHub Actions构建并发布到GitHub Pages，不依赖付费服务器或域名。

网站演示包括四套共性能力模型、500人合成数据、499份个人报告、82个公司/部门/团队报告、九宫格人数及占比切换、组织梯队、姓名/工号搜索和1—10分试填。

所有人员均为虚构。演示身份仅切换界面；试填只保存在当前浏览器，模拟报告不会随试填改变。完整Python系统的正式登录、服务端授权、集中回收及动态报告保留在[私有源码仓库](https://github.com/ctwang94-cpu/quantum-talent-system)。

## 文件

- `site.zip`：已经核验的静态网站，GitHub Actions将其解压并发布，不要把它作为普通源码ZIP直接改名替代。
- `prepare_pages.py`：将Python生成的网站适配GitHub Pages项目路径。
- `.github/workflows/pages.yml`：Pages发布工作流。

## 更新网站

修改完整系统中的CSV或Python绘图代码，重新运行其 `scripts/build_demo.py`，然后：

```sh
python3 prepare_pages.py --source /path/to/dist --output site.zip --base-path /quantum-talent-demo
```

将新的site.zip提交到main分支，GitHub Actions会重新部署。

使用GitHub提供的HTTPS域名。发布成功不代表已验证所有国家或运营商线路，中国大陆直连情况需单独测试。
