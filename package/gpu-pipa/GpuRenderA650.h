/* SPDX-License-Identifier: MIT
 *
 * A650 2D solid-color CP_BLIT stream for the pipa user-client diagnostic.
 *
 * Reference: GFander-kebab/package/KebabA650RenderCore.h (KARBuildWords and
 * KARFirstMismatch, schema 6, Mesa 63350a A6XX solid-color setup,
 * clear_surface, emit_blit_fini; qualified by GFander 0609 first-render).
 * The command words and expected pixel/guard pattern are kept byte-for-byte
 * identical; only the fixed GFander target/fence IOVAs (0x90010000 /
 * 0x90020000) are parameterized so the same stream can execute
 * through the pipa client window (0x20000000..0x80000000).  No register,
 * format, blend, pitch, color or address offset was retuned here.
 */
#ifndef GPU_RENDER_A650_H
#define GPU_RENDER_A650_H

#include <stdint.h>
#include <stddef.h>

enum {
    GpuRenderWidth = 32,
    GpuRenderHeight = 32,
    GpuRenderPitch = 256,
    GpuRenderTargetBytes = GpuRenderPitch * GpuRenderHeight,
    GpuRenderBoBytes = 0x10000,
    GpuRenderTargetOffset = 0x100,
    GpuRenderTargetSpacing = 0x4000,
    GpuRenderSentinel = 0xa5,
    GpuRenderPasses = 2,
    GpuRenderWords = 212,
    GpuRenderControlOffset = 0x80,
    GpuRenderControlValue = 0xa650c001u,
    GpuRenderEventOffset = 128,
    GpuRenderEventSpacing = 64,
    GpuRenderEventPassSpacing = 256,
    GpuRenderDiagnosticCount = 18,
    GpuRenderDiagnosticOffset = 0x300,
    GpuRenderDiagnosticSpacing = 0x100,
    GpuRenderDiagnosticSentinel = 0xa65e0000u,
};

static inline uint32_t GpuRenderOdd(uint32_t x)
{
    uint32_t bit = 1;
    while (x) { bit ^= 1; x &= x - 1; }
    return bit;
}

static inline uint32_t GpuRenderType4(uint32_t reg, uint32_t count)
{
    return 0x40000000u | count | (GpuRenderOdd(count) << 7) | (reg << 8) | (GpuRenderOdd(reg) << 27);
}

static inline uint32_t GpuRenderType7(uint32_t op, uint32_t count)
{
    return 0x70000000u | count | (GpuRenderOdd(count) << 15) | (op << 16) | (GpuRenderOdd(op) << 23);
}

/* Reference constants from GFander KebabA650RenderCore.h:13-33. */
static inline uint32_t GpuRenderTargetOffsetFor(unsigned pass)
{
    return GpuRenderTargetOffset + pass * GpuRenderTargetSpacing;
}
static inline uint32_t GpuRenderEventOffsetFor(unsigned pass, unsigned event)
{
    return GpuRenderEventOffset + pass * GpuRenderEventPassSpacing + event * GpuRenderEventSpacing;
}
static inline uint32_t GpuRenderDiagnosticOffsetFor(unsigned pass, unsigned index)
{
    return GpuRenderDiagnosticOffset + pass * GpuRenderDiagnosticSpacing + index * 4;
}

static const uint32_t GpuRenderDiagnosticRegisters[GpuRenderDiagnosticCount] = {
    0x8400, 0x8405, 0x8406, 0x8c00, 0x8c01, 0x8c17,
    0x8c18, 0x8c19, 0x8c1a, 0x8c2c, 0x8c2d, 0x8c2e,
    0x8c2f, 0xacc0, 0x8e04, 0x8e07, 0x8811, 0x8110,
};

/* RGBA8 quadrant colors: red opaque, green transparent, blue opaque,
 * yellow transparent; exactly GFander KARColors. */
static const uint8_t GpuRenderColors[4][4] = {
    {255, 0, 0, 255}, {0, 255, 0, 0},
    {0, 0, 255, 255}, {255, 255, 0, 0},
};

static inline uint32_t *GpuRenderFlushEvent(uint32_t *p, unsigned event, uint32_t fence_iova, uint32_t offset)
{
    *p++ = GpuRenderType7(0x46, 4);
    *p++ = 0x40000000u | event;
    *p++ = fence_iova + offset;
    *p++ = 0;
    *p++ = 0;
    return p;
}

/* Copied from GFander KARBuildWords (KebabA650RenderCore.h:91-168), with
 * target_iova/fence_iova substituted for the two fixed GFander IOVAs. */
