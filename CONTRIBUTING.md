# 开发与发布流程

## 本地建库

本工程原目录没有 Git 历史。首次在有写入权限的本机 PowerShell 中进入项目根目录，确认没有现存仓库后执行以下命令。已有仓库直接进入下一节。

```powershell
git init -b main
git add -- .gitattributes .gitignore .github .python-version README.md CONTRIBUTING.md CHANGELOG.md docs pyproject.toml uv.lock requirements-win.txt ds_km_pet assets tests tools packaging reports/v2 preview_skins_v1.py 皮肤包说明_v1.md 使用说明_v2.md ds-KM-pet_键鼠互动桌宠功能规划与技术方案_v1.md ds-KM-pet_键鼠互动桌宠执行技术方案_v2.md
git status --short
git diff --cached --stat
git check-ignore .venv/ 参考素材/ build/ dist/ backups/ reports/runs/
```

核对暂存内容只包含工程文件、内置皮肤与选定验收资料。确认无个人配置、额外皮肤、参考原图或构建产物后执行 `git commit -m "chore: 建立桌宠工程基线"`。本地提交不会创建远程仓库。改造前的本机快照为 `backups/source-before-management_v1.zip`，需要恢复时先解压到新目录核对差异。

## 一次改动如何完成

1. 从[项目看板](docs/项目看板_v1.md)挑选最靠前的可执行项，填负责人、预期行为与验证方式。每人同时开发一项。缺设备时写明阻塞原因，继续下一项可做的工作。
2. 从可运行的 `main` 建短分支，如 `fix/T03-tray-recovery`。缺陷先补能复现的测试，再改代码。一次提交只处理一个目的，例如 `fix(window): T03 无托盘时禁止穿透`。
3. 用下方命令检查，阅读差异和结果。涉及输入时检查默认关闭、可暂停、退出释放和不记录输入内容。改配置时验证旧配置读取与恢复。新形象使用新目录和 ID，发包前登记到 `packaging/skins.json`，保留原包与署名。
4. 单人开发对照[评审清单](.github/pull_request_template.md)自审。协作开发提交合并请求。通过检查后合回主干，登记实际行为、验证证据、剩余风险。实机条件没满足时保持「待实机」，可以单独合入已验证的增量。
5. 仅在验收条件满足、证据可复查、说明同步后将任务标为「完成」。已合入的回归问题优先用 `git revert <提交号>` 回退并复测，保留提交历史。

## 统一检查

```powershell
.\.venv\Scripts\python.exe -m tools.verify
```

适用于已同步环境。按顺序检查 uv 环境与锁文件、依赖兼容性、导出文件、素材、pytest、默认启动、合成演示。失败返回非零退出码。每轮 `reports/runs/<时间>/` 保留分步日志、JUnit XML 和 `summary.json`。提交 ID 为空表示没有取得基线，不能据此复现 Git 版本。记录有未提交改动的构建只作本地试验。

依赖约束只改 `pyproject.toml`。在项目目录执行以下命令，再跑统一检查。不要手工修改自动导出的兼容清单。

```powershell
uv sync --default-index https://pypi.org/simple
uv export --locked --offline --default-index https://pypi.org/simple --no-hashes --no-annotate --no-emit-project --output-file requirements-win.txt
```

改绘制或动作时，在独立 PowerShell 会话追加以下测量。两条命令各自打印报告路径。P01 本地回归要求全部 100 次均绘制且 P95 ≤50 ms，测量约 150 秒。换肤检查执行 100 次并另存四张姿态截图。所有结果只代表离屏绘制。

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m tools.check_switches
.\.venv\Scripts\python.exe -m tools.benchmark
```

## 打包与发布

软件版本使用 `主版本.次版本.修订号`，当前为 0.1.0。破坏兼容、增加兼容功能、修正缺陷分别递增对应位。候选包追加 `-rc.N`。历史 v2 包保留原名。更新软件版本时同步 uv.lock，检查随包说明中的环境与署名。

```powershell
# 仅验证，产物留在 build
pwsh -NoProfile -File packaging/portable.ps1 -VerifyOnly
# 准备本机候选包，示例适用于软件版本 0.1.0
pwsh -NoProfile -File packaging/portable.ps1 -Version v0.1.0-rc.1
# 同时构建单文件 EXE 和可增删皮肤的 ZIP，按实际情况使用新的候选号
pwsh -NoProfile -File packaging/portable.ps1 -Version v0.1.0-rc.2 -WithSingleFile
```

每次从源码构建，不再复用旧 EXE。打包前执行统一检查。打包后在中文及空格路径解压，从其他工作目录依次检查素材、默认窗口、演示和每个内置角色。全部通过后才写入 `dist/`，拒绝覆盖同名成品。单文件版使用内置资源，从独立目录运行同一套检查，结果记在 `singlefile.log`。打包记录位于 `reports/runs/<版本>-<时间>/`，源码检查结果见 `summary.json`，包内结果见 `portable.log` 和 `SHA256SUMS`。

[Windows CI](.github/workflows/windows.yml) 适用于未来接入的 GitHub 仓库。在合并请求、推送到 main 或手动触发时执行验证构建，只保留诊断报告 7 天，不发布安装包。正式交付另需完成以下检查。

- 对照技术方案第 8 节，将 W02–W04、P01–P03、分层演示逐项记为通过、失败或未测。抢焦点、无法找回、暂停仍接收输入或异常换肤丢图时停止发布并修复。
- 在 `reports/<版本>/` 归档脱敏后的测试结果、性能数据、包哈希和 `manual.md`。人工记录包含提交号、环境、用例、步骤、预期、实测、结论、遗留项。保留对应 ZIP，复测创建新的候选号。
- 核对可分发范围、变更记录和回退版本。正式构建从干净提交生成，确认交付条件后在该提交打同名标签。若回归，切回上个已验收的解压目录，必要时先备份用户设置。没有可用历史版本时停用有问题的功能。
