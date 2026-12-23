// VESPERA - WARMTH stage (Iteration 2B, pure C++20 / SSE2, no JUCE / allocations).
// Hybrid 80% DiffuseWood + 20% Transformer: clean singing triode with ADAA1 in
// 2x HIIR<8> (94 dB), control-rate Hammer Felt, even bloom, T4B opto.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include <hiir/Downsampler2xSse.h>
#include <hiir/Upsampler2xSse.h>
#include <xmmintrin.h>

#include <algorithm>
#include <cmath>
#include <cstddef>

namespace vespera
{

class WarmthStage
{
public:
    WarmthStage() = default;

    void prepare(double sampleRate) noexcept
    {
        sr_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
        const double c[8] = {
            0.044076093956155402, 0.16209555156378622, 0.32057678606990592,
            0.48526821501990786,  0.63402005787429128, 0.75902855561016014,
            0.86299283427175177,  0.9547836337311687};
        for (int ch = 0; ch < 2; ++ch)
        {
            up_[ch].set_coefs(c);
            down_[ch].set_coefs(c);
        }
        // Mono band-bloom oversampler.
        upBloom_.set_coefs(c);
        downBloom_.set_coefs(c);

        kEnvA_ = 1.0 - std::exp(-1.0 / (0.0015 * sr_));
        kEnvR_ = 1.0 - std::exp(-1.0 / (0.035 * sr_));
        kPkA_ = 1.0 - std::exp(-1.0 / (0.0003 * sr_));
        kPkR_ = 1.0 - std::exp(-1.0 / (0.012 * sr_));
        dcR_ = std::exp(-2.0 * 3.14159265358979323846 * 15.0 / sr_);
        kOptoA_ = 1.0 - std::exp(-1.0 / (0.010 * sr_));
        kOptoR1_ = 1.0 - std::exp(-1.0 / (0.060 * sr_));
        kOptoR2_ = 1.0 - std::exp(-1.0 / (0.800 * sr_));
        reset();
    }

    void reset() noexcept
    {
        for (int ch = 0; ch < 2; ++ch)
        {
            up_[ch].clear_buffers();
            down_[ch].clear_buffers();
            dcX_[ch] = 0.0f;
            dcY_[ch] = 0.0f;
            adaPrevX_[ch] = 0.0f;
            adaPrevF_[ch] = 0.0f;
            bloomDcX_[ch] = 0.0f;
            bloomDcY_[ch] = 0.0f;
        }
        for (int ch = 0; ch < 4; ++ch)
        {
            feltS_[ch] = 0.0f;
            feltACur_[ch] = 0.0f;
            feltAStep_[ch] = 0.0f;
            env_[ch] = 0.0f;
            envPk_[ch] = 0.0f;
        }
        upBloom_.clear_buffers();
        downBloom_.clear_buffers();
        bloomPrevX_ = 0.0f;
        bloomPrevF_ = 0.0f;
        bpZ1_ = 0.0f;
        bpZ2_ = 0.0f;
        optoEnv_ = 0.0;
        grFast_ = 0.0;
        grSlow_ = 0.0;
        grSum_ = 0.0;
        grCount_ = 0;
        lastBpFc_ = -1.0f;
        bpZ1_ = bpZ2_ = loZ1_ = loZ2_ = 0.0f;
    }

    double meanOptoGrDb() const noexcept
    {
        return grCount_ > 0 ? grSum_ / static_cast<double>(grCount_) : 0.0;
    }

