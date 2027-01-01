// VESPERA - STRINGS stage (Iteration 3B, pure C++20 / SSE2, no JUCE / RT allocations).
// 24 digital waveguides C2..B3: calibrated Thiran fractional delay, loss LPF,
// DC block 18 Hz, dispersion allpass, loop soft-clip, micro-detune, asymmetric
// pickup taps, Bark register mask, L2 weights, Piano/Cello/Drone modes.
#pragma once

#include "parameter_registry.h"

#include "simd_compat.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstring>
#include <vector>

namespace vespera
{

class StringsStage
{
public:
    static constexpr int kNumStrings = 24;
    static constexpr int kMaxRingDec = 2048;

    StringsStage() = default;

    void prepare(double sampleRate) noexcept
    {
        sr_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
        const double minFreq = 440.0 * std::pow(2.0, (36.0 - 69.0) / 12.0) * 0.99;
        // Headroom for the DC-blocker phase-delay term in resolveDelay(): at
        // high sample rates its negative contribution can push nInt beyond
        // the bare sr/minFreq period, so keep a generous safety margin.
        maxLen_ = std::max(64, static_cast<int>(std::ceil(1.5 * sr_ / minFreq)) + 512);
        delay_.assign(static_cast<std::size_t>(kNumStrings) * static_cast<std::size_t>(maxLen_), 0.0f);
        for (int i = 0; i < kNumStrings; ++i)
            offset_[i] = i * maxLen_;
        ctrlHop_ = std::max(1, static_cast<int>(std::lround(sr_ / 100.0)));
        buildFilters();
        reset();
    }

    void reset() noexcept
    {
        std::fill(delay_.begin(), delay_.end(), 0.0f);
        for (int i = 0; i < kNumStrings; ++i)
        {
            apS1_[i] = apS2_[i] = 0.0f;
            lpState_[i] = 0.0f;
            dcX1_[i] = dcY1_[i] = 0.0f;
            rmsState_[i] = 0.0f;
            wcur_[i] = 0.0f;
            wTarget_[i] = 0.0f;
            vibDelta_[i] = 0.0f;
            lfoPhase_[i] = 0.0f;
        }
        writePos_ = 0;
        preHp_.reset();
        outHpL_.reset();
        outHpR_.reset();
        preLpState_ = 0.0f;
        celloEnv_ = 0.0f;
        celloPeak_ = 0.0f;
        celloAmp_ = 1.0f;
        dampCur_ = 1.0f;
        sampleCounter_ = 0;
        vibCounter_ = 0;
        lastSample_ = 0.0f;
        loopConfigured_ = false;
        configured_ = false;
        for (int i = 0; i < 24; ++i)
            gLoop_[i] = 0.999f;
        memset(&lastParams_, 0, sizeof(lastParams_));
    }

