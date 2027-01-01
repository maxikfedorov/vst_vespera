// VESPERA - portable SIMD / HIIR / denormal compatibility layer (Iteration 7B).
// Pure C++20 header: no JUCE, no allocations, no file I/O.
// x86_64 (GCC/Clang/MSVC): SSE2 (strict baseline, no AVX).
// ARM64 (GCC/Clang/MSVC): NEON.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

#if defined(__aarch64__) || defined(_M_ARM64)
    #define VESPERA_SIMD_NEON 1
    #include <arm_neon.h>
#elif defined(__SSE2__) || defined(_M_X64) || defined(_M_IX86)
    #define VESPERA_SIMD_SSE2 1
    #if defined(_MSC_VER)
        #include <intrin.h>
        #include <xmmintrin.h>
        #include <emmintrin.h>
    #else
        #include <xmmintrin.h>
        #include <emmintrin.h>
        #include <pmmintrin.h>
    #endif
#else
    #error "VESPERA simd_compat: unsupported architecture (need SSE2 or ARM64 NEON)"
#endif

// HIIR v1.50 platform-specific alias selection.
// Note: Upsampler2xNeon.h in HIIR v1.50 forgets to include hiir/def.h
// (hiir_FORCEINLINE), so include it explicitly for all backends.
#include <hiir/def.h>
#if defined(VESPERA_SIMD_NEON)
    #include <hiir/Upsampler2xNeon.h>
    #include <hiir/Downsampler2xNeon.h>
#elif defined(VESPERA_SIMD_SSE2)
    #include <hiir/Upsampler2xSse.h>
    #include <hiir/Downsampler2xSse.h>
#else
    #include <hiir/Upsampler2xFpu.h>
    #include <hiir/Downsampler2xFpu.h>
#endif