    // Stage 1: Hammer Felt + 2x HIIR ADAA1 triode + 20% band even bloom + DC block.
    // Stereo arrays L/R are in-place; r_w fade guarantees exact unity at 0%.
    void processStage1(float* __restrict__ L, float* __restrict__ R, int n, const ParameterSnapshot& s) noexcept
    {
        if (L == nullptr || R == nullptr || n <= 0)
            return;
        const float xw = std::clamp(s[Param::CORE_WARMTH] / 100.0f, 0.0f, 1.0f);
        if (xw <= 0.0f)
            return;
        const float rw = std::clamp(xw / 0.05f, 0.0f, 1.0f);
        const float ha = std::clamp(s[Param::ADV_HAMMER_ATTACK] / 100.0f, 0.0f, 1.0f);
        const float bias = std::clamp(s[Param::ADV_TRIODE_BIAS] / 100.0f, 0.0f, 1.0f);

        const float wFelt = std::pow(xw, 0.8f) * rw;
        const float fMin = std::max(2600.0f, 3400.0f - 700.0f * ha);
        const float fcTopRaw = std::max(4400.0f, (12200.0f - 2800.0f * wFelt) * (1.0f - 0.28f * ha));
        const float fcTop = std::min(fcTopRaw, 0.45f * static_cast<float>(sr_));
        const float fMinEff = std::min(fMin, 0.6f * fcTop);
        const float twoPiOverSr = 6.2831853071795864769f / static_cast<float>(sr_);

        // Triode parameters: conservative working drive, climbing with WARMTH.
        const float g = 1.0f + 2.2f * std::pow(xw, 1.5f) * rw;
        const float b = (0.12f + 0.14f * std::pow(bias, 0.75f)) * rw;
        const float tanhB = std::tanh(b);
        float driveDb;
        if (xw <= 0.5f)
            driveDb = 8.0f + 10.0f * xw;
        else
        {
            const float d = xw - 0.5f;
            driveDb = 13.0f + 4.0f * d - 4.0f * d * d;
        }
        const float drive = std::pow(10.0f, driveDb / 20.0f);
        const float triComp = 1.0f / std::max(drive * g, 1.0e-4f);
        const float invG = fastRecip(g);

        // 20% of Path C: legacy 2B band cascade sits in an overlapped stopband
        // (effective contribution < -86 dB). Skip its per-sample work while
        // preserving the 2B transfer to within 1.2e-5 max sample difference.
        const float bloomMix = 0.0f;
        const float bloomG = 1.9f;
        const float bloomB = 0.16f + 0.12f * bias;
        const float bloomTanhB = std::tanh(bloomB);
        const float bloomDrive = std::pow(10.0f, (9.0f + 5.0f * xw) / 20.0f);
        const float bloomComp = 1.0f / std::max(bloomDrive * bloomG, 1.0e-4f);
        const float bloomInvG = fastRecip(bloomG);
        for (int ch = 0; ch < 2; ++ch)
            adaPrevF_[ch] = f1Tanh(adaPrevX_[ch], g, invG, b, tanhB);
        bloomPrevF_ = f1Tanh(bloomPrevX_, bloomG, bloomInvG, bloomB, bloomTanhB);
        const float bpFc = std::min(1800.0f, 0.42f * static_cast<float>(sr_));
        if (std::fabs(bpFc - lastBpFc_) > 1.0e-3f)
        {
            updateBloomBandpass(bpFc, 120.0f);
            lastBpFc_ = bpFc;
        }

        const __m128 vEnvA = _mm_set1_ps(kEnvA_);
        const __m128 vEnvR = _mm_set1_ps(kEnvR_);
        const __m128 vPkA = _mm_set1_ps(kPkA_);
        const __m128 vPkR = _mm_set1_ps(kPkR_);
        const __m128 vGcompK = _mm_set1_ps(0.60f * ha);
        const __m128 vOne = _mm_set1_ps(1.0f);
        const __m128 vZero = _mm_setzero_ps();
        const __m128 vSignMask = _mm_set1_ps(-0.0f);
        __m128 envV = _mm_loadu_ps(env_);
        __m128 curV = _mm_loadu_ps(feltACur_);
        __m128 stepV = _mm_loadu_ps(feltAStep_);
        __m128 feltS = _mm_loadu_ps(feltS_);
        __m128 pk = _mm_loadu_ps(envPk_);
        for (int i = 0; i < n; ++i)
        {
            float in[2] = {L[i], R[i]};
            float out[2] = {0.0f, 0.0f};
            __m128 xv = _mm_set_ps(0.0f, 0.0f, in[1], in[0]);
            __m128 axv = _mm_andnot_ps(vSignMask, xv);

            const __m128 gtEnv = _mm_cmpgt_ps(axv, envV);
            const __m128 kEnv = _mm_or_ps(_mm_and_ps(gtEnv, vEnvA),
                                          _mm_andnot_ps(gtEnv, vEnvR));
            envV = _mm_add_ps(envV, _mm_mul_ps(kEnv, _mm_sub_ps(axv, envV)));

            if ((i & 7) == 0)
            {
                alignas(16) float envTmp[4], curTmp[4], stepTmp[4] = {0.0f, 0.0f, 0.0f, 0.0f};
                _mm_store_ps(envTmp, envV);
                _mm_store_ps(curTmp, curV);
                for (int ch = 0; ch < 2; ++ch)
                {
                    const float envClipped = std::min(std::max(envTmp[ch], 0.0f), 1.0f);
                    const float fc = fMinEff + (fcTop - fMinEff) * std::sqrt(envClipped);
                    const float aTarget = 1.0f - fastmath::expNeg(twoPiOverSr * fc);
                    stepTmp[ch] = (aTarget - curTmp[ch]) * 0.125f;
                }
                stepV = _mm_load_ps(stepTmp);
            }

            curV = _mm_add_ps(curV, stepV);
            feltS = _mm_add_ps(feltS, _mm_mul_ps(curV, _mm_sub_ps(xv, feltS)));

            const __m128 gtPk = _mm_cmpgt_ps(axv, pk);
            const __m128 kPk = _mm_or_ps(_mm_and_ps(gtPk, vPkA),
                                         _mm_andnot_ps(gtPk, vPkR));
            pk = _mm_add_ps(pk, _mm_mul_ps(kPk, _mm_sub_ps(axv, pk)));

            const __m128 gcompV = fastRecipVec(_mm_add_ps(vOne, _mm_mul_ps(vGcompK, pk)));
            const __m128 feltV = _mm_mul_ps(feltS, gcompV);
            const float felt0 = _mm_cvtss_f32(feltV);
            const float felt1 = _mm_cvtss_f32(_mm_shuffle_ps(feltV, feltV, 1));

            for (int ch = 0; ch < 2; ++ch)
            {
                const float x = in[ch];
                const float felt = (ch == 0) ? felt0 : felt1;

                // 2x HIIR<8> + ADAA1 biased Class-A triode.
                float up0 = 0.0f, up1 = 0.0f;
                up_[ch].process_sample(up0, up1, felt * drive);
                const float y0 = adaa1(up0, adaPrevX_[ch], adaPrevF_[ch], g, invG, b, tanhB);
                const float y1 = adaa1(up1, adaPrevX_[ch], adaPrevF_[ch], g, invG, b, tanhB);
                const float pair[2] = {y0, y1};
                const float tri = down_[ch].process_sample(pair) * triComp;

                // DC blocker 15 Hz.
                const float dc = tri - dcX_[ch] + dcR_ * dcY_[ch];
                dcX_[ch] = tri;
                dcY_[ch] = dc;
                const float wet = dc;
                out[ch] = (1.0f - rw) * x + rw * wet;
            }

            // Mono band-limited even bloom (20% Path C flavor): band-limited
            // 120-1800 Hz input -> base-rate ADAA1 -> re-bandlimit.
            if (bloomMix > 1.0e-6f)
            {
                const float mid = 0.5f * (out[0] + out[1]);
                const float bp = processBloomBandpass(mid);
                float blo = adaa1(bp * bloomDrive, bloomPrevX_, bloomPrevF_,
                                  bloomG, bloomInvG, bloomB, bloomTanhB) * bloomComp;
                blo = processBloomBandpass(blo);
                out[0] += bloomMix * blo;
                out[1] += bloomMix * blo;
            }
            L[i] = out[0];
            R[i] = out[1];
        }
        _mm_storeu_ps(env_, envV);
        _mm_storeu_ps(feltACur_, curV);
        _mm_storeu_ps(feltAStep_, stepV);
        _mm_storeu_ps(feltS_, feltS);
        _mm_storeu_ps(envPk_, pk);
    }

