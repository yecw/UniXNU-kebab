# 开发、验证与发布

当前状态见 [STATUS.md](STATUS.md)，功能总览见[首页](../README.md)。适配方法参考 [UniXNU 移植指南](https://unixnu.com/zh/porting/)，文件职责参考[官方设备仓库说明](https://unixnu.com/zh/porting/device-repository)。本仓库现有布局与新版模板的差距见 [REPOSITORY-LAYOUT.md](REPOSITORY-LAYOUT.md)。

## 实际构建路线

### 16 KiB 格式 2 合并入口

以 [board.toml](../board.toml)、[有序清单](../patches/xnu/series) 和 [移植记录](../porting.toml) 为准。使用配有 `ios-16.7.16-20H392` profile 的 UniXNU 主树，详见 [P3](16K-FORMAT2-20261227.md)。保留本仓 15 个子模块的固定提交，使用 `kits/XnuPrelink`，无需切回旧的本地预链接目录。构建前核对 [私有输入](../proprietary-files.txt)。P33 的 `package/gpu-pipa/GpuFirmwareA650.c` 含固件字节，仅在本机使用，不纳入版本管理。

按 [IOSurface 回放步骤](IOSURFACE-MIGRATION.md) 核对 486 项补丁，包含 P33 的三卷前置补丁、临时诊断 `0699` 和 `0625`–`0627`。内核通过 `unixnu defconfig kebab_defconfig` 和 `unixnu build kernel --kernelcache` 构建。先将 `UNIXNU_KERNELCACHE` 设为同一份 20H392 供体的绝对路径，GOP 与预链接共用该输入。静态预链接通过 `extra_args` 显式指定 `--page-size 16384`。离线时以 `--local-module` 指定与锁文件一致的本地源及 `soc:sm8250`。产物仍需单独完成 watchdog 映射、存储核对和设备验收。请勿据此写入分区。

### 原设备仓历史流程

当前验收路线使用 Apple OSS XNU 8796.141.3，16 KiB 页，板级 `KEBAB`，DEVELOPMENT ARM64；共同补丁按 `patches/xnu-8796-kebab/*.patch` 文件名排序，再应用四个 `patches/hosts/macos-dxb-13.5/*.patch` 主机补丁。0485源码的5,281 项源码清单不覆盖外部 Xcode、SDK、KDK、供体二进制和私有设备输入。

Mac 全量构建使用固定主机环境与 prepared-source 流程；prelink 使用固定 20H392 kernelcache、原版组件身份与各次 ABI 资格。Windows 端载荷打包、ADT 变换、策略数据适配、回读及刷机门控另有独立步骤。历史环境与命令保留在 [BUILD-BASELINE-20261029.md](BUILD-BASELINE-20261029.md) 和 [FIRMWARE.md](FIRMWARE.md)，不能直接把旧版本号或旧卷号用于当前设备。

根目录 `board.toml` 仍是历史入口，并未描述完整的当前 prelink/打包流程。公开仓库尚缺从全新环境到当前可刷镜像的一条统一且已上机复验的配方；不得把文档整理或源码回放写成已解决这个问题。

## 三层验证分开记录

1. **源码/主机**：补丁顺序、逐文件清单、生产代码测试与明确列出的模型/替身。行为变异测试须实际编译并因行为错误失败，不能把编译失败当作拒绝成功。
2. **实际构建**：相关编译单元、完整原生构建、最终文件存在/哈希、原版组件文字段与绑定/虚表 ABI、prelink 和镜像回读。不能只检查“Build Done”字样。
3. **实机**：准确版本/原生哈希/启动参数、实际日志、命令完成标记、原版服务行为和回归；将时间窗口、失败和未验证部分一起保存。注册服务、进程存活和日志变少都不能替代功能验收。

当前公开源码回放命令见[首页](../README.md)。它固定 Apple OSS 基提交并比较所有列明源文件，不接触设备。触摸记录校验器只复核封存的人工采样，不生成新事件。大型镜像只在存储或内容变更所需的验收流程中做完整校验；正常 development-fast 启动不能因此被称为完整内容复验。

## 设备与安全不变量

- 测试固件只写已确认目标设备的 `boot_b`。刷写前核对设备/槽位、全部门控和待刷文件，Sending/Writing 均 OKAY 后才启动捕获并重启。
- userdata 已专用于 HiOS，不能套用旧文档“仍保留 LOS 数据”的假设。格式化、重新分区、替换整个 userdata、重建已有密钥都需要对应操作的明确授权；日常修复不做这些动作。
- 保留硬件 Root/nonce、既有 bank/systembag、C/D 文件与原始密文证明、MACF/ACL/Sandbox、原版 watchdog。未知 AKS 操作返回真实错误，不提供软件密钥回退或无条件成功。
- watchdog 授权使用精确 owner 策略映射，保留真实允许/拒绝语义。不能通过停服务、屏蔽日志、改超时或禁用监控表面上消除失败。
- 串口只允许一个捕获者；查询超时后检查原捕获/设备状态，不能把超时当作进程终止，也不能自动叠加查询。panic 后复位，不从 KDP 强行恢复执行。
- 同一 Mac 构建树只运行一个构建，确认旧构建已结束后才改源码。普通工具输出、进程锁文件和旧 PID 本身不能证明进程仍活着。

## 文件与提交

- `patches/xnu-8796-kebab/` 保持已验收基线的有序板级补丁；主机适配放 `patches/hosts/`。改动通用组件或驱动拆仓必须另做真实构建和实机迁移，不能只移动目录就声称标准化完成。
- 验收资料放 `docs/qualification/<版本或里程碑>/`，阶段解释放 `docs/`，测试和可复用校验器放 `scripts/tests/` / `scripts/qualification/`。旧记录放 `docs/history/`，不改写原始日志和哈希绑定样本。
- 每个功能提交说明实际问题、最终行为、测试和未完成项；README/STATUS 指向最新验收，禁止继续向首页叠加互相矛盾的“最新进度”。
- 仅在 Ubuntu 检出中操作本项目 Git；作者为 `GFander <gfander@users.noreply.github.com>`，提交使用英文 conventional commit。推送前获取 `origin/ios16` 并确认基线；无新上游提交则无需 rebase，有新提交时先安全整合，永不强推。
- 显式列出暂存路径，保留既有不相关工作树修改；不要 `git add -A`，不批量提交工作台的未跟踪文件。
- 发布前审查新增文件、敏感数据、链接、补丁顺序/哈希和与改动相称的检查。推送后从 GitHub 再次确认 `ios16` 的提交哈希。
- 发布源码、工具和经审阅的证据；不发布 Apple 闭源输入、IPSW、可刷镜像、设备密钥/keyblob 或私人 Data。源码许可与第三方许可分别保留。

## 0480 显式重定位 profile

`scripts/p1-run/prelink-fix/emit_prelink.py` 新增可选 `--relocation-profile`。固定 20H392 的受审元数据位于 `scripts/data/fairplay-relocation-profile-20H392.json`。无参数时仍严格拒绝未解决的外部 PC-relative 编码，并已逐字节复现旧 0479 image/report；该变化不是给任意组件提供通用豁免。

该 profile 逐项固定供体、文字段、符号别名、34 处原始 addend 及 120 处 word/前序转移哈希；所有条目必须恰好消费一次。原组件可执行字节不变。120 处保留为未分类的原字节，完整间接控制流及寄存器数据流未被证明；三组基类 ABI 和一次真实查找/open 不等于完整驱动行为资格。运行 `python3 scripts/tests/prelink-profile/run-tests.py` 可复验 20 组主机测试及 12 个语法有效的 Python 行为变异；这些不是 C 编译或实机测试。

## 0482 设备子密钥与 OOL 回归

0360 保留旧 nonce KDF，按固定供体 2201/base2000 的另一 public seed 从既有硬件封装 Root 派生 128-bit 子密钥；不提供 Apple UID/GID、SEP 或硬件 AES 引擎。两个目的密钥成功准备后才发布，取消及复位均清除两份状态。自测只有明确的合成公开向量，没有设备密钥输出。

0361 只修复既有 IOSurface 用户客户端的四个 OOL 传输点，按 Apple IOMemoryDescriptor 契约 prepare/copy/complete，正确处理 prepare 失败、短拷贝及 complete 失败。全局 IOGMD 检查保留；没有新增图形功能。`scripts/tests/run-fairplay-aes-and-ool.py` 通过 --repo/--source/--qualification/--cache 接受路径，重跑实际 C++ 生产体主机模型及编译行为变异，核对固定源码、补丁哈希和封存证据；不接触设备。

## 0485 桌面状态与首帧观察

按文件名顺序同时应用0362–0364；0363的刷前proc退出窗口由0364修复，0484未刷。固定原版UUID/UID、cacheUUID、ISA及地址链只读；UUID须在proc_iterate持proc引用时保存。双读是best-effort，不是暂停线程或ABA证明。Frame计数只证明本CPU后端队列/复制分支，不代表面板扫描或GPU执行。`scripts/qualification/run-shell-frame.py --repo ... --source ... --qualification docs/qualification/0485 --cache ...`重跑343+4/5281源清单、24+6生产模型检查、13+5编译行为变异及封存日志解析，--source 指向本地XNU Git克隆，校验器在临时目录回放全部共同及Mac主机补丁后与native清单逐项比较，不修改输入树；不访问手机/private偏好。原版二进制核对是独立私有输入资格，不能由主机模型代替。