namespace vespera
{
namespace simd
{

#if defined(VESPERA_SIMD_NEON)

using f32x4 = float32x4_t;
using u8x16 = uint8x16_t;
using i32x4 = int32x4_t;

inline f32x4 set1(float a) noexcept { return vdupq_n_f32(a); }
// Same argument order as SSE _mm_set_ps(e3, e2, e1, e0).
inline f32x4 setps(float e3, float e2, float e1, float e0) noexcept
{
    alignas(16) float t[4] = { e0, e1, e2, e3 };
    return vld1q_f32(t);
}
inline f32x4 setzero() noexcept { return vdupq_n_f32(0.0f); }
inline f32x4 load(const float* p) noexcept { return vld1q_f32(p); }
inline f32x4 loadu(const float* p) noexcept { return vld1q_f32(p); }
inline void store(float* p, f32x4 v) noexcept { vst1q_f32(p, v); }
inline void storeu(float* p, f32x4 v) noexcept { vst1q_f32(p, v); }
inline f32x4 add(f32x4 a, f32x4 b) noexcept { return vaddq_f32(a, b); }
inline f32x4 sub(f32x4 a, f32x4 b) noexcept { return vsubq_f32(a, b); }
inline f32x4 mul(f32x4 a, f32x4 b) noexcept { return vmulq_f32(a, b); }
inline f32x4 div(f32x4 a, f32x4 b) noexcept { return vdivq_f32(a, b); }
inline f32x4 sqrtv(f32x4 a) noexcept { return vsqrtq_f32(a); }
inline f32x4 minv(f32x4 a, f32x4 b) noexcept { return vminq_f32(a, b); }
inline f32x4 maxv(f32x4 a, f32x4 b) noexcept { return vmaxq_f32(a, b); }
// Reciprocal estimate + one Newton-Raphson step (~16-bit, >= SSE rcp accuracy).
inline f32x4 rcp(f32x4 v) noexcept
{
    float32x4_t r = vrecpeq_f32(v);
    r = vmulq_f32(r, vsubq_f32(vdupq_n_f32(2.0f), vmulq_f32(v, r)));
    return r;
}
inline f32x4 cmpgt(f32x4 a, f32x4 b) noexcept
{
    const uint32x4_t m = vcgtq_f32(a, b);
    return vreinterpretq_f32_u32(m);
}
inline f32x4 and_(f32x4 a, f32x4 b) noexcept
{
    return vreinterpretq_f32_u32(vandq_u32(vreinterpretq_u32_f32(a), vreinterpretq_u32_f32(b)));
}
inline f32x4 andnot(f32x4 a, f32x4 b) noexcept
{
    return vreinterpretq_f32_u32(vbicq_u32(vreinterpretq_u32_f32(b), vreinterpretq_u32_f32(a)));
}
inline f32x4 or_(f32x4 a, f32x4 b) noexcept
{
    return vreinterpretq_f32_u32(vorrq_u32(vreinterpretq_u32_f32(a), vreinterpretq_u32_f32(b)));
}
template <int Imm>
inline f32x4 shuffle(f32x4 a, f32x4 b) noexcept
{
    alignas(16) float av[4], bv[4], r[4];
    vst1q_f32(av, a);
    vst1q_f32(bv, b);
    constexpr int i0 = Imm & 3;
    constexpr int i1 = (Imm >> 2) & 3;
    constexpr int i2 = (Imm >> 4) & 3;
    constexpr int i3 = (Imm >> 6) & 3;
    r[0] = av[i0];
    r[1] = av[i1];
    r[2] = bv[i2];
    r[3] = bv[i3];
    return vld1q_f32(r);
}
inline f32x4 movehl(f32x4 a, f32x4 b) noexcept
{
    alignas(16) float av[4], bv[4], r[4];
    vst1q_f32(av, a);
    vst1q_f32(bv, b);
    r[0] = bv[2];
    r[1] = bv[3];
    r[2] = av[2];
    r[3] = av[3];
    return vld1q_f32(r);
}
template <int Lane>
inline float lane(f32x4 v) noexcept
{
    alignas(16) float t[4];
    vst1q_f32(t, v);
    return t[Lane];
}
inline float cvtss(f32x4 v) noexcept { return vgetq_lane_f32(v, 0); }
inline f32x4 maskLanes(bool l0, bool l1, bool l2, bool l3) noexcept
{
    alignas(16) uint32_t t[4] = { l0 ? 0xFFFFFFFFu : 0u, l1 ? 0xFFFFFFFFu : 0u,
                                  l2 ? 0xFFFFFFFFu : 0u, l3 ? 0xFFFFFFFFu : 0u };
    return vreinterpretq_f32_u32(vld1q_u32(t));
}
inline i32x4 truncI(f32x4 v) noexcept { return vcvtnq_s32_f32(v); }
inline f32x4 intToFloat(i32x4 v) noexcept { return vcvtq_f32_s32(v); }
inline i32x4 addInt(i32x4 a, i32x4 b) noexcept { return vaddq_s32(a, b); }
inline i32x4 shiftLeft(i32x4 a, int n) noexcept { return vshlq_s32(a, vdupq_n_s32(n)); }
inline f32x4 reinterpretF32(i32x4 v) noexcept { return vreinterpretq_f32_s32(v); }

#else // SSE2

using f32x4 = __m128;
using u8x16 = __m128i;
using i32x4 = __m128i;

inline f32x4 set1(float a) noexcept { return _mm_set1_ps(a); }
inline f32x4 setps(float e3, float e2, float e1, float e0) noexcept { return _mm_set_ps(e3, e2, e1, e0); }
inline f32x4 setzero() noexcept { return _mm_setzero_ps(); }
inline f32x4 load(const float* p) noexcept { return _mm_load_ps(p); }
inline f32x4 loadu(const float* p) noexcept { return _mm_loadu_ps(p); }
inline void store(float* p, f32x4 v) noexcept { _mm_store_ps(p, v); }
inline void storeu(float* p, f32x4 v) noexcept { _mm_storeu_ps(p, v); }
inline f32x4 add(f32x4 a, f32x4 b) noexcept { return _mm_add_ps(a, b); }
inline f32x4 sub(f32x4 a, f32x4 b) noexcept { return _mm_sub_ps(a, b); }
inline f32x4 mul(f32x4 a, f32x4 b) noexcept { return _mm_mul_ps(a, b); }
inline f32x4 div(f32x4 a, f32x4 b) noexcept { return _mm_div_ps(a, b); }
inline f32x4 sqrtv(f32x4 a) noexcept { return _mm_sqrt_ps(a); }
inline f32x4 minv(f32x4 a, f32x4 b) noexcept { return _mm_min_ps(a, b); }
inline f32x4 maxv(f32x4 a, f32x4 b) noexcept { return _mm_max_ps(a, b); }
inline f32x4 rcp(f32x4 v) noexcept { return _mm_rcp_ps(v); }
inline f32x4 cmpgt(f32x4 a, f32x4 b) noexcept { return _mm_cmpgt_ps(a, b); }
inline f32x4 and_(f32x4 a, f32x4 b) noexcept { return _mm_and_ps(a, b); }
inline f32x4 andnot(f32x4 a, f32x4 b) noexcept { return _mm_andnot_ps(a, b); }
inline f32x4 or_(f32x4 a, f32x4 b) noexcept { return _mm_or_ps(a, b); }
template <int Imm>
inline f32x4 shuffle(f32x4 a, f32x4 b) noexcept { return _mm_shuffle_ps(a, b, Imm); }
inline f32x4 movehl(f32x4 a, f32x4 b) noexcept { return _mm_movehl_ps(a, b); }
template <int Lane>
inline float lane(f32x4 v) noexcept
{
    if constexpr (Lane == 0) return _mm_cvtss_f32(v);
    else if constexpr (Lane == 1) return _mm_cvtss_f32(_mm_shuffle_ps(v, v, 1));
    else if constexpr (Lane == 2) return _mm_cvtss_f32(_mm_shuffle_ps(v, v, 2));
    else return _mm_cvtss_f32(_mm_shuffle_ps(v, v, 3));
}
inline float cvtss(f32x4 v) noexcept { return _mm_cvtss_f32(v); }
inline f32x4 maskLanes(bool l0, bool l1, bool l2, bool l3) noexcept
{
    return _mm_castsi128_ps(_mm_set_epi32(l3 ? -1 : 0, l2 ? -1 : 0, l1 ? -1 : 0, l0 ? -1 : 0));
}
inline i32x4 truncI(f32x4 v) noexcept { return _mm_cvttps_epi32(v); }
inline f32x4 intToFloat(i32x4 v) noexcept { return _mm_cvtepi32_ps(v); }
inline i32x4 addInt(i32x4 a, i32x4 b) noexcept { return _mm_add_epi32(a, b); }
inline i32x4 shiftLeft(i32x4 a, int n) noexcept { return _mm_slli_epi32(a, n); }
inline f32x4 reinterpretF32(i32x4 v) noexcept { return _mm_castsi128_ps(v); }

#endif

// Vectorized 2^x matching fastmath::exp2Approx (relative error < 1.5e-6).
inline f32x4 exp2ApproxVec(f32x4 x) noexcept
{
    x = maxv(minv(x, set1(127.0f)), set1(-126.0f));
    i32x4 ei = truncI(x);
    f32x4 nf = intToFloat(ei);
    const f32x4 gt = cmpgt(nf, x);
    nf = add(nf, and_(gt, set1(-1.0f)));
    ei = truncI(nf);
    const f32x4 f = sub(x, nf);
    constexpr float ln2 = 0.6931471805599453f;
    constexpr float c2 = ln2 * ln2 * 0.5f;
    constexpr float c3 = ln2 * ln2 * ln2 / 6.0f;
    constexpr float c4 = ln2 * ln2 * ln2 * ln2 / 24.0f;
    constexpr float c5 = ln2 * ln2 * ln2 * ln2 * ln2 / 120.0f;
    constexpr float c6 = ln2 * ln2 * ln2 * ln2 * ln2 * ln2 / 720.0f;
    f32x4 p = add(set1(c5), mul(f, set1(c6)));
    p = add(set1(c4), mul(f, p));
    p = add(set1(c3), mul(f, p));
    p = add(set1(c2), mul(f, p));
    p = add(set1(ln2), mul(f, p));
    p = add(set1(1.0f), mul(f, p));
    const i32x4 bits = shiftLeft(addInt(ei, truncI(set1(127.0f))), 23);
    return mul(p, reinterpretF32(bits));
}

// Multi-channel 16-byte integer crossfade used by the UI 5-stage pedal faceplate.
inline void mix16_u8(const uint8_t* a, const uint8_t* b, uint8_t* dst, int bytes, int t) noexcept
{
    const int tt = t < 0 ? 0 : (t > 256 ? 256 : t);
    const int inv = 256 - tt;
#if defined(VESPERA_SIMD_SSE2)
    const __m128i zero = _mm_setzero_si128();
    const __m128i vinv = _mm_set1_epi16(static_cast<short>(inv));
    const __m128i vt = _mm_set1_epi16(static_cast<short>(tt));
    int x = 0;
    for (; x + 16 <= bytes; x += 16)
    {
        const __m128i va = _mm_loadu_si128(reinterpret_cast<const __m128i*>(a + x));
        const __m128i vb = _mm_loadu_si128(reinterpret_cast<const __m128i*>(b + x));
        const __m128i alo = _mm_unpacklo_epi8(va, zero);
        const __m128i ahi = _mm_unpackhi_epi8(va, zero);
        const __m128i blo = _mm_unpacklo_epi8(vb, zero);
        const __m128i bhi = _mm_unpackhi_epi8(vb, zero);
        const __m128i rlo = _mm_srli_epi16(
            _mm_add_epi16(_mm_mullo_epi16(alo, vinv), _mm_mullo_epi16(blo, vt)), 8);
        const __m128i rhi = _mm_srli_epi16(
            _mm_add_epi16(_mm_mullo_epi16(ahi, vinv), _mm_mullo_epi16(bhi, vt)), 8);
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst + x), _mm_packus_epi16(rlo, rhi));
    }
    for (; x < bytes; ++x)
        dst[x] = static_cast<uint8_t>((static_cast<int>(a[x]) * inv + static_cast<int>(b[x]) * tt) >> 8);
#else
    for (int x = 0; x < bytes; ++x)
        dst[x] = static_cast<uint8_t>((static_cast<int>(a[x]) * inv + static_cast<int>(b[x]) * tt) >> 8);
#endif
}

