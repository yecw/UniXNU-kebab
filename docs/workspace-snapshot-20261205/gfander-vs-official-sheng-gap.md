# GFander ≠ 官方 / sheng：未对齐清单（对齐 backlog）

- 日期：2026-12-05（只读盘点；**不构建、不刷机、不改代码**）
- 对象：`GFander-kebab`（及本工作区 16K fork 仍沿用的 GFander 形状）
- 对照：
  - 官方设备形状：`refs/UniXNU-sheng/board.toml`（schema 2 + components + 官方 archives）
  - 同 SoC 接线样板：`refs/alioth/board.toml`（SM8250；sheng 是 SM8550 / iPadOS 27，硬件细节以 alioth 为准）
  - 官方树：`UniXNU/`（`components.toml`、`scripts/unixnu/*`、`patches/xnu/*`）
- 关联（不重复正文）：
  - `docs/gfander-missing-files-plan.md` — 打包链缺文件 / XNUPAY01
  - `docs/gfander-firmware-loader-plan.md` — 26 KB DarwinBoot / loader
  - `docs/selfdev-to-reference.md` — stevedang 4K 自研→参考（符号级）
  - `docs/shengufs-migration.md` — UFS→ShengUfs 单向门
  - `GFander-kebab/docs/REPOSITORY-LAYOUT.md:17-28` — GFander 自认的 format-2 差距
- **执行纪律**：本文件只列 backlog；**实际对齐排在当前 UI/亮度墙之后（最后做）**。
  动手时仍遵守「禁止自研」：先引用参考文件:行号，找不到就停。

### 对齐口径

| 词 | 含义 |
| --- | --- |
| **官方** | UniXNU catalog 组件、`unixnu` 驱动、官方 `patches/xnu/*`、schema_version=2 设备仓 |
| **sheng 形** | sheng 的 board/components/archives/runtime/bootimg 接线方式（不指照搬 iPadOS 27 / Adreno740） |
| **alioth 形** | 同 SM8250 的组件与 boot-arg 集合（UFS stream、GOP offline-legacy-*、USB debug） |
| **GFander 私有** | 仅在 GFander 补丁/脚本/二进制里、官方 catalog 无同名组件或同布局产物 |

**不是对齐目标的东西**（刻意保留差异）：页大小 16 KiB、供体 `20H392`、板级地址（GIC/UFS/FB `0x9c000000`）、KB2000 userdata LBA。对齐的是**接线形状与组件**，不是换 OS 大版本。

---

## 0. 一句话

GFander 是「旧 format + 463 条板级补丁 + 私有 UFS/USB/显示/GPU + 可选 XNUPAY01 loader」；
sheng/alioth 是「schema 2 + `[components]` + 官方 archives（ShengUfs/RamBlock/Gop/USB debug）+ FAT/`unixnu bootimg`」。
本工作区 16K 线已部分改用官方 FAT payload，但 **defconfig / stubs / 补丁形态 / 未接组件** 仍是 GFander 形状。

---

## 1. 总表（按建议对齐顺序）

优先级：**P0 形状/构建入口 → P1 存储 → P2 诊断/显示 → P3 输入/电源 → P4 GPU → P5 清理私有补丁**。
状态列针对 **本工作区当前 16K 用法**（相对 GFander 上游可能已部分替换）。