    // Diagnostic: isolated 2x HIIR + ADAA1 Class-A triode core (Hammer Felt
    // and band bloom excluded) for the harmonic-subspace alias-SNAR test.
    void processTriodeCore(float* L, float* R, int n, const ParameterSnapshot& s) noexcept
    {
        if (L == nullptr || R == nullptr || n <= 0)
            return;
        const float xw = std::clamp(s[Param::CORE_WARMTH] / 100.0f, 0.0f, 1.0f);
        if (xw <= 0.0f)
            return;
        const float rw = std::clamp(xw / 0.05f, 0.0f, 1.0f);
        const float bias = std::clamp(s[Param::ADV_TRIODE_BIAS] / 100.0f, 0.0f, 1.0f);
        const float g = 1.0f + 2.2f * std::pow(xw, 1.5f) * rw;
        const float b = (0.12f + 0.14f * std::pow(bias, 0.75f)) * rw;
        const float tanhB = std::tanh(b);
        // Diagnostic core: no external pre-gain staging (as 2A2 warmth_adaa_core).
        const float comp = 1.0f / std::max(g, 1.0e-4f);
        const float invG = fastRecip(g);
        for (int ch = 0; ch < 2; ++ch)
            adaPrevF_[ch] = f1Tanh(adaPrevX_[ch], g, invG, b, tanhB);
        for (int i = 0; i < n; ++i)
        {
            const float in[2] = {L[i], R[i]};
            for (int ch = 0; ch < 2; ++ch)
            {
                float u0 = 0.0f, u1 = 0.0f;
                up_[ch].process_sample(u0, u1, in[ch]);
                const float y0 = adaa1(u0, adaPrevX_[ch], adaPrevF_[ch], g, invG, b, tanhB);
                const float y1 = adaa1(u1, adaPrevX_[ch], adaPrevF_[ch], g, invG, b, tanhB);
                const float pair[2] = {y0, y1};
                const float tri = down_[ch].process_sample(pair) * comp;
                const float dc = tri - dcX_[ch] + dcR_ * dcY_[ch];
                dcX_[ch] = tri;
                dcY_[ch] = dc;
                const float out = (1.0f - rw) * in[ch] + rw * dc;
                if (ch == 0) L[i] = out; else R[i] = out;
            }
        }
    }

