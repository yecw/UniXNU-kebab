/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* 16K kebab bring-up glue for the pipa/Adreno650 GPU probe. No hardware policy:
 * only missing kernel hooks and console reporting for the unmodified probe. */
#include <stddef.h>
#include <stdint.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <IOKit/IOReturn.h>
#include <kern/task.h>

extern "C" {
int printf(const char *, ...);
}

/* GpuProbe.cpp weak-imports qcom_usb_debug_write for its direct GPUTHR/GPUARG lines.
 * The 16K kebab kernel has no Qualcomm USB debug driver; print to the existing kebab
 * console instead so those lines appear in the USB capture. */
extern "C" size_t qcom_usb_debug_write(const void *data, size_t len)
{
    if (data && len)
        printf("%.*s", (int)len, (const char *)data);
    return len;
}

/* GopFramebuffer handoff hooks used by NativeAdrenoPublish. The 16K display path is
 * KebabFramebuffer/AppleCLCD, not GopFramebuffer; publish is only reached at mode 11. */
extern "C" IOReturn native_gop_handoff_call(uint32_t op, task_t task,
    const void *in, size_t inSize, void *out, size_t outSize)
{
    printf("KEBAB GOP HANDOFF: call op=%u task=%p in=%zu out=%zu -> unsupported\n",
        (unsigned)op, (void *)task, inSize, outSize);
    (void)in; (void)out;
    return kIOReturnUnsupported;
}

extern "C" IOMemoryDescriptor *native_gop_handoff_memory(void)
{
    printf("KEBAB GOP HANDOFF: memory -> null\n");
    return nullptr;
}

/* Row dump for the USB console; GpuProbe owns the rows and updates native_gpu_changes. */
extern "C" char native_gpu_rows[32][256];
extern "C" volatile uint32_t native_gpu_step;
extern "C" volatile uint32_t native_gpu_changes;

extern "C" void native_gpu_dump_rows(void)
{
    printf("KEBAB PIPAGPU: step=%u changes=%u\n", (unsigned)native_gpu_step, (unsigned)native_gpu_changes);
    for (unsigned i = 0; i < 32; ++i)
        if (native_gpu_rows[i][0])
            printf("KEBAB PIPAGPU row[%u]: %s\n", i, native_gpu_rows[i]);
}

/* Optional kernel hooks referenced by the pinned 4K driver. The 16K kebab kernel has
 * no BootLog export, DCVS table, or user-pmap query service; neutral definitions keep
 * the GPU-probe archive linkable. None is a hardware capability or a success claim. */
extern "C" volatile uint32_t native_gpu_dcvs[15];
extern "C" volatile uint32_t native_gpu_dcvs[15] = {};
extern "C" int boot_log_export_put(uint32_t generation, uint32_t total, uint32_t offset,
    const void *data, uint32_t size)
{
    (void)generation; (void)total; (void)offset; (void)data; (void)size;
    return 0;
}
extern "C" unsigned int native_pmap_user_mappings(uint32_t page, void **pmap, uint64_t *va, char *name)
{
    (void)page; (void)pmap; (void)va; (void)name;
    return 0;
}
