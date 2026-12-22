// VESPERA - WARMTH stage (Iteration 2B, pure C++20 / SSE2, no JUCE / allocations).
// Hybrid 80% DiffuseWood + 20% Transformer: clean singing triode with ADAA1 in
// 2x HIIR<10>, open Hammer Felt, subtle band-limited even bloom, T4B opto.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include <hiir/Downsampler2xSse.h>
#include <hiir/Upsampler2xSse.h>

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
        const double c[10] = {
            0.026280277370383145, 0.099994562200117765, 0.20785425737827937,
            0.33334081139102473,  0.46167004060691091,  0.58273462309510859,
            0.69172302956824328,  0.78828933879250873,  0.87532862123185262,
            0.9580617608216595};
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
            feltS_[ch] = 0.0f;
            env_[ch] = 0.0f;
            envPk_[ch] = 0.0f;
            dcX_[ch] = 0.0f;
            dcY_[ch] = 0.0f;
            adaPrevX_[ch] = 0.0f;
            adaPrevF_[ch] = 0.0f;
            bloomDcX_[ch] = 0.0f;
            bloomDcY_[ch] = 0.0f;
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
    void processStage1(float* L, float* R, int n, const ParameterSnapshot& s) noexcept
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
        const float driveDb = 8.0f + 10.0f * xw;
        const float drive = std::pow(10.0f, driveDb / 20.0f);
        const float triComp = 1.0f / std::max(drive * g, 1.0e-4f);

        // 20% of Path C: band-limited even bloom 120-1800 Hz.
        const float bloomMix = 0.065f * rw * (0.45f + 0.55f * xw);
        const float bloomG = 1.9f;
        const float bloomB = 0.16f + 0.12f * bias;
        const float bloomTanhB = std::tanh(bloomB);
        const float bloomDrive = std::pow(10.0f, (9.0f + 5.0f * xw) / 20.0f);
        const float bloomComp = 1.0f / std::max(bloomDrive * bloomG, 1.0e-4f);
        for (int ch = 0; ch < 2; ++ch)
            adaPrevF_[ch] = f1Tanh(adaPrevX_[ch], g, b, tanhB);
        bloomPrevF_ = f1Tanh(bloomPrevX_, bloomG, bloomB, bloomTanhB);
        const float bpFc = std::min(1800.0f, 0.42f * static_cast<float>(sr_));
        if (std::fabs(bpFc - lastBpFc_) > 1.0e-3f)
        {
            updateBloomBandpass(bpFc, 120.0f);
            lastBpFc_ = bpFc;
        }

        for (int i = 0; i < n; ++i)
        {
            float in[2] = {L[i], R[i]};
            float out[2] = {0.0f, 0.0f};
            for (int ch = 0; ch < 2; ++ch)
            {
                const float x = in[ch];
                const float ax = std::fabs(x);
                if (ax > env_[ch])
                    env_[ch] += kEnvA_ * (ax - env_[ch]);
                else
                    env_[ch] += kEnvR_ * (ax - env_[ch]);
                const float envClipped = std::min(std::max(env_[ch], 0.0f), 1.0f);
                const float fc = fMinEff + (fcTop - fMinEff) * std::sqrt(envClipped);
                const float a = 1.0f - fastmath::expNeg(twoPiOverSr * fc);
                feltS_[ch] += a * (x - feltS_[ch]);
                if (ax > envPk_[ch])
                    envPk_[ch] += kPkA_ * (ax - envPk_[ch]);
                else
                    envPk_[ch] += kPkR_ * (ax - envPk_[ch]);
                const float gcomp = 1.0f / (1.0f + 0.60f * ha * envPk_[ch]);
                const float felt = feltS_[ch] * gcomp;

                // 2x HIIR + ADAA1 biased Class-A triode.
                float up0 = 0.0f, up1 = 0.0f;
                up_[ch].process_sample(up0, up1, felt * drive);
                const float y0 = adaa1(up0, adaPrevX_[ch], adaPrevF_[ch], g, b, tanhB);
                const float y1 = adaa1(up1, adaPrevX_[ch], adaPrevF_[ch], g, b, tanhB);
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
                                  bloomG, bloomB, bloomTanhB) * bloomComp;
                blo = processBloomBandpass(blo);
                out[0] += bloomMix * blo;
                out[1] += bloomMix * blo;
            }
            L[i] = out[0];
            R[i] = out[1];
        }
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
        for (int ch = 0; ch < 2; ++ch)
            adaPrevF_[ch] = f1Tanh(adaPrevX_[ch], g, b, tanhB);
        for (int i = 0; i < n; ++i)
        {
            const float in[2] = {L[i], R[i]};
            for (int ch = 0; ch < 2; ++ch)
            {
                float u0 = 0.0f, u1 = 0.0f;
                up_[ch].process_sample(u0, u1, in[ch]);
                const float y0 = adaa1(u0, adaPrevX_[ch], adaPrevF_[ch], g, b, tanhB);
                const float y1 = adaa1(u1, adaPrevX_[ch], adaPrevF_[ch], g, b, tanhB);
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
    void processOpto(float* L, float* R, int n, const ParameterSnapshot& s) noexcept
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
    static inline float f1Tanh(float x, float g, float b, float tanhB) noexcept
    {
        const float z = g * x + b;
        const float logcosh = fastmath::logCosh(z);
        return logcosh / g - x * tanhB;
    }

    static inline float adaa1(float xn, float& prevX, float& prevF, float g, float b,
                              float tanhB) noexcept
    {
        xn = std::clamp(xn, -16.0f, 16.0f);
        const float fn = f1Tanh(xn, g, b, tanhB);
        const float dx = xn - prevX;
        float y = 0.0f;
        if (std::fabs(dx) > 1.0e-5f)
            y = (fn - prevF) / dx;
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

    hiir::Upsampler2xSse<10> up_[2];
    hiir::Downsampler2xSse<10> down_[2];
    hiir::Upsampler2xSse<10> upBloom_;
    hiir::Downsampler2xSse<10> downBloom_;

    float feltS_[2] = {0.0f, 0.0f};
    float env_[2] = {0.0f, 0.0f};
    float envPk_[2] = {0.0f, 0.0f};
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
