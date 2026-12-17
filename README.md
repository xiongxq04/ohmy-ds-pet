# ds-KM-pet

Windows x64 键鼠互动桌宠。当前源码提供 5 款互动角色和 9 款静态插画。大飞鱼、橙发学者、守护龙女和音之少女支持节奏、分区和精准跟打，靠近时握鼠标，停手后抬头。后台跟打、按键气泡、近处点击与滚轮、键盘音效、中文语音和全屏避让独立可选。

[使用说明](使用说明_v3.md) · [大飞鱼动作和资源实测](docs/大飞鱼互动验收_v0.3.1.md) · [项目看板](docs/项目看板_v1.md) · [开发与发布流程](CONTRIBUTING.md) · [变更记录](CHANGELOG.md)

## Windows 免安装启动

本地生成的成品放在 `dist/`。两种版本任选其一，均可离线运行，目标电脑无需安装 Python 或 uv。

- **直接使用**。双击带版本号的 `ds-KM-pet_win64_*.exe`，等待几秒，桌宠会出现在主屏右下角。单文件版自带全部内置皮肤。
- **自行添加皮肤**。将 ZIP 完整解压，双击目录内的 `ds-KM-pet.exe`。保留同目录的 `_internal`、`voice` 和 `assets`，皮肤包放入 `assets`。

在「互动设置」开启「跟我打字」。旧版用户如仍显示静态插画，可在「角色库」顶部选择互动角色。再次打开程序或单击托盘图标可唤起设置。面板左下角「退出程序」彻底关闭桌宠。两个版本共享设置。

## 源码中的分层角色

在「角色库」选择角色，进入「发卡」分别设置画面左、右两侧。每个角色都会记住自己的搭配。ZIP 版需保留 `accessories/`。透明标志、发卡与来源说明见 [accessories](accessories/)。

![各角色佩戴品牌发卡效果](docs/hairpins_v0.4.0.png)

[双侧混搭与交换演示](docs/hairpins_v0.4.0.gif) · [发卡设置面板](docs/hairpins-panel_v0.4.0.png) · 使用 `python -m tools.preview_desks --hairpins` 可重新录制演示。

![Claude 橙发学者、GPT 守护龙女与 Kimi 音之少女](docs/desk-trio.png)

[三人同步动作演示](docs/desk-trio.gif) · [图集与生成提示词](docs/三款分层角色生成记录.md)。用 `python -m tools.preview_desks` 重新录制。原有月奏仍可单独选择。

![大飞鱼精准敲击、按键气泡、停手、握鼠标和滚轮动作演示](docs/whale-layers.gif)

大飞鱼坐在桌子对面，键盘朝向她。空格靠近衣服，数字行朝向观看者，A 在画面右侧，L 在画面左侧。参见[键盘方向与分层素材制作方案](docs/大飞鱼分层素材制作方案.md)。

点击「预览键鼠动作」可直接看到示例按键气泡。要显示真实按键，开启「跟我打字」，选择「精准」并开启「显示按键气泡」。精准高亮和气泡可能透露密码、验证码，屏幕共享前可右键选择「仅跟节奏」。上图是放大后的合成输入预览，可用 `python -m tools.preview_whale` 重新录制。

## 源码启动和检查

在项目根目录使用 PowerShell 7。开发基线为 Windows、Python 3.14、uv。已有同步环境可跳过第一条命令。官方源只对当前命令生效。

```powershell
uv sync --locked --default-index https://pypi.org/simple
.\.venv\Scripts\python.exe -m ds_km_pet --demo
.\.venv\Scripts\python.exe -m tools.verify
```

演示使用合成事件，关闭窗口后再运行检查。日常使用运行 `.\.venv\Scripts\python.exe -m ds_km_pet`。检查命令会在独立的离屏进程运行测试，无需开启后台键鼠反馈。每次运行都会打印新的报告路径。

## 代码和资料

| 路径 | 维护内容 |
| --- | --- |
| `ds_km_pet/` | 入口 app、窗口 qt_window、动作 controller、输入 input_win、键盘与气泡 keycaps、设置 settings、皮肤 skins、设置面板 panel、交互 companion、单实例 instance 和渲染 rig / whale / portrait / reactions |
| `assets/` | 运行时皮肤，新形象使用独立 ID 和目录。内置清单见 [skins.json](packaging/skins.json) |
| `tests/`、`tools/` | 回归测试、验证入口、换肤与延迟测量、分层素材生成器 |
| `packaging/` | Windows 便携包和独立启动入口 |
| `reports/v2/` | [历史验收记录](reports/v2/manual.md) 和原版素材校验值，保留原貌 |
| `reports/runs/`、`build/`、`dist/` | 当前检查记录、临时构建、通过包内验证的本地 ZIP，默认不提交 |
| `参考素材/`、`backups/` | 本机参考图和恢复快照，默认不提交 |

[执行技术方案 v2](ds-KM-pet_键鼠互动桌宠执行技术方案_v2.md) 第 8 节定义验收标准。方案中的拟议目录、pip 命令和历史报告中的打包命令已由本页及开发流程更新。旧 Tk 预览器仅保留供回看。历史文件中的 v1、v2 是素材、文档或预览批次，软件版本以 `pyproject.toml` 为准。

首次纳入版本控制时，按 [本地建库步骤](CONTRIBUTING.md#本地建库) 操作。参考素材授权范围仍需核对，暂按个人本地预览管理。
