# GFander iOS16 / XNU 8796 / 16 KiB 线：当前进度（2026-12-01）

用户决定从 4K iPadOS17 线切到 GFander 线后，本文件记录已完成的构建与产物。

## 已完成

| 步骤 | 结果 | 证据 |
| --- | --- | --- |
| 16K 内核构建 | ✅ 成功 | `GFander-kebab/build/xnu/kernel.macho`（463 板级补丁 + 5 compat；`XNU_NATIVE_PAN=1` 修掉 `Invalid register name "pan"`） |
| 参考源码 | 复用 | `GFander-kebab/refer/*` 软链到 `kebabwork/xnu8796/refer/*` 与 `kebabwork/xnu8796/xnu`（xnu-8796.141.3） |
| donor kernelcache | ✅ 提取并校验 | `kebabwork/ipsw16/kernelcache20H392.macho`，sha256 `2ec297bac95bcba01046fd0148e97e7e5885c05a6c18827f39f534ba375c1221`，与 `GFander-kebab/docs/BUILD-BASELINE-20261029.md` 记录的 donor 一致 |
| prelink（GFander 原位工具） | ✅ 成功 | `kebabwork/prelink-16k.bin` 62,234,624 B；命令：`scripts/p1-run/prelink-fix/emit_prelink.py --root apfs --root AMFI --root zlib --slide=-0x1effcdc8000 --early-security-init AMFI=0xfffffff005703c54` |
| payload + ADT | ✅ | `kebabwork/out16/kebab/payload/payload.img`（64 MiB，ADT 由 `make-kebab-adt.py` 生成） |
| boot 镜像（两个候选） | ✅ | `kebabwork/unixnu-kebab-16k-prelink-gfloader.img` sha256 `ce348f31…`（GFander 26KB loader 固件）；`kebabwork/unixnu-kebab-16k-prelink-fix3-oldfw.img` sha256 `999c8d7a…`（bigheap 旧固件） |

## 与 Nov17 的路线差异

Nov17 走的是 **native（无 prelink）**，`kernel-16k-plan.md` 已论证它会丢掉 13 个 Apple kext。
本次走的是 GFander **真正验证过的路线**：prelink 到 iPhone X 20H392 kernelcache。

## 待办

1. 首次上机（需用户当次确认只刷 `boot_b`）：先用 `gfloader` 候选（loader 布局与 8796 一致），失败再看 `fix3-oldfw`（bigheap 固件日志慢但能加载 payload）。
2. boot_args 布局（8796 `BOOT_LINE_LENGTH=608`/`memSizeActual@0x2d8`）与 `topOfKernelData=0` 的修复验证。
3. GFander 打包链缺失文件（`strip_ctf.py`/`check_loader.py`/`pack-payload.py`）：后台调研中，见 `docs/gfander-missing-files-plan.md`（plumbing）与 `docs/gfander-firmware-loader-plan.md`（gfander-reuse）。
4. 20H392 userdata/root 重建（最后做，不可逆）。

## 2026-12-01 续：公开资料与主机侧补齐

| 项 | 结果 |
| --- | --- |
| 公开仓库 | `kebabwork/mined-repos/`：`kebab-UEFI`（含 `BootManager.c:1459-1503` XNUPAY01 格式源码与预编译 PE）、`KebabCPU`、`KebabEarlyConsole`、`UniXNU-kebab-full`（全历史，含 `origin/ios16`） |
| 缺失脚本结论 | `strip_ctf.py`/`check_loader.py`/`pack-payload.py` 从未进入任何公开 git 历史（真私有）；payload 格式已由公开源码补齐，无需这些脚本 |
| 20H392 userdata | ✅ 用 Nov17 的 `kebabwork/xnu8796/scripts/unixnu/userdata.py` 构建：`kebabwork/xnu8796/out/kebab/userdata/userdata-root.img`，8,380,219,392 B，sha256 `2c2aca3f…`；OS 5,635,081,728 B @0x100000、SystemOS 2,743,074,816 B @0x150000000（报告 `userdata-root.json`） |
| GFander 格式 boot 镜像 | ✅ 新增 `GFander-kebab/scripts/pack-xnupay.py`（按公开 XNUPAY01 结构）；用它把 prelinked 16K 内核 + ADT 装进 96 MiB 容器：`kebabwork/unixnu-kebab-gfander-16k-prelink.img`，sha256 `5dbfa32e…` |
| 已删除内容 | 清理磁盘时删除了 Nov17 的旧 16K 诊断镜像（fix3/fix5/fix9 等），其二进制不再可用；后续 bootstrap 修复只能按参考重新推导（GFander 固件/loader 这条路可能不需要它们） |

