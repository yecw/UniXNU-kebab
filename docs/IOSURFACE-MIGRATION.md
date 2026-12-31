# 原版 IOSurface 迁移计划与可调用补丁

> **2026-12-31 更新**　下文保留 0627 时的计划。当前 [0640 验证记录](GPU-16K-20261231.md) 已替代旧编译清单和抓帧预期。来源 2 读取 GOP，来源 3 仍拒绝。

> **UniXNU-kebab 合并说明**　以下为 `kebab-ios16-gpu@03c0719` 的计划。当前仓使用[固定的独立组件](../.gitmodules)和[格式 2 离线构建入口](DEVELOPMENT.md)。原版根服务、后段画面与 GPU 导入仍需分开验证。

日期：2026-12-30（Asia/Shanghai）。本文描述 `orig-display-migration` 上从内置
`KebabSurface` 收到原版 `IOSurface` 的源码步骤。补丁已列入
[`patches/xnu/series`](../patches/xnu/series)。这是源码/主机回放材料，不是实机资格。
`docs/STATUS.md` 仍以 P3.2 / 0609 为公开资格记录。

## 当前阻塞

`0621`/`0622` 已拆开类名和服务名：内置根改名为 `KebabSurfaceRoot`，原版路径等待
`IOCoreSurfaceRoot`。当前问题是双栈残留：

- `board.toml` 预链接原版 `IOSurface` / `IOMobileGraphicsFamily` / `IOGPUFamily`；
- `NativeLegacyDisplay` 只接受 `metaCast("IOSurface")`；
- 内置 `KebabSurface.cpp` 仍编译，且在本补丁之前仍匹配并注册 `KebabSurfaceRoot`；
- USB capture source 2/3 仍按内置整数 ID 查表。

两套对象、ID 表、用户客户端和内存模型不互通。后续表面寿命、抓帧和 GPU BO 导入会对不上。

## 本分支新增补丁

这些补丁接在当前 series（含 `0621`–`0624` 与临时 `0699`）之后。

| 补丁 | 作用 | 不做的事 |
| --- | --- | --- |
| `0625-kebab-orig-iosurface-unpublish-builtin-surface-root.patch` | 从 KEBAB `KernelConfigTables` 去掉 `KebabSurfaceRoot` personality；`start` 不再 `registerService` | 不停编译 `KebabSurface.cpp`；不删除旧 framebuffer/scaler 翻译单元 |
| `0626-kebab-orig-iosurface-reject-builtin-surface-capture.patch` | USB capture source 2/3 明确返回 95，不再把内置 ID 当成 compositor 帧 | 尚未改接到原版 IOSurface 像素抓取 |
| `0627-kebab-orig-iosurface-selftest-original-roots.patch` | 自测按名字等待 `IOCoreSurfaceRoot`，显示等待 `IOMobileFramebuffer`；清单不再写内置类名 | 不把 selector 13 的内置 `limits[0x16]==1` 套到原版根上凑 PASS |

`KebabSurface.cpp`、未启动的 `KebabAppleCLCD` 和未启动的 `KebabSoftwareScaler` 仍留在树里，供后续阶段隔离。背光仍挂在未 start 的旧 framebuffer 上，本批补丁不假装亮度已恢复。

## macOS 上调用

正常内核构建会按 `patches/xnu/series` 自动打上这些补丁。若已有一棵打完
`orig-display-migration` 当前 series 的 XNU 工作树，也可以单独调用：

```sh
scripts/apply-orig-iosurface-patches.sh /path/to/xnu-work
```

主机回放检查（需要本机已有 pristine `xnu-8796.141.3` / `1b191cb`）：

```sh
python3 scripts/tests/orig-iosurface/run-replay-checks.py --xnu /path/to/xnu-8796
```

构建仍走现有 P33 / `unixnu build kernel` 流程。只刷已确认设备的 `boot_b`。不要写
userdata，不要重放 PAS13/`PIPAGPU`。

## 建议实机核对（尚未做）

仅 `boot_b`：

1. ioreg 中名为 `IOCoreSurfaceRoot` 的服务来自原版 IOSurface；没有 `KebabSurfaceRoot`。
2. 原版框架 create/lookup/map 一个小表面，记录 ID、宽高、stride、alloc。失败保持失败。
3. backboardd 仍能 swap/retire。
4. USB capture source 2/3 返回失败，而不是黑帧或空表成功。
5. 后段帧与人工 UI 分开记录。服务注册、进程存活、前 4 帧启动 logo 都不算完成。

保留硬件 Root/nonce、既有 class bank/systembag、加密 Data、原版 MACF/ACL/Sandbox、
原 watchdog。`supportedFrameInfo` 保持 20H392 三参数。

## 后续阶段（本批补丁未做）

1. 把仍编译的 `kebab_surface_*` 生产调用隔离或改接原版 IOSurface。
2. 停止编译内置表面对象；删除旧 framebuffer 前先给背光一个不依赖内置表面的绑定位点。
3. 在只有原版 IOSurface 的内核上重新资格化表面寿命与后段帧。
4. 然后才做 A650 对原版 IOSurface 的 GPU BO 导入。
5. scaler：预链接供体确认的原版提供者，或继续明确 `MaxNumLayers=1`。不得重新 start
   内置 `KebabSoftwareScaler`。

不引入 MiniIOSurface，不放宽 Sandbox，不把 kext load 返回 0 写成迁移完成。