    // Returns direct and chamber-send stereo outputs in caller-provided buffers.
    void process(const float* __restrict__ inL, const float* __restrict__ inR,
                 float* __restrict__ directL, float* __restrict__ directR,
                 float* __restrict__ sendL, float* __restrict__ sendR,
                 int n, const ParameterSnapshot& s,
                 const float* gStr12, float damperGate) noexcept
    {
        if (directL == nullptr || directR == nullptr || sendL == nullptr || sendR == nullptr || n <= 0)
            return;
        const float xCore = std::clamp(s[Param::CORE_STRINGS] / 100.0f, 0.0f, 1.0f);
        if (xCore <= 0.0f)
        {
            std::memset(directL, 0, sizeof(float) * static_cast<std::size_t>(n));
            std::memset(directR, 0, sizeof(float) * static_cast<std::size_t>(n));
            std::memset(sendL, 0, sizeof(float) * static_cast<std::size_t>(n));
            std::memset(sendR, 0, sizeof(float) * static_cast<std::size_t>(n));
            return;
        }
        if (inL == nullptr)
            return;

        const int mode = std::clamp(s.choice(Param::ADV_STR_MODE), 0, 2);
        const float decay = std::clamp(s[Param::ADV_STR_DECAY], 0.5f, 8.0f);
        const float brightness = std::clamp(s[Param::ADV_STR_BRIGHTNESS], 1500.0f, 8000.0f);
        const float inharm = std::clamp(s[Param::ADV_STR_INHARMONICITY] / 100.0f, 0.0f, 1.0f);
        const float detuneCt = std::clamp(s[Param::ADV_STR_DETUNE], 0.0f, 10.0f);
        const float send = std::clamp(s[Param::ADV_STR_CHAMBER_SEND] / 100.0f, 0.0f, 1.0f);
        const float swellMs = std::clamp(s[Param::ADV_STR_SWELL_MS], 0.0f, 150.0f);
        const int span = std::clamp(s.choice(Param::ADV_STR_OCTAVE_SPAN), 0, 2);
        const int harmony = std::clamp(s.choice(Param::CORE_HARMONY), 0, 2);
        const bool droneLock = (mode == 2) && (harmony == 2);

        if (! configured_ || mode != pMode_ || std::fabs(decay - pDecay_) > 1.0e-6f ||
            std::fabs(brightness - pBrightness_) > 1.0e-4f ||
            std::fabs(inharm - pInharm_) > 1.0e-6f ||
            std::fabs(detuneCt - pDetune_) > 1.0e-6f ||
            std::fabs(swellMs - pSwell_) > 1.0e-5f)
        {
            configureLoop(decay, brightness, inharm, detuneCt, mode, swellMs);
            pMode_ = mode;
            pDecay_ = decay;
            pBrightness_ = brightness;
            pInharm_ = inharm;
            pDetune_ = detuneCt;
            pSwell_ = swellMs;
            configured_ = true;
        }

        // Weight target from latest ML g_str (root, span, L2, Bark mask, taper).
        float gLocal[12];
        if (gStr12 == nullptr)
        {
            for (int i = 0; i < 12; ++i)
                gLocal[i] = 1.0f / 12.0f;
            gStr12 = gLocal;
        }
        const float aStr = std::pow(xCore, 1.8f);
        float wTmp[kNumStrings];
        int root = 0;
        for (int i = 1; i < 12; ++i)
            if (gStr12[i] > gStr12[root])
                root = i;
        const float spanLo = (span == 0) ? 1.25f : ((span == 2) ? 0.75f : 1.0f);
        const float spanHi = (span == 0) ? 0.75f : ((span == 2) ? 1.25f : 1.0f);
        float norm = 1.0e-12f;
        for (int i = 0; i < kNumStrings; ++i)
        {
            const int pc = (36 + i) % 12;
            const float sp = (i < 12) ? spanLo : spanHi;
            wTmp[i] = gStr12[pc] * sp;
            norm += wTmp[i] * wTmp[i];
        }
        norm = std::sqrt(norm);
        for (int i = 0; i < kNumStrings; ++i)
            wTmp[i] /= norm;
        for (int i = 0; i < 8; ++i)
        {
            const int pc = (36 + i) % 12;
            const int interval = ((pc - root) % 12 + 12) % 12;
            if (interval == 1 || interval == 2 || interval == 3 || interval == 4 ||
                interval == 10 || interval == 11)
                wTmp[i] *= 0.18f;
        }
        norm = 1.0e-12f;
        for (int i = 0; i < kNumStrings; ++i)
            norm += wTmp[i] * wTmp[i];
        norm = std::sqrt(norm);
        for (int i = 0; i < kNumStrings; ++i)
            wTarget_[i] = (wTmp[i] / norm) * aStr;

        const float damperStrength = (mode == 0) ? 0.45f : 0.0f;
        const float dampTarget = 1.0f - damperStrength * std::clamp(damperGate, 0.0f, 1.0f);
        const float infl = std::clamp(inR != nullptr ? 0.5f * (inL[0] + inR[0]) : inL[0], -1.0f, 1.0f);
        (void) infl;

        const float celloAttMs = std::clamp(45.0f + 0.433f * swellMs, 45.0f, 110.0f);
        const bool cello = (mode == 1);

        std::uint32_t vibCounter = vibCounter_;
        const float pi2 = 6.2831853071795864769f;
        const float tanhScale = 4.0f;
        const simd::f32x4 vDcR = simd::set1(dcR_);
        const simd::f32x4 vOutScale = simd::set1(kOutScale);
        const simd::f32x4 vQuarter = simd::set1(0.25f);

        for (int idx = 0; idx < n; ++idx)
        {
            const float mono = (inR != nullptr) ? 0.5f * (inL[idx] + inR[idx]) : inL[idx];

            // Pre-filter: HPF 145 Hz (12 dB/oct) + LPF 4.2 kHz + transient tame.
            float xPre = preHp_.process(mono);
            preLpState_ += preLpAlpha_ * (xPre - preLpState_);
            xPre = preLpState_;
            xPre = tanhFast(1.6f * xPre) * (1.0f / 1.6f);

            // Cello bloom envelope (control-rate amplitude update, smooth attack).
            if (cello)
            {
                const float ax = std::fabs(xPre);
                if (ax > celloEnv_)
                    celloEnv_ += celloAtt_;
                else
                    celloEnv_ += celloRel_;
                if (ax > celloPeak_)
                    celloPeak_ = ax;
                else
                    celloPeak_ *= celloPeakDecay_;
                if ((vibCounter & 7u) == 0)
                {
                    const float denom = celloPeak_ + 1.0e-9f;
                    float shape = std::clamp(celloEnv_ / denom, 0.0f, 1.0f);
                    shape = std::pow(shape, 0.7f);
                    celloAmp_ = 0.15f + 0.85f * shape;
                }
                xPre *= celloAmp_;
            }

            // Control-rate weight smoothing, Drone AGC, Cello LFO/a1 updates.
            if ((vibCounter & 7u) == 0)
            {
                const simd::f32x4 k = simd::set1(0.016f);
                for (int grp = 0; grp < 6; ++grp)
                {
                    const int i0 = grp * 4;
                    const simd::f32x4 wc = simd::loadu(wcur_ + i0);
                    const simd::f32x4 wt = simd::loadu(wTarget_ + i0);
                    simd::storeu(wcur_ + i0, simd::add(wc, simd::mul(k, simd::sub(wt, wc))));
                }
            }
            if ((vibCounter & 31u) == 0)
            {
                if (cello)
                {
                    for (int i = 0; i < kNumStrings; ++i)
                    {
                        lfoPhase_[i] += lfoIncrement_[i];
                        if (lfoPhase_[i] >= pi2)
                            lfoPhase_[i] -= pi2;
                        const float vibAmp = 4.0f * static_cast<float>(sr_ / freq_[i]) *
                                             (0.6931471805599453f / 1200.0f);
                        float d = baseDelta_[i] + vibAmp * std::sin(lfoPhase_[i]);
                        if (d < 0.05f) d = 0.05f;
                        if (d > 2.4f) d = 2.4f;
                        a1Run_[i] = (1.0f - d) / (1.0f + d);
                        c1Run_[i] = a1Run_[i] + dispA_;
                        c2Run_[i] = a1Run_[i] * dispA_;
                    }
                }
                if (droneLock)
                {
                    const float targetE = 0.03f * 0.03f;
                    for (int i = 0; i < kNumStrings; ++i)
                    {
                        float ratio = 1.0f;
                        if (rmsState_[i] >= 1.0e-12f)
                            ratio = std::pow(targetE / rmsState_[i], 0.05f);
                        float g = gDecay_[i] * ratio;
                        g = std::clamp(g, 0.990f, 0.9998f);
                        gLoop_[i] = g;
                    }
                }
            }
            dampCur_ += dampCoeff_ * (dampTarget - dampCur_);
            ++vibCounter;
            ++sampleCounter_;

            float loopV[24];
            float tapV[24];
            const int writeNow = writePos_;
            for (int i = 0; i < kNumStrings; ++i)
            {
                int r = writeNow - nInt_[i];
                if (r < 0)
                    r += maxLen_;
                loopV[i] = delay_[static_cast<std::size_t>(offset_[i] + r)];
            }
            simd::f32x4 yDispV[6], yLpV[6], yDcV[6], fbV[6];
            const simd::f32x4 vDamp = simd::set1(dampCur_);
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 xv = simd::loadu(loopV + i0);
                const simd::f32x4 c1 = simd::loadu(c1Run_ + i0);
                const simd::f32x4 c2 = simd::loadu(c2Run_ + i0);
                const simd::f32x4 s1 = simd::loadu(apS1_ + i0);
                const simd::f32x4 s2 = simd::loadu(apS2_ + i0);
                const simd::f32x4 y = simd::add(simd::mul(c2, xv), s1);
                const simd::f32x4 ns1 = simd::add(simd::mul(c1, simd::sub(xv, y)), s2);
                const simd::f32x4 ns2 = simd::sub(xv, simd::mul(c2, y));
                simd::storeu(apS1_ + i0, ns1);
                simd::storeu(apS2_ + i0, ns2);
                yDispV[grp] = y;
            }
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 alphaV = simd::loadu(alpha_ + i0);
                const simd::f32x4 lpS = simd::loadu(lpState_ + i0);
                yLpV[grp] = simd::add(lpS, simd::mul(alphaV, simd::sub(yDispV[grp], lpS)));
                simd::storeu(lpState_ + i0, yLpV[grp]);
            }
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 dcX = simd::loadu(dcX1_ + i0);
                const simd::f32x4 dcY = simd::loadu(dcY1_ + i0);
                yDcV[grp] = simd::add(simd::sub(yLpV[grp], dcX), simd::mul(vDcR, dcY));
                simd::storeu(dcX1_ + i0, yLpV[grp]);
                simd::storeu(dcY1_ + i0, yDcV[grp]);
            }
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 ySc = simd::mul(tanhFastVec(simd::mul(vQuarter, yDcV[grp])),
                                               simd::set1(tanhScale));
                const simd::f32x4 gV = simd::loadu(gLoop_ + i0);
                fbV[grp] = simd::mul(simd::mul(gV, vDamp), ySc);
                if (droneLock)
                {
                    float fbTmp[4];
                    simd::storeu(fbTmp, fbV[grp]);
                    for (int lane = 0; lane < 4; ++lane)
                    {
                        const int i = i0 + lane;
                        rmsState_[i] += 0.001f * (fbTmp[lane] * fbTmp[lane] - rmsState_[i]);
                    }
                }
            }
            const simd::f32x4 vXPre = simd::set1(xPre);
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 wV = simd::loadu(wcur_ + i0);
                const simd::f32x4 writeV = simd::add(simd::mul(simd::mul(vXPre, wV), vOutScale),
                                                 fbV[grp]);
                float writeTmp[4];
                simd::storeu(writeTmp, writeV);
                    for (int lane = 0; lane < 4; ++lane)
                {
                    const int i = i0 + lane;
                    const int off = offset_[i];
                    delay_[static_cast<std::size_t>(off + writeNow)] = writeTmp[lane];
                    int rt = writeNow - tapDelay_[i];
                    if (rt < 0)
                        rt += maxLen_;
                    tapV[i] = delay_[static_cast<std::size_t>(off + rt)];
                }
            }
            ++writePos_;
            if (writePos_ >= maxLen_)
                writePos_ = 0;
            simd::f32x4 accL = simd::setzero();
            simd::f32x4 accR = simd::setzero();
            for (int grp = 0; grp < 6; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 tv = simd::loadu(tapV + i0);
                accL = simd::add(accL, simd::mul(tv, simd::loadu(panL_ + i0)));
                accR = simd::add(accR, simd::mul(tv, simd::loadu(panR_ + i0)));
            }
            alignas(16) float tmpL[4], tmpR[4];
            simd::store(tmpL, accL);
            simd::store(tmpR, accR);
            float sumL = (tmpL[0] + tmpL[1]) + (tmpL[2] + tmpL[3]);
            float sumR = (tmpR[0] + tmpR[1]) + (tmpR[2] + tmpR[3]);

            // Output bus HPF 140 Hz removes sub-bass double resonance with CHAMBER.
            sumL = outHpL_.process(sumL);
            sumR = outHpR_.process(sumR);
            directL[idx] = sumL * (1.0f - send);
            directR[idx] = sumR * (1.0f - send);
            sendL[idx] = sumL * send;
            sendR[idx] = sumR * send;
        }
        vibCounter_ = vibCounter;
        lastSample_ = (n > 0) ? inL[n - 1] : 0.0f;
    }

    float preFilterTestHeadroom() const noexcept { return lastSample_; }
    double sampleRate() const noexcept { return sr_; }