## 下一步（设备侧，需用户）

1. 进 fastboot：`vbmeta_a`（关校验）+ `unixnu-kebab-16k-repair.img`（验证 ABL/内核）；
2. 授权后写 userdata（8.4 G）：`fastboot flash userdata kebabwork/xnu8796/out/kebab/userdata/userdata-root.img`；
3. 试 GFander 格式镜像：`kebabwork/unixnu-kebab-gfander-16k-prelink.img`（boot_b 或 boot_a）。

## 2026-12-03 00:00：16K 卡点定位 = 早期 FB 别名的 L1 表项为空

**证据**（boot_b 刷 `kebabwork/unixnu-kebab-16k-probe.img`，sha `46721ef5`）：
- 屏幕：`KEBAB EARLY PANIC: phystokv: illegal PA: 0x0; avail 0xc4e48000 top 0xc4e30000 ... @arm_vm_init.c:405`
- 探针 0485 把 `avail_start`、`topOfKernelData`、LR 打进 panic：两者都非 0，所以不是 0464 修的那个字段；
- 用 `llvm-addr2line -i` 对 `arm_vm_init.o` 的调用点（`arm_vm_init+0xabc`）解析出内联链：
  `phystokv ← kebab_early_map_final:1892 ← arm_vm_init:2258`。

**根因**：16K 下 `KEBAB_EARLY_FB_VA = VM_MIN_KERNEL_ADDRESS + ARM_TT_L2_SIZE`（32 MiB）所在的
L1 表项在 `cpu_tte` 里是空的；16K 版 `kebab_early_map_final()` 只写了
`assert(l1 & (VALID|TYPE) == ...)`，assert 在本构建里不生效，随后 `phystokv(0)` panic。
4K 参考补丁 `UniXNU-kebab-4k/patches/xnu/10063-kebab-early-alias.patch:30-38`
本来就有“空 L1 则 `alloc_ptpage(TRUE)` 分配 L2 表并装表项”的分支。

**修法**：`patches/xnu-8796-kebab/0486-kebab-allocate-early-fb-alias-l2.patch` 按 4K 参考补回该分支。
0464 的 topOfKernelData 修复保留（本轮未触发，但它是另一条已记录的自研兜底）。

## 2026-12-03 00:16：真因 = `LOW_GLOBAL_BASE_ADDRESS` 的 L1 表项为空

`phystokv` 改 `noinline` 后 panic 的 `lr` 是真实调用点 `0xfffffe00065f05dc`，反汇编为：

```
ldr x8, [cpu_tte, #0x3ff8]   ; cpu_tte[2047]，LOW_GLOBAL_BASE_ADDRESS 的 L1 格
and x0, x8, #0xfffffffff000  ; x8 == 0
bl  _phystokv                ; phystokv(0)
```

`LOW_GLOBAL_BASE_ADDRESS` 在 `-UARM_LARGE_MEMORY` 下是 `0xfffffff000000000`（L1 索引 2047）。
`cpu_tte` 是刚 `alloc_ptpage` + `bzero` 的新表，`arm_vm_prot_init()` 没有填这一格，
所以 `phystokv(((*cpu_l1_tte) & MASK))` 拿到 PA 0。

**关键教训**：`refer/xnu` 的工作树里早就有这段修复（还有 `phystokv` 的 PA0 打印），
但构建脚本是 `git clone --shared refer/xnu .cache/xnu-work`，克隆的是 **HEAD**，
工作树里的未提交修改永远进不了 build。只有 `patches/xnu-8796-kebab/*.patch` 里的才会生效。