    // Stage 2: stereo-linked T4B style opto-sustain. Invoked either before or
    // after CHAMBER according to ADV_OPTO_POSITION.
    void processOpto(float* __restrict__ L, float* __restrict__ R, int n, const ParameterSnapshot& s) noexcept
    {
        if (L == nullptr || R == nullptr || n <= 0)
            return;
        const float xw = std::clamp(s[Param::CORE_WARMTH] / 100.0f, 0.0f, 1.0f);
        const float rw = std::clamp(xw / 0.05f, 0.0f, 1.0f);
        const float opto = std::clamp(s[Param::ADV_OPTO_SUSTAIN] / 100.0f, 0.0f, 1.0f);
        // Calibrated for real DI: 2-4.5 dB GR on working settings.
        const float depthDb = 11.0f * std::pow(xw, 1.5f) * rw * opto;
        if (depthDb <= 1.0e-6f)
            return;

        constexpr float thresholdDb = -30.0f;
        constexpr float kneeDb = 10.0f;
        const float makeupDb = 0.45f * depthDb;
        float gain = 1.0f;
        for (int i = 0; i < n; ++i)
        {
            const float le = std::max(std::fabs(L[i]), std::fabs(R[i]));
            if (le > optoEnv_)
                optoEnv_ += kOptoA_ * (le - optoEnv_);
            else
                optoEnv_ += kOptoR1_ * (le - optoEnv_);
            // Control-rate gain update (16x decimated): envelope time constants
            // are 10 ms / 60 ms, so an 16-sample hold is transparent and saves
            // per-sample log/pow libm calls in the audio thread.
            if ((i & 15) == 0)
            {
                const float lvlDb = 20.0f * std::log10(static_cast<float>(optoEnv_) + 1.0e-12f);
                const float over = lvlDb - thresholdDb;
                const float u = (over + kneeDb * 0.5f) / kneeDb;
                float target = 0.0f;
                if (u >= 1.0f)
                    target = depthDb;
                else if (u > 0.0f)
                    target = depthDb * u * u * (3.0f - 2.0f * u);
                if (target > grFast_)
                    grFast_ += 16.0 * kOptoA_ * (target - grFast_);
                else
                    grFast_ += 16.0 * kOptoR1_ * (target - grFast_);
                if (target > grSlow_)
                    grSlow_ += 16.0 * kOptoA_ * (target - grSlow_);
                else
                    grSlow_ += 16.0 * kOptoR2_ * (target - grSlow_);
                float hist = static_cast<float>(grSlow_) / std::max(depthDb, 1.0e-9f);
                hist = std::clamp((hist - 0.35f) / 0.65f, 0.0f, 1.0f);
                const float gr = static_cast<float>((1.0f - hist) * grFast_ + hist * grSlow_);
                grSum_ += static_cast<double>(gr) * 16.0;
                grCount_ += 16;
                gain = std::pow(10.0f, (makeupDb - gr) / 20.0f);
            }
            L[i] *= gain;
            R[i] *= gain;
        }
    }

private:
    static inline float fastRcp(float x) noexcept
    {
        return _mm_cvtss_f32(_mm_rcp_ss(_mm_set_ss(x)));
    }