| ID | 项 | GFander / 本树 | 官方·sheng / alioth 目标 | 参考出处 | 状态 | 优先级 |
| --- | --- | --- | --- | --- | --- | --- |
| A1 | board schema | 无 `schema_version`；无 `[components]`；无 `[bootimg.image]`（`docs/gfander-missing-files-plan.md:45`） | `"schema_version" = 2` + `[components].include` + bootimg | sheng `board.toml:1,103-109,117-118`；GFander 自认 `REPOSITORY-LAYOUT.md:23` | 未对齐 | P0 |
| A2 | 内核构建入口 | `script = "scripts/build-xnu-16k-kebab.sh"` standalone（`GFander-kebab/board.toml:42-43`） | `./unixnu kernel` + `patch_series` 分层（arch/soc/os/device） | sheng `board.toml:18-22` | 部分（本树有 16k 脚本，未迁官方 series） | P0 |
| A3 | defconfig 组件开关 | `NATIVE_UFS/RAM_BLOCK/LEGACY_DISPLAY/ADRENO/VERIFIED_ROOT/BOOT_PROGRESS=n`；靠 `kebab_stubs`（`configs/kebab_defconfig:14-25`） | alioth/sheng 开 UFS+RamBlock+显示+owner 链 | alioth `configs/alioth_defconfig`；sheng archives | 未对齐 | P0 |
| A4 | archives 接线 | `build-arm-driver.py ArmDT/ArmCpu` + `build-kebab-stubs.py`（`board.toml:47-53`） | `component:ShengUfs` / `RamBlock` / `Gop…` / `build-sheng-source-storage.py` / `build-gop-legacy-display*.py` | sheng `board.toml:20`；alioth `board.toml:86-150` | 未对齐 | P0 |
| A5 | 弱桩代替组件 | `scripts/kebab_stubs.c` + `CONFIG_XNU_EXTRA_LD_ARCHIVES=…libKebabStubs.a` | 参考用 `package/LinkStubs.c`/`BootProgressStubs.c` + 真组件；禁止长期 stubs | `docs/selfdev-to-reference.md:27-34`；AGENTS「禁止自研」§3 | 未对齐 | P0 |
| B1 | 根存储 | 补丁内建 `kebab_ufs`（`0070/0071/0072/0158/…`）；`CONFIG_XNU_NATIVE_UFS=n` | **ShengUfs** + `native-ufs-root=1` + source-storage / verified policy | sheng archives；alioth `board.toml:90-96,474-479`；`docs/shengufs-migration.md` | 未对齐 | P1 |
| B2 | Data / scratch | GFander 自有 userdata/APFS 方案；非 RamBlock seed 形 | **RamBlock** + `native-ram-block` / Data seed；alioth 说明 `board.toml:484-486` | 同上 | 部分（本树有 RamBlock 尝试，非 sheng 形闭环） | P1 |
| B3 | IOStorage / 绑定 | 手写 / `0173` prelink 绑定 / `driver-standardization` 私有路径 | `build-sheng-source-storage.py` 或 `build-storage-bindings.py --component NativeUfs` | alioth `board.toml:91-96`；`docs/shengufs-migration.md` §1 | 未对齐 | P1 |
| B4 | 根选择 | `rd=ufsroot0` / kebab rootdev 旁路 | `/chosen/root-matching`（**不用 `rd=`**） | alioth `board.toml:1065`；sheng ADT | 未对齐 | P1 |
| B5 | owner-root / policy | GFander owner manifest / Preboot 私有文件链 | 官方 OWNER_* + `root-policies.bin`（sheng）或 picasso 128 KiB 策略 | sheng `payload.root_policies`；`docs/shengufs-migration.md` §1.2 | 部分 | P1 |
| C1 | payload 格式 | 上游可走 `XNUPAY01` @0x800000 / 96 MiB（`pack-xnupay.py`/`repack-firmware.py`） | 官方 FAT `KEBABESP` + `scripts/unixnu/payload.py` | `docs/gfander-missing-files-plan.md:32-34,69`；sheng `volume=SHENGESP` | **本树已偏官方 FAT**；勿回 XNUPAY | P0（冻结） |
| C2 | boot 封包 | 无私有 `pack-boot.py`；或 stevedang `pack-bootimg.sh` 手工 | `[bootimg]` + `unixnu bootimg` / 设备仓 pack 脚本 | sheng `board.toml:103-109`；`docs/gfander-missing-files-plan.md:45` | 部分 | P0 |
| C3 | DarwinBoot | 预编译 26 KB、认 `XNUPAY01`；源码不在公开树 | 官方 `drivers/DarwinBoot`（FAT；8796 CommandLine） | `docs/gfander-firmware-loader-plan.md`；`docs/gfander-missing-files-plan.md:93-96` | **本树用官方/自编 loader**；丢弃 26 KB | P0（冻结） |
| C4 | 私有打包脚本 | `strip_ctf`/`check_loader`/`pack-payload`/`pack-boot` 仅个人机 | 不需要；用官方 unixnu | `docs/gfander-missing-files-plan.md:15-20` | 放弃补齐 | — |
| D1 | USB 控制台 | 补丁 `0091/0092` CDC-ACM（kebab_usb） | **QcomXnuUsbDebug** 组件 | alioth `board.toml:137`；`refs/usbdebug`；`docs/selfdev-to-reference.md:93-94` | 未对齐 | P2 |
| D2 | BootProgress | `CONFIG_XNU_BOOT_PROGRESS=n`；`package/BootProgress.c` 在树未按官方配方编 | alioth `build-boot-progress.py` + `zzz-boot-progress`；或 pipa reduced | sheng/alioth；`docs/selfdev-to-reference.md:76-78` | 未对齐 | P2 |
| D3 | 显示路径 | 板级 display 补丁 + 后续 GOP 枚举私有里程碑；defconfig `NATIVE_LEGACY_DISPLAY=n` | **GopFramebuffer** + `offline-legacy-*=1` 全集 | alioth `board.toml:501-586`；sheng `build-gop-legacy-display-27.py` | 部分（本树有 GOP/CPU 呈现，未完全 sheng 形） | P2 |
| D4 | 亮度 / IOMFB | GFander 0433–0440 / 0561–0562 私有探针与 BrightnessControl 绑定 | 先跟 GFander **已验收参考补丁**；长期对 sheng `backlight=1` + 官方 backlight 文档 | `UniXNU/docs/drivers/sheng-backlight.md`；GFander CONTINUOUS 0561/0562 | 进行中（亮度墙） | **当前优先；非本 backlog** |
| E1 | HID / 触摸 | 补丁 `0098/0100/0101/0132…` Synaptics 路线 | **ShengHidInput** + 板级触摸核心（硬件不同不能照搬 NT36532） | alioth `board.toml:150`；`docs/selfdev-to-reference.md:68` | 部分 | P3 |
| E2 | 电源 / PMGR | 板级补丁杂糅；`ShengPlatformPower` 非默认 archive | `sheng-pmgr` / `build-platform-power.py` | pipa/alioth；HANDOFF 官方配方记录 | 部分 | P3 |
| E3 | RTC / 时钟 | GFander `hios-rtc-offset-v1`（`WATCHDOG-CLOCK-20261030.md`） | 对 sheng/官方 RTC 文档逐项核对后替换私有偏移文件语义 | 本树已移植 sheng-style RTC 补丁（t12rtcsheng） | 部分 | P3 |
| F1 | GPU | 私有 `KebabA650*` / `build-native-adreno-kits.py`；defconfig ADRENO=n | alioth：**Adreno650** + PM4/Firmware kits；sheng：Adreno740（勿直接抄） | alioth `board.toml:130`；sheng `Adreno740` | 未对齐 | P4 |
| F2 | Metal | 20H392 ABI 自研资格链 | 官方 AdrenoMetal 声明 iOS17+；不可直接拷 vtable | GFander `STATUS.md` / Metal checkpoint | 未对齐 | P4 |
| G1 | 补丁 series | `patches/xnu-8796-kebab/` 文件名排序 ~463；与官方 series 冲突面大（`kebabwork/gfander-patch-comparison.txt`：CONFLICT 412 / HAVE 12） | 官方 `arch:/soc:/os:/device:` series + 最少板级补丁 | sheng `patch_series`；comparison 文件 | 未对齐 | P5 |
| G2 | 早期控制台 | `KebabEarlyConsole` / `0034–0039`（GFander 自有，已验证） | 官方无同名；保留为板级参考实现，勿再扩探针 | `drivers/KebabEarlyConsole`；对比时算「有参考的板级」 | 保留 | P5（只减探针） |
| G3 | porting record | 无完整 `porting.toml` / 官方 CI | 官方 migration + device record | `REPOSITORY-LAYOUT.md:24` | 未对齐 | P5 |

