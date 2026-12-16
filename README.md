# ds-KM-pet

Windows x64 键鼠互动桌宠。当前可用的是本地预览版，内置 9 款静态皮肤和 1 款分层互动皮肤 `kimi_live`。默认角色为大飞鱼，后台敲击和视线跟随默认关闭。

[使用说明](使用说明_v2.md) · [当前看板与验收结果](docs/项目看板_v1.md) · [开发与发布流程](CONTRIBUTING.md) · [变更记录](CHANGELOG.md)

## 启动和检查

在项目根目录使用 PowerShell 7。开发基线为 Windows、Python 3.14、uv。已有同步环境可跳过第一条命令。官方源只对当前命令生效。

```powershell
uv sync --locked --default-index https://pypi.org/simple
.\.venv\Scripts\python.exe -m ds_km_pet --demo
.\.venv\Scripts\python.exe -m tools.verify
```

演示使用合成事件，关闭窗口后再运行检查。日常使用运行 `.\.venv\Scripts\python.exe -m ds_km_pet --skin kimi_live`。检查命令会在独立的离屏进程运行测试，无需开启后台键鼠反馈。每次运行都会打印新的报告路径。

## 代码和资料

| 路径 | 维护内容 |
| --- | --- |
| `ds_km_pet/` | 入口 app、窗口 qt_window、动作 controller、输入 input_win、设置 settings、皮肤 skins 和分层渲染 rig |
| `assets/` | 运行时皮肤，新形象使用独立 ID 和目录。内置清单见 [skins.json](packaging/skins.json) |
| `tests/`、`tools/` | 回归测试、验证入口、换肤与延迟测量、分层素材生成器 |
| `packaging/` | Windows 便携包和独立启动入口 |
| `reports/v2/` | [历史验收记录](reports/v2/manual.md) 和原版素材校验值，保留原貌 |
| `reports/runs/`、`build/`、`dist/` | 当前检查记录、临时构建、通过包内验证的本地 ZIP，默认不提交 |
| `参考素材/`、`backups/` | 本机参考图和恢复快照，默认不提交 |

[执行技术方案 v2](ds-KM-pet_键鼠互动桌宠执行技术方案_v2.md) 第 8 节定义验收标准。方案中的拟议目录、pip 命令和历史报告中的打包命令已由本页及开发流程更新。旧 Tk 预览器仅保留供回看。历史文件中的 v1、v2 是素材、文档或预览批次，软件版本以 `pyproject.toml` 为准。

首次纳入版本控制时，按 [本地建库步骤](CONTRIBUTING.md#本地建库) 操作。参考素材授权范围仍需核对，暂按个人本地预览管理。