private:
    struct Biquad
    {
        float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f;
        float z1 = 0.0f, z2 = 0.0f;
        void reset() noexcept { z1 = z2 = 0.0f; }
        inline float process(float x) noexcept
        {
            const float y = b0 * x + z1;
            z1 = b1 * x - a1 * y + z2;
            z2 = b2 * x - a2 * y;
            return y;
        }
        void setHighpass(double sr, double f, double q) noexcept
        {
            const double w0 = 6.2831853071795864769 * f / sr;
            const double c = std::cos(w0), s = std::sin(w0);
            const double alpha = s / (2.0 * q);
            const double a0 = 1.0 + alpha;
            b0 = static_cast<float>((1.0 + c) * 0.5 / a0);
            b1 = static_cast<float>(-(1.0 + c) / a0);
            b2 = static_cast<float>((1.0 + c) * 0.5 / a0);
            a1 = static_cast<float>(-2.0 * c / a0);
            a2 = static_cast<float>((1.0 - alpha) / a0);
        }
        void setPeaking(double sr, double f, double gainDb, double q) noexcept
        {
            const double A = std::pow(10.0, gainDb / 40.0);
            const double w0 = 6.2831853071795864769 * f / sr;
            const double c = std::cos(w0), s = std::sin(w0);
            const double alpha = s / (2.0 * q);
            const double a0 = 1.0 + alpha / A;
            b0 = static_cast<float>((1.0 + alpha * A) / a0);
            b1 = static_cast<float>((-2.0 * c) / a0);
            b2 = static_cast<float>((1.0 - alpha * A) / a0);
            a1 = static_cast<float>((-2.0 * c) / a0);
            a2 = static_cast<float>((1.0 - alpha / A) / a0);
        }
    };

    static inline float tanhFast(float x) noexcept
    {
        if (x > 8.0f) return 1.0f;
        if (x < -8.0f) return -1.0f;
        const float x2 = x * x;
        const float num = x * (135135.0f + x2 * (17325.0f + x2 * (378.0f + x2)));
        const float den = 135135.0f + x2 * (62370.0f + x2 * (3150.0f + 28.0f * x2));
        return std::clamp(num / den, -1.0f, 1.0f);
    }

    static inline simd::f32x4 tanhFastVec(simd::f32x4 x) noexcept
    {
        x = simd::minv(simd::maxv(x, simd::set1(-2.5f)), simd::set1(2.5f));
        const simd::f32x4 x2 = simd::mul(x, x);
        const simd::f32x4 num = simd::mul(x, simd::add(simd::set1(15.0f), x2));
        const simd::f32x4 den = simd::add(simd::set1(15.0f), simd::mul(simd::set1(6.0f), x2));
        const simd::f32x4 y = simd::mul(num, simd::rcp(den));
        return simd::minv(simd::maxv(y, simd::set1(-1.0f)), simd::set1(1.0f));
    }

    void buildFilters() noexcept
    {
        preHp_.setHighpass(sr_, 145.0, 0.7071067811865476);
        outHpL_.setHighpass(sr_, 140.0, 0.7071067811865476);
        outHpR_.setHighpass(sr_, 140.0, 0.7071067811865476);
        const double pi = 3.14159265358979323846;
        const double fc = std::min(4200.0, 0.42 * sr_);
        preLpAlpha_ = static_cast<float>(1.0 - std::exp(-2.0 * pi * fc / sr_));
        dcR_ = static_cast<float>(std::exp(-2.0 * pi * 18.0 / sr_));
        celloRel_ = static_cast<float>(1.0 - std::exp(-1.0 / (0.080 * sr_)));
        celloPeakDecay_ = static_cast<float>(std::exp(-1.0 / (4.0 * sr_)));
        dampCoeff_ = static_cast<float>(1.0 - std::exp(-1.0 / (0.003 * sr_)));
        for (int i = 0; i < kNumStrings; ++i)
        {
            const int midi = 36 + i;
            freq_[i] = 440.0 * std::pow(2.0, (static_cast<double>(midi) - 69.0) / 12.0);
            const float pan = ((i & 1) == 0) ? 0.30f : -0.30f;
            panL_[i] = std::sqrt(0.5f * (1.0f - pan));
            panR_[i] = std::sqrt(0.5f * (1.0f + pan));
            lfoIncrement_[i] = static_cast<float>(2.0 * pi * kLfoRate[i] * 32.0 / sr_);
        }
    }

    static double allpassDelay(double freq, double sr, double a) noexcept
    {
        const double w = 2.0 * 3.14159265358979323846 * freq / sr;
        const std::complex<double> z = std::polar(1.0, -w);
        const std::complex<double> h = (a + z) / (1.0 + a * z);
        return -std::arg(h) / std::max(w, 1.0e-12);
    }

    static double lpfDelay(double freq, double sr, double alpha) noexcept
    {
        const double w = 2.0 * 3.14159265358979323846 * freq / sr;
        const std::complex<double> z = std::polar(1.0, -w);
        const std::complex<double> h = alpha / (1.0 - (1.0 - alpha) * z);
        return -std::arg(h) / std::max(w, 1.0e-12);
    }

    static double dcblockDelay(double freq, double sr, double dcR) noexcept
    {
        const double w = 2.0 * 3.14159265358979323846 * freq / sr;
        const std::complex<double> z = std::polar(1.0, -w);
        const std::complex<double> h = (1.0 - z) / (1.0 - dcR * z);
        return -std::arg(h) / std::max(w, 1.0e-12);
    }

    void resolveDelay(double freq, double alpha, double dispA, double dcR,
                      int& nOut, float& deltaOut) const noexcept
    {
        const double D = sr_ / freq;
        auto total = [&](int n, double dlt) -> double {
            const double a1 = (1.0 - dlt) / (1.0 + dlt);
            return n + allpassDelay(freq, sr_, a1) + lpfDelay(freq, sr_, alpha) +
                   dcblockDelay(freq, sr_, dcR) + allpassDelay(freq, sr_, dispA);
        };
        const double baseTotal = allpassDelay(freq, sr_, (1.0 - 0.75) / (1.0 + 0.75)) +
                                 lpfDelay(freq, sr_, alpha) + dcblockDelay(freq, sr_, dcR) +
                                 allpassDelay(freq, sr_, dispA);
        const int center = static_cast<int>(std::lround(D - baseTotal));
        double bestErr = 1.0e30;
        int bestN = std::max(1, static_cast<int>(std::lround(D - 0.75)));
        double bestDelta = 0.75;
        for (int nc = std::max(1, center - 5); nc <= center + 5; ++nc)
        {
            double lo = 0.25, hi = 1.25;
            double fLo = total(nc, lo) - D;
            double fHi = total(nc, hi) - D;
            if (fLo * fHi <= 0.0)
            {
                for (int it = 0; it < 40; ++it)
                {
                    const double mid = 0.5 * (lo + hi);
                    if (total(nc, mid) - D > 0.0)
                        hi = mid;
                    else
                        lo = mid;
                }
                const double dlt = 0.5 * (lo + hi);
                const double err = std::fabs(total(nc, dlt) - D);
                if (err < bestErr)
                {
                    bestErr = err;
                    bestN = nc;
                    bestDelta = dlt;
                }
            }
        }
        nOut = bestN;
        deltaOut = static_cast<float>(std::clamp(bestDelta, 0.25, 1.25));
    }

    void configureLoop(float decay, float brightness, float inharm, float detuneCt,
                       int mode, float swellMs) noexcept
    {
        const double pi = 3.14159265358979323846;
        dispA_ = 0.35f * std::clamp(inharm, 0.0f, 1.0f);
        const double dcR = std::exp(-2.0 * pi * 18.0 / sr_);
        const double f0 = 440.0 * std::pow(2.0, (36.0 - 69.0) / 12.0);
        const double fLast = 440.0 * std::pow(2.0, (59.0 - 69.0) / 12.0);
        double alphaI[kNumStrings];
        double freqsEff[kNumStrings];
        double t60[kNumStrings];
        for (int i = 0; i < kNumStrings; ++i)
        {
            const float fcFactor = 0.95f + 0.45f * static_cast<float>(i) / 23.0f;
            const double fc = std::clamp(static_cast<double>(brightness) * fcFactor * 1.25,
                                          500.0, 0.45 * sr_);
            alphaI[i] = 1.0 - std::exp(-2.0 * pi * fc / sr_);
            alpha_[i] = static_cast<float>(alphaI[i]);
            const float cents = kDetunePattern[i] * detuneCt;
            freqsEff[i] = freq_[i] * std::pow(2.0, static_cast<double>(cents) / 1200.0);
            if (mode == 0)
            {
                const double norm = (freq_[i] - f0) / (fLast - f0 + 1.0e-9);
                const double factor = std::clamp(1.0 - 0.32 * norm, 0.62, 1.0);
                t60[i] = static_cast<double>(decay) * (3.5 / 2.8) * factor;
            }
            else if (mode == 1)
            {
                t60[i] = static_cast<double>(decay);
            }
            else
            {
                t60[i] = std::max(static_cast<double>(decay), 4.0);
            }
            gDecay_[i] = static_cast<float>(std::min(
                std::pow(10.0, -3.0 / (std::max(t60[i], 0.15) * freqsEff[i])), 0.9998));
            gLoop_[i] = std::max(gDecay_[i], 0.0f);
            resolveDelay(freqsEff[i], alphaI[i], dispA_, dcR, nInt_[i], baseDelta_[i]);
            nInt_[i] = std::clamp(nInt_[i], 1, maxLen_ - 4);
            baseA1_[i] = (1.0f - baseDelta_[i]) / (1.0f + baseDelta_[i]);
            a1Run_[i] = baseA1_[i];
            c1Run_[i] = baseA1_[i] + dispA_;
            c2Run_[i] = baseA1_[i] * dispA_;
            tapDelay_[i] = std::clamp(static_cast<int>(kTapFraction[i] *
                                                        static_cast<float>(nInt_[i] + 1)),
                                      1, maxLen_ - 1);
        }
        celloAtt_ = static_cast<float>(1.0 - std::exp(-1.0 / (std::clamp(45.0 + 0.433 * swellMs, 45.0, 110.0) * 1.0e-3 * sr_)));
        loopConfigured_ = true;
    }

    double sr_ = 48000.0;
    int maxLen_ = 1024;
    int ctrlHop_ = 480;
    std::vector<float> delay_;
    int offset_[kNumStrings] = {};
    int writePos_ = 0;

    float apS1_[kNumStrings] = {};
    float apS2_[kNumStrings] = {};
    float a1Run_[kNumStrings] = {};
    float c1Run_[kNumStrings] = {};
    float c2Run_[kNumStrings] = {};
    float lpState_[kNumStrings] = {};
    float dcX1_[kNumStrings] = {};
    float dcY1_[kNumStrings] = {};
    float rmsState_[kNumStrings] = {};
    float wcur_[kNumStrings] = {};
    float wTarget_[kNumStrings] = {};
    float vibDelta_[kNumStrings] = {};
    float lfoPhase_[kNumStrings] = {};
    float lfoIncrement_[kNumStrings] = {};
    float gLoop_[kNumStrings] = {};
    float gDecay_[kNumStrings] = {};
    float alpha_[kNumStrings] = {};
    float baseDelta_[kNumStrings] = {};
    float baseA1_[kNumStrings] = {};
    float panL_[kNumStrings] = {};
    float panR_[kNumStrings] = {};
    double freq_[kNumStrings] = {};
    int nInt_[kNumStrings] = {};
    int tapDelay_[kNumStrings] = {};
    float dispA_ = 0.0875f;
    float dcR_ = 0.0f;
    float preLpAlpha_ = 0.0f;
    float celloAtt_ = 0.0f;
    float celloRel_ = 0.0f;
    float celloPeakDecay_ = 0.0f;

    Biquad preHp_;
    Biquad outHpL_;
    Biquad outHpR_;
    float preLpState_ = 0.0f;
    float celloEnv_ = 0.0f;
    float celloPeak_ = 0.0f;
    float celloAmp_ = 1.0f;
    float dampCur_ = 1.0f;
    float dampCoeff_ = 0.0f;
    long long sampleCounter_ = 0;
    std::uint32_t vibCounter_ = 0;
    float lastSample_ = 0.0f;

    // Frozen 3A deterministic tables.
    static constexpr float kDetunePattern[24] = {
        -0.9740554727f, -0.2352148388f, 0.0279088853f, -0.0257265916f,
        0.8699632852f, -0.3121297302f, 0.7956566108f, 0.9982735098f,
        -0.5726936122f, 0.9460118242f, -0.8662024254f, -0.2060549894f,
        0.9740554727f, 0.2352148388f, -0.0279088853f, 0.0257265916f,
        -0.8699632852f, 0.3121297302f, -0.7956566108f, -0.9982735098f,
        0.5726936122f, -0.9460118242f, 0.8662024254f, 0.2060549894f};
    static constexpr float kTapFraction[24] = {
        0.2111183415f, 0.1849753411f, 0.1928293592f, 0.2457594409f,
        0.1869514879f, 0.2574663658f, 0.2540362045f, 0.3061094283f,
        0.3301694114f, 0.2477942374f, 0.3118483527f, 0.2055624647f,
        0.2504186279f, 0.2649317020f, 0.3054477006f, 0.2158526833f,
        0.3534039389f, 0.1960478220f, 0.3032780264f, 0.2020089661f,
        0.3395629042f, 0.2685316940f, 0.3154380481f, 0.2171215883f};
    static constexpr float kLfoRate[24] = {
        0.3163744990f, 0.3422838344f, 0.3990422291f, 0.2877667980f,
        0.2394840696f, 0.4689907448f, 0.2709110727f, 0.2453398215f,
        0.3935042285f, 0.4356650041f, 0.2755053970f, 0.3229319146f,
        0.2897582411f, 0.3553644327f, 0.3671669072f, 0.3775987263f,
        0.3526523163f, 0.4058078940f, 0.3391152460f, 0.4203259209f,
        0.3503025071f, 0.2471199477f, 0.3740395206f, 0.2382474931f};
    static constexpr float kOutScale = 0.29f;

    bool configured_ = false;
    bool loopConfigured_ = false;
    int pMode_ = -1;
    float pDecay_ = -1.0f;
    float pBrightness_ = -1.0f;
    float pInharm_ = -1.0f;
    float pDetune_ = -1.0f;
    float pSwell_ = -1.0f;
    struct { int a; } lastParams_;

    // C++17/20 does not allow static constexpr float arrays in-class without
    // out-of-class definition in older compilers; provide inline via accessor
    // through these definitions below is handled by inline constexpr variables.
};

} // namespace vespera
