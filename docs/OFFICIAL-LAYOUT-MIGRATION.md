# 16K 设备仓官方布局迁移计划

> **UniXNU-kebab 合并说明**　下文保留 `kebab-ios16-gpu@ea3c4c8` 当时的仓库清单与待办。当前以本仓 [.gitmodules](../.gitmodules)、[组件目录](../components.toml) 和 [feeds](../feeds.toml) 为准。15 个 yecw 子模块已有固定提交，SM8250 为 `f5e358f1b691`，XnuPrelink 为 `117891a9171d`。请勿按历史记录恢复旧源。生产 ADT、分区几何、固件参数及启动参数沿用本仓原值。内核步骤见[开发说明](DEVELOPMENT.md)。

2026-12-30。对象是 `yecw/kebab-ios16-gpu` 的 `orig-display-migration`。
官方对照来自当日读取的
[设备仓库说明](https://unixnu.com/zh/porting/device-repository)、
[迁移指南](https://unixnu.com/zh/porting/migration)、
[UniXNU-sheng](https://github.com/UniXNU/UniXNU-sheng) 与
`UniXNU/examples/device/`。差距表仍以 [REPOSITORY-LAYOUT.md](REPOSITORY-LAYOUT.md) 为准。

**布局迁移不是资格化里程碑。** 补齐模板文件、写出 DTS 或让打包脚本失败关闭，
都不等于官方布局完成，也不等于 Mac 原生构建或实机启动通过。
历史 [STATUS](STATUS.md) 与 `docs/qualification/` 原文不改写。

本仓库继续使用钉死的 20H392 供体、16 KiB 页和当前
[`patches/xnu/series`](../patches/xnu/series) 生产入口。
8796 清单已经包含板级补丁和 Xcode 兼容补丁；没有等价证明前，不把 10063 的
arch/SoC series 叠加上去。

## 官方清单对照（改前）

| 官方项 | 改前状态 | 说明 |
| --- | --- | --- |
| 仓库名 `UniXNU-<device>` | 缺失 | 当前名是 `kebab-ios16-gpu`。`yecw/UniXNU-kebab` 是另一仓，也不是官方布局。本轮不改仓库名。 |
| `AGENTS.md` | 已有 | 指向 STATUS / DEVELOPMENT / REPOSITORY-LAYOUT。 |
| `README.md` | 部分 | 有设备范围和构建入口；公开仓不能从干净检出复现可刷镜像。 |
| `.gitignore` | 部分 | 已忽略 `/local.toml`、`/.cache/`、`/out/`、`/build/`。缺 `*.dtb` 等生成物。 |
| `board.toml` schema 2 | 部分 | 已有 `soc_source`、`os_profile`、`[components]`。生产 ADT 仍是格式 1 风格的 `payload.adt.tool = "scripts/make-kebab-adt.py"`。无 `[device_tree]`。 |
| `porting.toml` | 部分 | schema 1 记录已有。完成等级仍按各区域证据，不能因布局文件增加而改写。 |
| `.github/workflows/porting-record.yml` | 已有 | 调用 `UniXNU/UniXNU/.github/workflows/porting-record.yml@main`。本 Ubuntu 环境未跑官方检查器。 |
| `.github/workflows/package.yml` | 缺失 | 官方示例会在 macOS runner 上调用真实 `unixnu release`。本仓尚不能这样做。 |
| `feeds.toml` | 部分 | 已用 40 位提交固定 `stevedang67889/UniXNU-sm8250-common` `f8d463f83d0efe76e8a5683ac95fc5f2e86d6f42`。`XnuPrelink` 仍指向本仓 `scripts/p1-run/prelink-fix`。 |
| `configs/kebab_defconfig` | 已有 | `kernel.defconfig` 指向该文件。 |
| `dts/kebab.dts` | 缺失 | 生产硬件描述仍由 `scripts/make-kebab-adt.py` 生成。 |
| `patches/xnu/series` | 部分 | 文件存在，但是 8796 板级清单。官方四层列表是 arch / soc / os / device。 |
| `scripts/package.sh` | 缺失 | 官方脚本包装 `unixnu release`。本仓干净检出不能产出可刷镜像。 |
| `proprietary-files.txt` | 缺失 | 供体 kernelcache 与 A650 固件哈希已在公开文档和源码中，原件不入库。 |
| `package/` | 已有 | 构建树中对应 `kits/kebab`。内含历史 sheng 命名文件，不等于已选用 SM8550 组件。 |
| `local.toml.example` | 缺失 | 官方模板要求说明本机覆盖路径。 |
| `unixnu.lock` | 已有 | 记录已解析的 git 源。本地 `XnuPrelink` 不写入锁文件。 |
| `.gitmodules` | 部分 | 仅 `GFander/KebabCPU` 与 `GFander/KebabEarlyConsole`。 |
| 四层 kernel 输入 | 部分 | `config_fragments` 已列 arch/soc。`patch_series` 只有 `device:patches/xnu/series`。 |
| 板级 DTS + SoC DTSI + 共享 ADT 生成器 | 缺失 | 固定 SoC 仓的 `dts/sm8250.dtsi` 是 Linux 风格，依赖内核 `dt-bindings`，不能直接当 UniXNU SoC include。 |

`[components] include` 目前只有 `XnuPrelink` 和 `DarwinBoot`。
`drivers/DarwinBoot`、`drivers/GopFramebuffer`、`drivers/Adreno650`、
`kits/AdrenoPM4`、`kits/AdrenoFirmware`、`kits/ArmSmmu4K` 仍在本仓树内。
不得把官方 SM8550 组件（`Adreno740`、`ShengUfs`、`ArmCpu` 等）写成 kebab / A650 / 16K 已资格化。

`board.toml` 的 `kernel_args` 仍含 bring-up 参数（`cpus=1`、`ufsrw=0` 等）。
本轮不静默替换这份启动配方。

## 本轮可以改、且不切换现网 16K 启动 / ADT 路径

这些改动只补官方模板位置，不改生产生成器、启动参数、userdata 几何、
20H392 prelink roots 或补丁顺序：

1. 写入本计划，并让 `REPOSITORY-LAYOUT.md` 指向它。
2. 增加 `local.toml.example`，并补 `.gitignore` 中的本地覆盖与 `*.dtb`。
3. 增加 `proprietary-files.txt`，只列已公开的路径、来源说明和 SHA-256；不加入原件。
4. 增加失败关闭的 `scripts/package.sh`：干净公开检出不能产出可刷镜像时必须非零退出。
5. 增加 `.github/workflows/package.yml`，调用上述脚本并记录“打包尚不可复现”。
6. 可以按 `scripts/make-kebab-adt.py` 的本仓硬件值写出 `dts/kebab.dts`。
   在编译 DTS 并与当前 ADT 路径对照之前，生产 `board.toml` 继续使用
   `payload.adt.tool = "scripts/make-kebab-adt.py"`。
7. `README.md` 与 `STATUS.md` 只声明布局迁移进行中、尚未完成。

## 必须等待后续验证的事项

下列步骤会改变实际构建或启动输入，必须单独做 DTS 编译、`unixnu` 解析、
Mac 原生构建和实机复验。本轮不做：

- 把生产 ADT 从 `scripts/make-kebab-adt.py` 换成 `[device_tree]` 与共享生成器。
- 让 `dts/kebab.dts` `/include/` 固定 SoC 的 Linux `sm8250.dtsi`，或改写该 SoC 仓。
- 把 `kernel.patch_series` 改成官方四层列表。
- 改 `kernel_args`、userdata 几何、20H392 prelink roots 或补丁顺序。
- 把 `feeds.toml` 的 sm8250 改钉到空的 `yecw/UniXNU-sm8250-common`。
- 把 `.gitmodules` 改指向空的 yecw 卫星仓，或把树内驱动改成指向空仓的子模块。
- 把 `GopFramebuffer`、`Adreno650`、`AdrenoPM4`、`AdrenoFirmware`、`ArmSmmu4K`、
  `XnuPrelink`、`DarwinBoot` 拆出本仓。`DEVELOPMENT.md` 要求拆仓必须另做真实构建和实机迁移。
- 从干净检出跑通 `unixnu defconfig/fetch/status/tree`、内核、固件、payload 和 boot 镜像。
- 宣称官方布局完成、SpringBoard 可用、Metal 可用，或任何新的实机资格。

## 卫星空仓（后续阶段，不是本轮搬代码）

所有者已建、当时尚无提交的公开仓：

- `yecw/KebabRamDisk`
- `yecw/KebabCPU`
- `yecw/KebabEarlyConsole`
- `yecw/UniXNU-sm8250-common`
- `yecw/GopFramebuffer`
- `yecw/AdrenoPM4`
- `yecw/AdrenoFirmware`
- `yecw/ArmSmmu4K`
- `yecw/XnuPrelink`

先前要求是先建仓、先不搬代码。本轮只处理 16K **设备仓**布局。
不向这些空仓填代码，不把树内驱动改成指向空仓的子模块。
填仓、改 pin、拆驱动放到后续阶段，并且必须重新构建和上机。

预期但尚未执行的 pin 方向：设备仓继续使用已审查的
`stevedang67889/UniXNU-sm8250-common@f8d463f83d0efe76e8a5683ac95fc5f2e86d6f42`，
直到 `yecw/UniXNU-sm8250-common` 有可审查提交和 DTSI。CPU / 控制台子模块继续指向
现有 `GFander/KebabCPU` 与 `GFander/KebabEarlyConsole`。

## 验证分层

1. **源码 / 主机**：清点官方文件是否存在；若有 `dtc` 则编译 `dts/kebab.dts`；
   运行失败关闭的 `scripts/package.sh`。若本机没有 UniXNU 主树或
   `porting-record.py`，记录未运行。
2. **原生构建**：本轮不做 Mac 全量内核、prelink、固件或镜像。
3. **实机**：本轮不碰手机，不刷 `boot_b`，不写 userdata。

服务注册、进程存活或日志变少都不能当成功能可用。

## 本轮落地后的清单

相对官方文件名，本轮之后：

| 官方项 | 本轮后 | 仍未完成 |
| --- | --- | --- |
| `local.toml.example` | 已有 | 仅示例；未切换任何本地 SoC 覆盖。 |
| `proprietary-files.txt` | 已有 | 只列已公开哈希。原件仍不在仓库。 |
| `scripts/package.sh` | 已有，失败关闭 | 干净检出仍不能产出可刷镜像。 |
| `.github/workflows/package.yml` | 已有 | 只记录打包不可复现，不跑 `unixnu release`。 |
| `dts/kebab.dts` | 已有，独立 `dtc` 可编译 | 未 include SoC DTSI，未与当前 ADT 对照，不是生产生成器。 |
| `[device_tree]` | 仍无 | 生产路径仍是 `scripts/make-kebab-adt.py`。 |
| 四层 `patch_series` | 仍只有 device series | 保持 8796 生产入口。 |
| 卫星仓 / 组件拆仓 | 未做 | 九个 yecw 空仓仍待后续填代码。 |
| 仓库名 `UniXNU-kebab` | 未改 | 继续使用 `kebab-ios16-gpu`。 |

本轮 Ubuntu 主机结果：官方文件名已齐；`dtc` 编译独立 `dts/kebab.dts` 成功；
对固定 SoC `sm8250.dtsi` 做 include 探测失败（Linux `dt-bindings` 语法）；
`scripts/package.sh` 退出码 1。
浅克隆的上游 `UniXNU/UniXNU` 主树可运行
`python3 scripts/porting-record.py check --device <repo>`，输出
`kebab: 13 structured areas checked`。这只说明现有 `porting.toml` 结构可被检查器读取，
不是布局完成或功能资格。同一主树没有 `profiles/os/ios-16.7.16-20H392/profile.toml`，
`unixnu fetch` / `status` 失败。没有 Mac 原生构建，没有实机操作。