static inline int GpuRenderBuildWords(unsigned pass, uint32_t *commands,
    uint32_t target_iova, uint32_t fence_iova)
{
    if (pass >= GpuRenderPasses || !commands) return 22;
    uint32_t *p = commands;
    *p++ = GpuRenderType7(0x3d, 3);
    *p++ = target_iova + GpuRenderControlOffset + pass * GpuRenderTargetSpacing;
    *p++ = 0;
    *p++ = GpuRenderControlValue + pass;
    *p++ = GpuRenderType7(0x26, 0);
    *p++ = GpuRenderType4(0x8e04, 1);
    *p++ = 0x04100000u;
    *p++ = GpuRenderType4(0x8811, 1);
    *p++ = 0x10;
    *p++ = GpuRenderType4(0x8110, 1);
    *p++ = 2;
    p = GpuRenderFlushEvent(p, 0x1d, fence_iova, GpuRenderEventOffsetFor(pass, 0));
    p = GpuRenderFlushEvent(p, 0x1c, fence_iova, GpuRenderEventOffsetFor(pass, 1));
    *p++ = GpuRenderType7(0x46, 1);
    *p++ = 0x19;
    *p++ = GpuRenderType7(0x46, 1);
    *p++ = 0x18;
    *p++ = GpuRenderType7(0x65, 1);
    *p++ = 12;
    *p++ = GpuRenderType7(0x26, 0);
    *p++ = GpuRenderType4(0x8e07, 1);
    *p++ = 0x18000000u;

    for (unsigned quadrant = 0; quadrant < 4; ++quadrant) {
        const unsigned x = (quadrant % 2) * 16;
        const unsigned y = (quadrant / 2) * 16;
        *p++ = GpuRenderType4(0x8405, 2);
        *p++ = (y << 16) | x;
        *p++ = ((y + 15) << 16) | (x + 15);
        *p++ = GpuRenderType4(0x8c2c, 4);
        for (unsigned channel = 0; channel < 4; ++channel) *p++ = GpuRenderColors[quadrant][channel];
        *p++ = GpuRenderType4(0x8c00, 2);
        *p++ = 0x00f03080u;
        *p++ = 0;
        *p++ = GpuRenderType4(0x8400, 1);
        *p++ = 0x00f03080u;
        *p++ = GpuRenderType4(0xacc0, 1);
        *p++ = 0x0000f180u;
        *p++ = GpuRenderType4(0x8c17, 4);
        *p++ = 0x30;
        *p++ = target_iova + GpuRenderTargetOffsetFor(pass);
        *p++ = 0;
        *p++ = GpuRenderPitch >> 6;
        *p++ = GpuRenderType7(0x46, 1);
        *p++ = 0x3f;
        *p++ = GpuRenderType7(0x2c, 1);
        *p++ = 3;
    }

    p = GpuRenderFlushEvent(p, 0x1d, fence_iova, GpuRenderEventOffsetFor(pass, 2));
    *p++ = GpuRenderType7(0x26, 0);
    for (unsigned index = 0; index < GpuRenderDiagnosticCount; ++index) {
        *p++ = GpuRenderType7(0x3e, 3);
        *p++ = GpuRenderDiagnosticRegisters[index] | (1u << 18);
        *p++ = fence_iova + GpuRenderDiagnosticOffsetFor(pass, index);
        *p++ = 0;
    }
    *p++ = GpuRenderType7(0x12, 0);
    /* KCPFenceWords(p, pass+3) from KebabA650CpCore.h:99-101, fence IOVA parameterized. */
    *p++ = GpuRenderType4(0x885, 1);
    *p++ = pass + 3;
    *p++ = GpuRenderType7(0x46, 4);
    *p++ = 0x80000004u;
    *p++ = fence_iova + 4;
    *p++ = 0;
    *p++ = pass + 3;
    return (int)(p - commands);
}

/* Exact expected byte pattern from GFander KARFirstMismatch: both 32x32
 * targets and their control markers after `completed` passes, all other
 * bytes remain 0xa5. */
static inline uint32_t GpuRenderFirstMismatch(const uint8_t *bo, unsigned completed)
{
    if (!bo || completed > GpuRenderPasses) return 0;
    for (uint32_t offset = 0; offset < GpuRenderBoBytes; ++offset) {
        uint8_t expected = GpuRenderSentinel;
        for (unsigned pass = 0; pass < completed; ++pass) {
            const uint32_t control = offset - (GpuRenderControlOffset + pass * GpuRenderTargetSpacing);
            if (control < 4) expected = (uint8_t)((GpuRenderControlValue + pass) >> (control * 8));
            const uint32_t relative = offset - GpuRenderTargetOffsetFor(pass);
            if (relative < GpuRenderTargetBytes && relative % GpuRenderPitch < GpuRenderWidth * 4) {
                const unsigned x = relative % GpuRenderPitch / 4;
                const unsigned y = relative / GpuRenderPitch;
                expected = GpuRenderColors[(y / 16) * 2 + x / 16][relative % 4];
            }
        }
        if (bo[offset] != expected) return offset;
    }
    return GpuRenderBoBytes;
}
#endif