**修法**：`0489-kebab-install-low-global-l2-table.patch` 把 refer 工作树里那段逻辑正式落成补丁
（空表项时 `alloc_ptpage(TRUE)` 建零页 L2 表并装表项）。0486 的 FB 别名修复保留（另一格）。
0485/0487/0488 是诊断探针，定位完成后应移除。

## 2026-12-03 00:45：USB 全量日志打通，内核跑到 mountroot

**构建/参数**（镜像 `6b210b56`，boot_b）：
- 构建脚本加 `LARGE_MEMORY_DEFINE=-DARM_LARGE_MEMORY=1`（`0041` 只在 PLATFORM=MacOSX 分支设置，
  而 SDKROOT=iphoneos 走不到；不开它 `VM_MIN=0xffffffe000000000` 与链接地址
  `0xfffffe0006004000` 不在同一布局，`kebab_early_map_final` 的断言必挂）。
- `0486` FB 别名 L2 表、`0489` LOW_GLOBAL L2 表（都在表项为空时分配）。
- ADT 必须用 `make-kebab-adt.py --development-boot --owner-boot-manifest <json>`：
  前者写 `mix-n-match-prevention-status`/`boot-nonce`，后者写 `boot-manifest-hash`；
  否则 AppleImage4 在 `mpo_policy_init` 里分别 panic
  `failed to get mix-n-match policy: 2` / `failed to get previous stage manifest hash: 2`。
- 启动参数加 `kebabusb_early=1`（USB 日志从 `kernel_bootstrap` 起可用）、
  `kebab_pmgr_nub=1`（`0169` 的 provider-less ApplePMGRNub，AMFI 的 `No PMGR?` 必需）、
  `kebab_pon_write=1`（panic 命令循环的 `FASTBOOT` 复位，主机可无按键回引导器）。

**实机日志**（USB，`logs/live-16k-usb.log`）：FIPSPOST 全 PASS → AppleImage4/AMFI 加载 →
`bsd_init` → `AppleCLCD 1080x2400 … presented as 1125x2436` → PMGR nub → `bsd_autoconf` →
APFS module start → UFS `userdata` LUN 0 107811 MiB read-only → `vfs_mountroot` →
`apfs: unable to root from devvp: 2` → `panic: cannot mount root, errno=19`。

**结论**：内核/驱动链已经到 root mount，只缺设备上的 20H392 userdata。下一步刷
`userdata-root.img`（8.38 GB，sparse 化后写 userdata），已获用户当次同意。

## 2026-12-03 01:15：APFS root 的尺寸约束（userdata 必须扩到分区大小）

**探针**（`0490`，镜像 `56ae5d5e`）：UFS 驱动在 root 设备 ready 后读 block 0：
`KEBAB UFS: block0 … nxsf 4e585342 bs 4096 blocks 1375744` → 设备上确实是我们的 APFS 容器
（NXSB、4096、1,375,744 块 = 5.6 GB），读路径正确。

**但**：`apfs_vfsop_mount` 仍在更早的分支返回 `2`（`unable to root from devvp`），
而 GFander 的成功日志能走到 `disk1s1 failed to find named root snapshot`。差异是：
他的 userdata 容器**扩到了整个分区**（241 GB），我们的只有 5.6 GB。

**分区实际大小**：`fastboot getvar partition-size:userdata` = `0x1A523DB000`
= 113,033,560,064 B（107,811 MiB）——这台是 **128 GB SKU**，不是 256 GB。
UFS 驱动打印的 107811 MiB 是对的，board.toml 里 241 GB 的假设只适用于 256 GB 机。

**做法**：`diskutil apfs resizeContainer` 把容器扩到 113 GB（与分区逐字节一致），
补建 `Data`/`Preboot` 卷（角色 D/B），再用官方 sparse 工具整盘打包（约 5.27 GB 文件、
FILL 由 ABL 展开成完整 113 GB）。刷完后 userdata 就是完整的 113 GB APFS 布局。

## 2026-12-03 01:50：内核 → bsd_init → launchd exec（当前进度）