---

## 2. 组件对照（sheng/alioth 有、GFander defconfig/archives 未接）

| 官方 / sheng·alioth 组件 | GFander 现状 | 对齐动作（日后） |
| --- | --- | --- |
| `ShengUfs` | `CONFIG_XNU_NATIVE_UFS=n`；用 `0070+` kebab_ufs | 接组件 + 删 kebab_ufs 补丁组；策略体积走 picasso 128 KiB 形（见 `shengufs-migration.md`） |
| `RamBlock` | `NATIVE_RAM_BLOCK=n` | `component:RamBlock` + storage bindings `--subset` |
| `GopFramebuffer` + legacy display 配方 | `NATIVE_LEGACY_DISPLAY=n` | `build-gop-legacy-display*.py` + `offline-legacy-*` |
| `QcomXnuUsbDebug` | CDC 补丁 | feeds + `component:QcomXnuUsbDebug`；删 `0092` 类 |
| `AppleKeyStoreState` | 后补丁/资格链自建 | `component:AppleKeyStoreState` + `aks=1` |
| `VerifiedRoot` / source-storage | PROBE=n；owner 私有链 | `build-sheng-source-storage.py` 或 picasso policy 生成器 |
| `ShengHidInput` | 触摸补丁内建 | 接组件；kebab 触摸核单独对照 GFander 0098 路线，不抄 sheng NT 面板 |
| `XnuPrelink` / `DarwinBoot`（firmware packages） | 手工 prelink / 外部 UEFI | board `packages` 含 `{tree}/drivers/DarwinBoot`；prelink 走 kit |
| `Adreno650`（alioth） | 私有 A650 kit 树 | 以 alioth/Adreno650 替换 `KebabA650*`，不要用 sheng Adreno740 |
| `SoftwareAES` | `NATIVE_AES=n`；另有 0184+ 资格 | 按官方 SoftwareAES pin + 20H392 ABI 复核（GFander A3 已记） |