// HIIR 2x oversampler aliases (Sse only on x86 to keep v1.0.0 behaviour bit-exact).
#if defined(VESPERA_SIMD_NEON)
template <int N> using Upsampler2x = hiir::Upsampler2xNeon<N>;
template <int N> using Downsampler2x = hiir::Downsampler2xNeon<N>;
#elif defined(VESPERA_SIMD_SSE2)
template <int N> using Upsampler2x = hiir::Upsampler2xSse<N>;
template <int N> using Downsampler2x = hiir::Downsampler2xSse<N>;
#else
template <int N> using Upsampler2x = hiir::Upsampler2xFpu<N>;
template <int N> using Downsampler2x = hiir::Downsampler2xFpu<N>;
#endif

} // namespace simd

// Cross-platform RAII denormal guard: x86 MXCSR FTZ+DAZ, ARM64 FPCR.FZ (bit 24).
class ScopedNoDenormals
{
public:
    ScopedNoDenormals() noexcept
    {
#if defined(VESPERA_SIMD_SSE2)
    #if defined(_MSC_VER)
        savedX86_ = _mm_getcsr();
        _mm_setcsr(savedX86_ | 0x8040u); // FTZ (15) + DAZ (6)
    #else
        savedX86_ = _mm_getcsr();
        _mm_setcsr(savedX86_ | 0x8040u);
    #endif
#elif defined(VESPERA_SIMD_NEON) && (defined(__GNUC__) || defined(__clang__)) && !defined(_MSC_VER)
        asm volatile("mrs %0, fpcr" : "=r"(savedArm_));
        const std::uint64_t v = savedArm_ | (1ull << 24);
        asm volatile("msr fpcr, %0" : : "r"(v));
#endif
    }
    ~ScopedNoDenormals() noexcept
    {
#if defined(VESPERA_SIMD_SSE2)
        _mm_setcsr(savedX86_);
#elif defined(VESPERA_SIMD_NEON) && (defined(__GNUC__) || defined(__clang__)) && !defined(_MSC_VER)
        asm volatile("msr fpcr, %0" : : "r"(savedArm_));
#endif
    }
    ScopedNoDenormals(const ScopedNoDenormals&) = delete;
    ScopedNoDenormals& operator=(const ScopedNoDenormals&) = delete;

private:
#if defined(VESPERA_SIMD_SSE2)
    unsigned int savedX86_ = 0;
#elif defined(VESPERA_SIMD_NEON) && (defined(__GNUC__) || defined(__clang__)) && !defined(_MSC_VER)
    std::uint64_t savedArm_ = 0;
#endif
};

} // namespace vespera