**验证参数**（`kebabwork/unixnu-kebab-16k-nonowner.img`，`0d916fff`）：
GFander qualification 日志里的 boot-args 去掉调试工具/owner 组后可用：
`ufsmedia=1 ufsmedia_root=2`（UFS IOMedia + APFS 卷 UUID 匹配）、
`kebab_pmgr_nub=1`、`kebab_pon_write=1`、`kebab_cs=15`、`kebab_dsc=1 kebab_dsc_map=1`、
`kebab_qsee_utc=<host epoch>`、`kebab_qsee_probe=1 kebab_qsee_time=1` 等。
**不要**带 `kebab_apfs_tool`（无 tooling profile 时 `kat_policy()` 直接 panic）、
`kebab_apfs_probe`（prepare 失败 panic）、`kebab_owner_dsc=1`（要求原版 SystemOS RO 挂载）。

**日志链路**：FIPSPOST → AppleImage4/AMFI → `bsd_init` 全流程 → APFS `disk1s1` 挂载
（`root-matching` UUID `DADD93F8…`）→ `bsd_init: done` → QSEE keymaster/UTC →
`load_init_program` → `/sbin/launchd`。剩两道墙：

1. **无 static trust cache**：`/System/Library/Caches/com.apple.kernelcaches/static.trustcache` ENOENT；
2. **无 dyld shared cache**：`/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64` ENOENT，
   `kebab_dsc=1` 计划被拒；AMFI 判 `/sbin/launchd` 为 adhoc/CT policy 0 → SIGKILL → panic。

**根因**：根卷是 IPSW 的 OS **更新容器**（`SydneyUpdate20H392.D22D221OS`），不是安装后的布局；
安装后的 **Preboot/Cryptex**（DSC + static trust cache + SystemOS）和 **Data**（keybag）
在我们的 userdata 里是空卷。GFander 的 userdata 是 STORAGE-PLAN 的完整安装布局。
下一步应按 `refs/UniXNU-kebab/docs/STORAGE-PLAN.md` 建立 Preboot/Data/SystemOS 内容，
或改用 GFander 已验证的 userdata 布局。

## 2026-12-03 02:50：启动镜像已就绪；userdata 的 owner 布局还差安装卷组

**已就绪（boot_b 可直接用）**：`kebabwork/unixnu-kebab-16k-tcbundle.img`（sha `cdc1d258`）
- 内核：large-memory + LOW_GLOBAL/FB L2 修复 + UFS block0 探针；
- payload：`--development-boot --owner-boot-manifest --root-match-volume-uuid DADD93F8… --trust-cache`；
- sidecar：`kernel.macho.trustcache` = 1 模块 **trust cache bundle**（66,272 B，DarwinBoot
  `ValidTrustCaches()` 同算法验过），内核日志 `loaded external trust cache module: 0`；
- 启动参数：`ufsmedia=1 ufsmedia_root=2 kebab_pmgr_nub=1 kebab_pon_write=1 kebab_cs=15
  kebab_dsc=1 kebab_dsc_map=1 kebab_qsee_utc=…`（不含 `kebab_apfs_tool`/`kebab_apfs_probe`/
  `kebab_owner_dsc`）；
- 实测：`bsd_init` 全流程 + APFS root + launchd/dyld `tc=hit platform=1` + DSC 映射成功；
  最后卡在 `cs_invalid_page`（DSC 子缓存页没有原始 CodeDirectory 签名）。

**mtime 方案已证伪（自研，禁止）**：把 DSC 文件 mtime 设为 0 后日志变成
`cs_mtime:0.0 == mtime:0.0` 仍然 `rejecting invalid page … signed:0 validated:0`。

**参考路线（明天做）**：owner DSC 需要原版 SystemOS 只读媒体：
1. Preboot 卷上放 `/private/preboot/.hios-systemos-v1.apfs` = `SystemOS.apfs.raw`
   （2,743,074,816 B，sha256 `9cd738f3…` 与 `0214` 的 `kebab_cryptex_stage_sha256` 完全一致；
   mode 0600、uid/gid 0、nlink 1）；
2. `/private/preboot` 必须是 Preboot 卷的**挂载点**（`0218` 检查 `vnode_mount`/dev_t）；
3. 启用 `kebab_cryptex_media=1 kebab_owner_dsc=1`，内核会挂 SystemOS 到
   `/private/preboot/Cryptexes/OS`，`0222` 校验 UUID `8f970452…`/43 文件/42 subcache，
   `0226` 安装 43 个原始 CodeDirectory 签名。

