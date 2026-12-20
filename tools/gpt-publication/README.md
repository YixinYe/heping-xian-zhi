# 和平 GPT 版发布流程

本目录只面向 `YixinYe/heping-xian-zhi`。构建由现有 GitHub 连接触发；Actions 使用本仓库临时 `GITHUB_TOKEN`，不使用个人令牌。生产文件为 `.github/workflows/heping-publication.yml`。该 workflow 不改 `main`、不覆盖既有标签与素材，尤其不写 v1.0.0。

1. 从当前 `main` 建 `publish/gpt-v<下一版本>`。整部校完后，把获准的分章 MD、合订 MD、校记、逐叶状态表和本次发行说明提交到测试树。底本缺叶、疑字和确有的节录须明确写明，不能把状态表的占位字段当成已校。
2. 先用 `python3 tools/gpt-publication/merge_book.py` 从全部终校分章重新生成 Markdown 合订本，审阅并提交；CI 用 `--check` 拒绝过时合订本。再在目录内编写 `release-notes.md`，并保存可审查的 `proofread-coverage.tsv`。在仓库根运行 `python3 tools/gpt-publication/request.py --hash` 及 `sha256sum tools/gpt-publication/proofread-coverage.tsv`。以 `request.example.json` 为模板填写真正的 `request.json`（最后提交，与同一已审定树一起推送）。不得把未完成稿标成 `approved-after-full-proofread`。
3. 工作流先校验精准输入及仓库，再生成 26 份分章 PDF、含原书影像的合订本与 Markdown ZIP。另把历史 Release 的 206 页原书影像按固定 SHA-256 拷贝为只读附档。所有下载与 Actions 实际报告的 digest 核对无误之后，既有构建结果提交至 `release-ready/gpt-v<版本>`，打开新 Release。仅当预检和真实运行日志通过时才说发布已完成。
4. 检查 `main` 是否仍是申请时的基线、Ready 提交谱系与签名、Release 下载和合订/分章；以现有 GitHub 连接把 `main` 快进至验证过的 Ready 提交，不强推。这样正常触发当前分支源 Pages；检查在线校字及下载入口后再交付。历史 v1.0.0 和连平仓库不动。
5. 若中途失败保留历史与草稿。使用 GitHub Actions 的 “Re-run jobs” 在**同一个触发提交 SHA**重跑，让代码、源稿、构建参数与提交时间都保持一致。重跑须使 Ready 树和本地重新构建的资产校验完全一致；已上传的同名文件只核验、不覆盖。不要为了重试在 Ready 已存在后修改清单或创建新的 resume 提交：新提交的树或资产哈希可能不同，会安全停止。草稿只按准确的版本号与目标提交匹配，不复用另一个目标的草稿。

预检可单独在 `check/heping-publication` 运行，只取公开底本并验哈希，无写权限。初版 POC 的原书图像字节/像素、章数、版式样本和 PDF 导航均须通过验证，最终生产不能把原有 PDF 混进修订版本。后续可重新渲染改动稿并抽核变更页，未复校的篇章不发布。

