# GitHub 发布与预览

**建议仓库名**：`heping-xian-zhi`。与现有连平州志仓库独立，不复用其域名路径、提交或 Release。

**仓库简介**：广东河源和平县地方志：乾隆二十八年《和平县志》八卷，收录原书影像、点校原文、白话译注，提供在线阅读及分章 Markdown、PDF。
**建议主题标签**：`heping`、`heping-county`、`chinese-local-gazetteer`、`local-history`、`qing-dynasty`、`digital-humanities`。

## 本地预览

在解压后的项目根目录运行 `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs`，再打开 <http://127.0.0.1:8000/>。也可直接打开 `docs/index.html` 阅读。已经生成的网页可直接部署，无须在 GitHub 安装 Python。重新生成网页需要 Python 3.10 或更新版本以及 Pandoc 3（本包以 Pandoc 3.1.11.1 构建）。

## 发布顺序

1. 在经授权的 GitHub 账户下创建独立仓库；提交身份使用该账户的用户名与 GitHub 提供的 noreply 地址，不把真实邮件、令牌或临时环境配置写入仓库。使用 Git 推送，不用网页逐个上传大文件。
2. 将项目文件推送到 `main`；`release-assets/` 由 `.gitignore` 排除。核对待公开的原书与标识出处说明。
3. 在 **Settings → Pages → Build and deployment** 中选择 **Deploy from a branch → main → /docs**。确认首页、卷首与各卷、图片和移动端目录能正常打开。
4. 创建首个 Release，上传 `release-assets/` 下的合订 PDF 和原书影像 PDF。校验见 [MANIFEST.tsv](sources/MANIFEST.tsv)。核对下载可用后，把**实际** Pages 地址写入根 README；阅读页的链接使用下列参数生成，没有上线前不写作已发布。
5. 页面地址确认后，按实际地址运行 `python3 scripts/build_site.py --site-url <Pages地址> --repo-url <仓库首页地址> --release-tag <已发布标签>`（如果尚无 Release，省略最后一个参数），再运行 `python3 scripts/check_package.py`，提交生成的 canonical 与 sitemap。随后设置仓库 Website，并按需申请搜索引擎收录。题名、书名、卷次和章节标题已经出现在静态 HTML 中；不承诺收录或排名。

参考：[GitHub Pages 发布源](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [GitHub 大文件说明](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)。