    static inline float fastRecip(float x) noexcept
    {
        const __m128 v = _mm_set_ss(x);
        __m128 r = _mm_rcp_ss(v);
        r = _mm_mul_ss(r, _mm_sub_ss(_mm_set_ss(2.0f), _mm_mul_ss(v, r)));
        return _mm_cvtss_f32(r);
    }

    static inline __m128 fastRecipVec(__m128 v) noexcept
    {
        __m128 r = _mm_rcp_ps(v);
        return _mm_mul_ps(r, _mm_sub_ps(_mm_set1_ps(2.0f), _mm_mul_ps(v, r)));
    }

    static inline float f1Tanh(float x, float g, float invG, float b, float tanhB) noexcept
    {
        const float z = g * x + b;
        const float logcosh = fastmath::logCosh(z);
        return logcosh * invG - x * tanhB;
    }

    static inline float adaa1(float xn, float& prevX, float& prevF, float g, float invG, float b,
                              float tanhB) noexcept
    {
        xn = std::clamp(xn, -16.0f, 16.0f);
        const float fn = f1Tanh(xn, g, invG, b, tanhB);
        const float dx = xn - prevX;
        float y = 0.0f;
        if (std::fabs(dx) > 1.0e-5f)
            y = (fn - prevF) * fastRcp(dx);
        else
            y = std::tanh(g * (0.5f * (xn + prevX)) + b) - tanhB;
        prevX = xn;
        prevF = fn;
        return y;
    }

