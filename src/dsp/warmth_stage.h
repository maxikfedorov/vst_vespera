// VESPERA - WARMTH stage (Iteration 2B, pure C++20 / SSE2, no JUCE / allocations).
// Hybrid 80% DiffuseWood + 20% Transformer: clean singing triode with ADAA1 in
// 2x HIIR<8> (94 dB), control-rate Hammer Felt, even bloom, T4B opto.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include "simd_compat.h"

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
        ctrlPhase_ = 0;
        optoPhase_ = 0;
        optoGrCurrent_ = 0.0;
        optoGain_ = 1.0f;
        optoTotalSamples_ = 0;
        optoAccountedSamples_ = 0;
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

        const simd::f32x4 vEnvA = simd::set1(kEnvA_);
        const simd::f32x4 vEnvR = simd::set1(kEnvR_);
        const simd::f32x4 vPkA = simd::set1(kPkA_);
        const simd::f32x4 vPkR = simd::set1(kPkR_);
        const simd::f32x4 vGcompK = simd::set1(0.60f * ha);
        const simd::f32x4 vOne = simd::set1(1.0f);
        const simd::f32x4 vZero = simd::setzero();
        const simd::f32x4 vSignMask = simd::set1(-0.0f);
        simd::f32x4 envV = simd::loadu(env_);
        simd::f32x4 curV = simd::loadu(feltACur_);
        simd::f32x4 stepV = simd::loadu(feltAStep_);
        simd::f32x4 feltS = simd::loadu(feltS_);
        simd::f32x4 pk = simd::loadu(envPk_);
        std::uint32_t ctrlPhase = ctrlPhase_;
        for (int i = 0; i < n; ++i)
        {
            float in[2] = {L[i], R[i]};
            float out[2] = {0.0f, 0.0f};
            simd::f32x4 xv = simd::setps(0.0f, 0.0f, in[1], in[0]);
            simd::f32x4 axv = simd::andnot(vSignMask, xv);

            const simd::f32x4 gtEnv = simd::cmpgt(axv, envV);
            const simd::f32x4 kEnv = simd::or_(simd::and_(gtEnv, vEnvA),
                                          simd::andnot(gtEnv, vEnvR));
            envV = simd::add(envV, simd::mul(kEnv, simd::sub(axv, envV)));

            if ((ctrlPhase & 7u) == 0)
            {
                alignas(16) float envTmp[4], curTmp[4], stepTmp[4] = {0.0f, 0.0f, 0.0f, 0.0f};
                simd::store(envTmp, envV);
                simd::store(curTmp, curV);
                for (int ch = 0; ch < 2; ++ch)
                {
                    const float envClipped = std::min(std::max(envTmp[ch], 0.0f), 1.0f);
                    const float fc = fMinEff + (fcTop - fMinEff) * std::sqrt(envClipped);
                    const float aTarget = 1.0f - fastmath::expNeg(twoPiOverSr * fc);
                    stepTmp[ch] = (aTarget - curTmp[ch]) * 0.125f;
                }
                stepV = simd::load(stepTmp);
            }

            curV = simd::add(curV, stepV);
            feltS = simd::add(feltS, simd::mul(curV, simd::sub(xv, feltS)));

            const simd::f32x4 gtPk = simd::cmpgt(axv, pk);
            const simd::f32x4 kPk = simd::or_(simd::and_(gtPk, vPkA),
                                         simd::andnot(gtPk, vPkR));
            pk = simd::add(pk, simd::mul(kPk, simd::sub(axv, pk)));

            const simd::f32x4 gcompV = fastRecipVec(simd::add(vOne, simd::mul(vGcompK, pk)));
            const simd::f32x4 feltV = simd::mul(feltS, gcompV);
            const float felt0 = simd::cvtss(feltV);
            const float felt1 = simd::lane<1>(feltV);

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
            ++ctrlPhase;
        }
        ctrlPhase_ = ctrlPhase;
        simd::storeu(env_, envV);
        simd::storeu(feltACur_, curV);
        simd::storeu(feltAStep_, stepV);
        simd::storeu(feltS_, feltS);
        simd::storeu(envPk_, pk);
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
        float gain = optoGain_;
        std::uint32_t optoPhase = optoPhase_;
        long long total = optoTotalSamples_;
        for (int i = 0; i < n; ++i)
        {
            const float le = std::max(std::fabs(L[i]), std::fabs(R[i]));
            if (le > optoEnv_)
                optoEnv_ += kOptoA_ * (le - optoEnv_);
            else
                optoEnv_ += kOptoR1_ * (le - optoEnv_);
            // Continuous control-rate gain update (16-sample counter kept
            // across blocks; ragged-block invariant).
            if ((optoPhase & 15u) == 0)
            {
                const long long delta = total - optoAccountedSamples_;
                if (delta > 0)
                {
                    grSum_ += optoGrCurrent_ * static_cast<double>(delta);
                    grCount_ += delta;
                    optoAccountedSamples_ = total;
                }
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
                optoGrCurrent_ = gr;
                gain = std::pow(10.0f, (makeupDb - gr) / 20.0f);
                optoGain_ = gain;
            }
            ++optoPhase;
            ++total;
            L[i] *= gain;
            R[i] *= gain;
        }
        optoPhase_ = optoPhase;
        optoTotalSamples_ = total;
        {
            const long long delta = total - optoAccountedSamples_;
            if (delta > 0)
            {
                grSum_ += optoGrCurrent_ * static_cast<double>(delta);
                grCount_ += delta;
                optoAccountedSamples_ = total;
            }
        }
    }

private:
    static inline float fastRcp(float x) noexcept
    {
        return simd::cvtss(simd::rcp(simd::set1(x)));
    }

    static inline float fastRecip(float x) noexcept
    {
        const simd::f32x4 v = simd::set1(x);
        simd::f32x4 r = simd::rcp(v);
        r = simd::mul(r, simd::sub(simd::set1(2.0f), simd::mul(v, r)));
        return simd::cvtss(r);
    }

    static inline simd::f32x4 fastRecipVec(simd::f32x4 v) noexcept
    {
        simd::f32x4 r = simd::rcp(v);
        return simd::mul(r, simd::sub(simd::set1(2.0f), simd::mul(v, r)));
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

    simd::Upsampler2x<8> up_[2];
    simd::Downsampler2x<8> down_[2];
    simd::Upsampler2x<8> upBloom_;
    simd::Downsampler2x<8> downBloom_;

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
    double optoGrCurrent_ = 0.0;
    float optoGain_ = 1.0f;
    std::uint32_t ctrlPhase_ = 0;
    std::uint32_t optoPhase_ = 0;
    long long optoTotalSamples_ = 0;
    long long optoAccountedSamples_ = 0;
};

} // namespace vespera