**今天试过但不行**：在 IPSW 的 OS 更新容器上用 `diskutil apfs addVolume -role D -groupWith`
补 Data 卷失败（`-69624`），Preboot 能加但不成为 volume group；内核日志
`Volume … is not in a volume group`。正确做法是按 `refs/UniXNU-kebab/docs/STORAGE-PLAN.md`
的安装布局建卷组，而不是在更新容器上补卷。

## 2026-12-03 23:40：C1 owner DSC 卡在 AMFI CT policy 0 —— sidecar 缺 SystemOS trust 模块

**证据**（`live-16k-usb.log`，镜像 `unixnu-kebab-16k-csfix-c1.img`）：
- `attempting to load 1 external trust cache modules` / `loaded … module: 0`（只有 OS StaticTrustCache）；
- owner 链 PASS：`KEBAB OWNER DSC: … PASS`、`KEBAB CRYPTEX: … SystemOS … PASS`、`post-mount original split plan PASS`；
- `AMFI: dyld_shared_cache_arm64 is adhoc signed` → `unsuitable CT policy 0` →
  `KEBAB DSC: original signature dyld_shared_cache_arm64 rejected (1)` → deferred map 失败。

**根因**：boot sidecar `kernel.macho.trustcache` 是 1 模块 bundle（66,272 B），不含
Cryptex1,SystemTrustCache；DSC 的 cdhash 只在 SystemOS 模块里（087-86593，61 条）。

**修法（参考，非自研）**：
- `refs/nuwa/scripts/build-ios16-system-trust-bundle.py`：OS StaticTrustCache（087-86698，2760）
  + Cryptex1,SystemTrustCache（087-86593，61）拼成 DarwinBoot 2 模块 bundle；
- 产物：`kebabwork/original-static-system-trust.bundle`（67,764 B，sha256 `eb1475f6…`），
  含 DSC cdhash `2e6af99c2bbd9042f6b658b58739b6265cb3c46d`；
- 写入 C1 FAT payload 的 `EFI/UniXNU/Payloads/kernel.macho.trustcache`，再嵌回 FD@0x300000，
  按 `repack-firmware.py` 的 ANDROID!+FV 布局 splice 成新镜像。

**本轮产物（待用户确认后刷 `boot_b`）**：
- `kebabwork/unixnu-kebab-16k-csfix-c1t.img`（74,199,040 B）
- sha256 `4fe9627c315a26cc4e59447745b547b16e5706384bdafc7e04d5f1f686cea5ac`
- 期望日志：`attempting to load 2 external trust cache modules`、
  `loaded … module: 0` + `module: 1`、`43 original CodeDirectory signatures installed`，
  不再出现 `original signature … rejected (1)`。

**本轮探针 / 预埋**：
- 主判据：2 模块加载 + DSC CD 安装成功 / 失败分支仍打印 AMFI CT policy；
- 预埋下一层：若 module:1 已加载但仍 reject，看 cdhash 是否命中与 `kebab_cs`/`AMFI` 策略交互
  （对照 GFander `0459` / nuwa r8 双模块路径）。

## 2026-12-03 23:48：c1t 双模块 trust 已过；下一墙 = keybag system bag

**日志（均在 `logs/`）**：
- 单文件：`logs/live-16k-usb.log`

**已验证**：
- `attempting to load 2 external trust cache modules` + `module: 0`/`1`；
- `KEBAB DSC: 43 original CodeDirectory signatures installed and ranges checked`；
- launchd 起来并跑 boot tasks（fsck/fips/keybag）。

**当前失败**：
- `MKB_INIT: FATAL KEYBAG ERROR: failed to load system bag` → `MKB_INIT: Rebooting...`
- 参考：`GFander-kebab/docs/KEYBAGD-BOOTSTRAP-0356.md` / `DATA-PHASE2-QUALIFIED-0351.md`
  （需要加密 Data + `/private/var/keybags/systembag.kb` 与 AppleKeyStore 工厂 C/D 路径，
  禁止 keybagd bypass）。

## 2026-12-03 23:56：keybag 下一墙需要加密 Data；formatter 卡在 Data Root 冷恢复