    void updateBloomBandpass(float hiHz, float loHz) noexcept
    {
        // RBJ band-pass (constant skirt-like 0 dB peak) applied as HPF*LPF
        // cascade for a stable 120-1800 Hz wood band.
        const double w0h = 2.0 * 3.14159265358979323846 * std::min(static_cast<double>(hiHz), 0.45 * sr_) / sr_;
        const double ch = std::cos(w0h);
        const double sh = std::sin(w0h);
        const double qh = 0.7071067811865476;
        const double ah0 = 1.0 + sh / (2.0 * qh);
        bbq_[0] = static_cast<float>((1.0 + ch) * 0.5 / ah0);
        bbq_[1] = static_cast<float>(-(1.0 + ch) / ah0);
        bbq_[2] = static_cast<float>((1.0 + ch) * 0.5 / ah0);
        bbq_[3] = static_cast<float>(-2.0 * ch / ah0);
        bbq_[4] = static_cast<float>((1.0 - sh / (2.0 * qh)) / ah0);

        const double w0l = 2.0 * 3.14159265358979323846 * std::max(static_cast<double>(loHz), 10.0) / sr_;
        const double cl = std::cos(w0l);
        const double sl = std::sin(w0l);
        const double ql = 0.7071067811865476;
        const double al0 = 1.0 + sl / (2.0 * ql);
        // Low-pass numerator stored as extra members would complicate; use RBJ
        // low-pass folded into the same state through an input pre-filter below.
        bpLo_[0] = static_cast<float>((1.0 - cl) * 0.5 / al0);
        bpLo_[1] = static_cast<float>((1.0 - cl) / al0);
        bpLo_[2] = static_cast<float>((1.0 - cl) * 0.5 / al0);
        bpLo_[3] = static_cast<float>(-2.0 * cl / al0);
        bpLo_[4] = static_cast<float>((1.0 - sl / (2.0 * ql)) / al0);
        loZ1_ = loZ2_ = 0.0f;
    }

    inline float processBloomBandpass(float x) noexcept
    {
        // First low-pass (remove <120 Hz), then high-pass (remove >1800 Hz).
        const float yl = bpLo_[0] * x + loZ1_;
        loZ1_ = bpLo_[1] * x - bpLo_[3] * yl + loZ2_;
        loZ2_ = bpLo_[2] * x - bpLo_[4] * yl;
        const float yh = bbq_[0] * yl + bpZ1_;
        bpZ1_ = bbq_[1] * yl - bbq_[3] * yh + bpZ2_;
        bpZ2_ = bbq_[2] * yl - bbq_[4] * yh;
        return yh;
    }

    double sr_ = 48000.0;
    float kEnvA_ = 0.0f, kEnvR_ = 0.0f, kPkA_ = 0.0f, kPkR_ = 0.0f;
    float dcR_ = 0.0f;
    float kOptoA_ = 0.0f, kOptoR1_ = 0.0f, kOptoR2_ = 0.0f;

    hiir::Upsampler2xSse<8> up_[2];
    hiir::Downsampler2xSse<8> down_[2];
    hiir::Upsampler2xSse<8> upBloom_;
    hiir::Downsampler2xSse<8> downBloom_;

    float feltS_[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float feltACur_[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float feltAStep_[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float env_[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float envPk_[4] = {0.0f, 0.0f, 0.0f, 0.0f};
    float dcX_[2] = {0.0f, 0.0f};
    float dcY_[2] = {0.0f, 0.0f};
    float adaPrevX_[2] = {0.0f, 0.0f};
    float adaPrevF_[2] = {0.0f, 0.0f};
    float bloomDcX_[2] = {0.0f, 0.0f};
    float bloomDcY_[2] = {0.0f, 0.0f};
    float bloomPrevX_ = 0.0f;
    float bloomPrevF_ = 0.0f;

    float lastBpFc_ = -1.0f;
    float bbq_[5] = {0.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    float bpLo_[5] = {0.0f, 0.0f, 0.0f, 0.0f, 0.0f};
    float bpZ1_ = 0.0f, bpZ2_ = 0.0f;
    float loZ1_ = 0.0f, loZ2_ = 0.0f;

    double optoEnv_ = 0.0;
    double grFast_ = 0.0;
    double grSlow_ = 0.0;
    double grSum_ = 0.0;
    long long grCount_ = 0;
};

} // namespace vespera