---

## 3. 打包 / loader（已有结论，对齐时只确认「不走回头路」）

| GFander 私有 | 官方替代 | 决定 |
| --- | --- | --- |
| `XNUPAY01` + 26 KB DarwinBoot | FAT + 官方 DarwinBoot | **禁止回退**（`gfander-missing-files-plan.md` §0.4–0.5） |
| 个人机 `strip_ctf`/`check_loader`/`pack-payload`/`pack-boot` | `unixnu payload` / bootimg；内核无 CTF 则无需 strip | **不补齐私有脚本** |
| `repack-firmware.py` 96 MiB | 本树 FAT / FV 布局 | 仅当模板与当前 loader 一致时用；默认官方链 |

---

## 4. 补丁面（数量级，不对齐细节表）

- GFander：`patches/xnu-8796-kebab/` ≈ 463+（本树还加 16k-compat）。
- 与当时 4K/官方对比快照：`kebabwork/gfander-patch-comparison.txt` → **CONFLICT 412 / HAVE 12**（不是逐条等价表；对齐时按子系统重开，不要盲目 merge）。
- stevedang 4K 自研盘点（不同 XNU 线，但「哪些是探针该删」可借鉴）：`docs/selfdev-patches-inventory.md`（纯自研 124）。
- **对齐策略**：按 §1 子系统接入官方组件后，**整组删除**对应 kebab_* 补丁；禁止在 CONFLICT 上逐文件「揉」。

---

## 5. 建议执行顺序（最后做时照此勾）

1. **冻结 loader/payload**：确认只用官方 DarwinBoot + FAT；文档勾掉 C1/C3。
2. **schema 2 骨架**：`schema_version`、`[components]`、`patch_series`、`[bootimg]`（A1/A2）；先能 `./unixnu` 驱动，不换存储。
3. **删 stubs / 接 Arm* 真组件**（A4/A5）。
4. **ShengUfs + RamBlock + root-matching**（B1–B5）；userdata 按 `shengufs-migration.md` 单向门。
5. **QcomXnuUsbDebug** 换控制台（D1）——高风险，单独立项。
6. **GopFramebuffer + offline-legacy-*** 收束显示（D3）。
7. **ShengHidInput + 板级触摸**（E1）。
8. **Adreno650 官方组件替换 KebabA650\***（F1）。
9. **补丁大扫除**（G1/G2）：只留板级必要 + EarlyConsole。

每步提交信息必须写：`参考: <文件:行号>`；找不到参考则停。

---

## 6. 明确不在本 backlog 里的「当前工作」

- 亮度 / IOMFB library `ready=0`（0562）、CA `set_enabled(false)` 灭屏栈 —— 继续跟 GFander 已有参考补丁与 Soft 采集，**不要借机开 ShengUfs 大迁移**。
- Soft/fastboot 掉线恢复、刷机验证 —— 独立于对齐。

---

## 7. 修订记录

| 日期 | 说明 |
| --- | --- |
| 2026-12-05 | 初版：从 missing-files / firmware-loader / selfdev / shengufs / REPOSITORY-LAYOUT / board·defconfig 对照汇总结单；对齐执行排最后。 |