**单日志**：只用 `logs/live-16k-usb.log`（`python3 /tmp/capture16k.py` 覆盖写）。

**c1t 已过**：2 模块 trust + 43 CD；`FATAL KEYBAG … system bag`。

**本轮试 formatter**（参考 `0256`：容器仅 System+Preboot 时
`newfs_apfs -A … -w /dev/disk1`；策略见 `kebab_data_setup_policy.h`）：
- 镜像：`kebabwork/unixnu-kebab-16k-csfix-c1t-df.img` sha `a4592e96…`
- 参数含 `kebab_apfs_tool=2 cpus=8 kebab_apfs_probe=17 kebab_data_root=2 …`
- 结果：8 CPU PASS、Preboot 挂载/PROOF PASS，随后
  `KEBAB DATA ROOT: cold restore FAIL (2); opaque4096B only, no Data mount`
  → `kebab APFS probe failed: 2`
- 缺 Preboot 固定文件：`/private/preboot/.hios-nonce-root-v1` 与
  `.hios-data-root-v1`（见 `kebab_data_root_file_impl.h` / `KEBAB_NONCE_PATH`）。
  主机 `userdata-work` 的 Preboot 目前只有 `.hios-systemos-v1.apfs`。

**参考下一步（禁止 bypass）**：按 GFander 维护序列先在 Preboot 写入 nonce/data-root
opaque（probe mode 4→8/9 等），再跑 tool=2 formatter，再 tool=12 正常用户态做 systembag。

## 2026-12-04 00:36：维护序列完成 → tool12 用户态；下一墙 = SpringBoard FBSDisplayMonitor

**镜像**：`kebabwork/unixnu-kebab-16k-csfix-t12wd.img` sha `ab1c8d96…`
（t12 boot-args + `prelink-16k-csfix-wd.bin`：按 `package-graphics-normal.py` 根加入
`AppleARMWatchdogTimer` + `sandbox`，再 `adapt-watchdog-sandbox-policy.py`；ADT 保持
`boot-manifest-hash=60b90899…` 与 `0236` FW namespace 一致，勿刷新 owner-manifest。）

**本轮已过**：
- template restore PASS（t11，9624 entries）；
- SYSTEM BAG cold auth PASS；WATCHDOG registered matched started；
- `DATA USERLAND` handoff；`MKB_INIT: System Keybag loaded`；
- launchd `Early boot complete`；watchdogd MACF `real=KebabPlatformWatchdog type=1 policy=0`；
- backboardd 已有 `KEBAB SURF`；SpringBoard 已 exec。

**当前失败（与 GFander 4K 同址）**：
- `KEBAB RUNTIME EXIT: SpringBoard … signal=5 … subcode=0x19b968ca8`
- 参考：`GFander-kebab/docs/USERLAND-CRASHES-20261031.md` —
  `FBSDisplayMonitor _initWithBookendObserver:transformer:` +0x488（显示服务依赖）。

**注意**：改 kernel 后若重算 ADT `boot-manifest-hash`，会触发
`OWNER DSC FAIL (80)`（`kfw_namespace` 对不上 `0236` 常量）；只换 `kernel.macho`、保留原 ADT。

## 2026-12-04 00:41：t12gop 越过 main CADisplay；新墙 = FBS MODE / preferredScale

**镜像**：`kebabwork/unixnu-kebab-16k-csfix-t12gop.img` sha `eb933574…`
（t12wd + ADT `/arm-io/kebab-display`，参考 `adt-gop-display.py` / `GOP-DISPLAY-ENUMERATION-20261031.md`；
`boot-manifest-hash` 仍为 `60b90899…`。）

**已验证（与 GFander 0437 同型）**：
- backboardd 真实打开 FB：sel 57/15/22/8/28/29/33 成功；79/74 → unsupported（`0xe00002c7`）；
- 旧墙 `0x19b968ca8` / main CADisplay 未再出现；
- `KEBAB FBS MODE: SpringBoard … 1125x2436 preferred-scale=0` 后 SIGTRAP @ `0x19b91abd4`（反复 corpse）。

**下一墙**：FBSDisplayMode / preferredScale 路径（仍属显示枚举后续，非 GPU 验收）。
