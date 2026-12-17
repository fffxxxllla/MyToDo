# MyToDo —— 桌面任务便签

> **本仓库是 [JinmyYang/MyToDo](https://github.com/JinmyYang/MyToDo) 的二次改造版（非官方）**，在原版基础上增加了系统托盘常驻与贴边自动隐藏。原始项目版权归原作者 JinmyYang 所有，继续遵循 MIT 许可，详见 [LICENSE](LICENSE)。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/JinmyYang/MyToDo)](https://github.com/JinmyYang/MyToDo/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/JinmyYang/MyToDo/total)](https://github.com/JinmyYang/MyToDo/releases)
[![Stars](https://img.shields.io/github/stars/JinmyYang/MyToDo)](https://github.com/JinmyYang/MyToDo/stargazers)

一个本地运行的 Windows 桌面任务便签软件,半透明无边框地显示在桌面上,能看到壁纸,类似精简版 Microsoft To Do。

**🌐 原版官网**：https://jinmyyang.github.io/MyToDo/

**⬇️ 官方安装包**：[上游发布页](https://github.com/JinmyYang/MyToDo/releases/latest)（本仓库只提供改造后的源码，安装包需自行打包）

## 本分支改动

- **托盘常驻**：窗口改为 Tool 窗口，任务栏与 Alt+Tab 不再出现；托盘图标是唯一入口，菜单含显示/隐藏、锁定、隐私模式、设置、历史、解除贴边、开机自启、退出
- **贴边自动隐藏**：把窗口拖到屏幕任意边（30px 内）吸附；鼠标离开 400ms 后滑出屏幕，边缘留一条 20px 细条显示未完成数，移入滑回；按住细条可拖出解除贴边
- **关闭行为**：点 X 收进托盘不退出，真正退出走托盘菜单；再次启动程序会唤醒已运行实例而不是多开
- **开机自启**：可选，写当前用户注册表 Run 项，不需要管理员权限
- **移除在线更新**：避免本地改造被官方版本覆盖，设置窗口不再提供检查更新入口

## 功能

一个能自定义背景颜色、透明度、字体等外观的简约风格 todo 软件：任务新建、完成、拖拽排序、两层分组（子任务）、图钉置顶、隐私模式、锁定窗口、历史记录都在一块半透明的桌面便签上完成，数据全部保存在本地。

- **半透明悬浮**：无边框窗口透出壁纸，背景色、透明度、字体、字号都能调
- **两层子任务**：鼠标停在任务上，行尾出现加号，一键新建子项；父项加粗、可折叠，点父项圆点整组完成（只支持两层，再深会挤成一团）
- **长按拖拽**：长按任务进入拖拽，拖到别的位置即调整顺序或换分组
- **图钉置顶**：需要一直看得见时钉在最上层，状态跨重启保持
- **隐私模式**：点眼睛把任务文字换成圆点，录屏、共享屏幕时不泄露内容
- **锁定窗口**：锁上后隐藏圆点、加号和底部栏，防止误编辑、误缩放；Ctrl+L 切换
- **历史记录**：完成和删除的任务进入历史，可批量恢复或彻底清除
- **主题预设**：深空、暖夜、森林、海洋、薰衣草、素白六套，也能保存自己的预设
- **中英双语**：设置里切换中文 / English，重启后生效
- **托盘常驻**：不占任务栏，托盘菜单管理显示/隐藏、锁定、隐私与退出；点 X 收进托盘
- **贴边自动隐藏**：拖到屏幕边吸附，鼠标离开后滑出屏幕，边缘细条显示未完成数，移入滑回

| 主界面：两层子任务，右上角图钉 / 隐私 / 锁定 | 低透明度下能看到壁纸 |
|:---:|:---:|
| <img src="docs/img/main.png" width="280"> | <img src="docs/img/low-opacity.png" width="280"> |
| **已完成栏可展开、恢复任务** | **设置界面，可自定义外观** |
| <img src="docs/img/completed-panel.png" width="280"> | <img src="docs/img/settings.png" width="280"> |
| **长按任务可拖动调整顺序** | **锁定后很简约，移入鼠标点右上角锁头解锁** |
| <img src="docs/img/drag-sort.png" width="280"> | <img src="docs/img/locked.png" width="280"> |
| **隐私模式：一键隐藏任务内容** | **历史任务：批量恢复或彻底删除** |
| <img src="docs/img/privacy.png" width="280"> | <img src="docs/img/history.png" width="280"> |

## 安装

需要 Python 3.10+(在 3.13 上开发)。

```bash
python -m pip install -r requirements.txt
```

## 运行

```bash
python main.py
```

首次运行会在 `%APPDATA%\MyToDo\tasks.json` 创建数据文件。如果用过早期版本（数据存在程序目录的 `.sticky_tasks` 里），首次启动会自动复制到新位置，原文件保留。

## 使用

1. 拉取源码后按「运行」一节启动（本仓库不提供预编译安装包）
2. 启动后窗口在桌面显示，任务栏不再显示图标，入口在系统托盘
3. 托盘左键单击显示/隐藏；右键菜单可锁定、隐私模式、设置、历史、解除贴边、开机自启、退出
4. 任务数据保存在 `%APPDATA%\MyToDo`；需要安装版可自行用 `mytodo.spec` 打包

## 测试

```bash
# 全部测试(数据层单测 + GUI 冒烟)
python -m pytest tests/ -v

# 仅数据层
python -m pytest tests/test_task_store.py -v

# GUI 冒烟(无界面,不弹窗)
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_gui_smoke.py -v
```

测试覆盖数据持久化、损坏文件恢复、外观设置以及主要 GUI 交互流程。

## 技术栈

- **Python 3.13** + **PySide6 6.11**(Qt for Python)
- 数据持久化:JSON(`tasks.json` / `settings.json`,位于 `%APPDATA%\MyToDo`)
- 打包:PyInstaller(`mytodo.spec`)→ 安装器:Inno Setup 6(`mytodo.iss`)
- 测试:pytest

## 目录结构

```
MyToDo/
├── main.py                  # 入口
├── requirements.txt
├── assets/
│   └── icon.ico             # 应用图标
├── installer/
│   └── ChineseSimplified.isl # 安装向导简体中文语言包
├── mytodo.iss               # Inno Setup 安装脚本
├── mytodo.spec              # PyInstaller 打包配置
├── version_info.txt         # exe 版本信息(右键属性可见)
├── docs/                    # 官网(GitHub Pages)
├── sticky_tasks/
│   ├── app_paths.py         # 数据目录、旧数据迁移
│   ├── app_settings.py      # 外观设置模型与主题派生
│   ├── task_store.py        # 数据层(Task / TaskStore,含两层父子关系)
│   ├── json_io.py           # 原子文件写入
│   ├── i18n.py              # 中英文案表
│   ├── updater.py           # 检查更新与一键更新
│   ├── task_item.py         # 任务行(圆点 + 文本 + 加号 + 折叠箭头 + 拖拽)
│   ├── completed_panel.py   # 已完成面板
│   ├── history_window.py    # 历史任务批量管理窗口
│   ├── settings_dialog.py   # 设置窗口
│   ├── main_window.py       # 主窗口(半透明/无边框/拖动/缩放)
│   ├── single_instance.py   # 单实例锁
│   ├── restart.py           # 切换语言后重启自身
│   └── dialogs.py           # 统一样式中立的弹窗
└── tests/
    ├── test_app_settings.py # 外观设置测试
    ├── test_app_paths.py    # 数据路径与迁移测试
    ├── test_i18n.py         # 多语言测试
    ├── test_task_store.py   # 数据层单测
    ├── test_updater.py      # 检查更新测试
    └── test_gui_smoke.py    # GUI 冒烟测试
```

## 设计要点

- **数据与 UI 分离**:`TaskStore` 不依赖 Qt,可单独测试;UI 只在交互时调用 store。
- **半透明 + 圆角**:窗口 `WA_TranslucentBackground` + 容器 `rgba` 背景,文字保持不透明清晰;圆角外区域透明。
- **拖动**:无边框窗口重写鼠标事件,点标题栏空白处拖动。
- **空任务自清理**:新建留空的任务在失焦/完成时删除,避免空行堆积。
- **单实例**:`QLockFile` 保证同时只跑一个进程,避免两个实例互相覆盖数据文件。
- **原子写入**:先写同目录临时文件再 `os.replace`,崩溃或断电不会留下半个 JSON。

## 许可证

[MIT](LICENSE) © 2026 JinmyYang
