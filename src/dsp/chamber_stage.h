// VESPERA - CHAMBER stage (Iteration 2B, pure C++20 / SSE2, no JUCE / allocations).
// Hybrid 80% Path B DiffuseWood: 8 soft low wood modes in 2x simd::f32x4 TPT SVF,
// gentle voicing tilt, 5-stage Schroeder allpass stereo field above 400 Hz,
// mid-anchor Side HPF, and controlled semi-hollow feedback with loop limiter.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include "simd_compat.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace vespera
{

class ChamberStage
{
public:
    ChamberStage() = default;

    void prepare(double sampleRate) noexcept
    {
        sr_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
        kHp55_ = 1.0f - std::exp(-6.2831853071795864769f * 55.0f / static_cast<float>(sr_));
        kFbDelay_ = std::clamp(static_cast<int>(std::lround(0.0055 * sr_)), 1, 4095);
        kFbAttack_ = 1.0 - std::exp(-1.0 / (0.004 * sr_));
        kFbRelease_ = 1.0 - std::exp(-1.0 / (0.080 * sr_));

        const double delaysMs[5] = {5.3, 9.7, 15.1, 23.3, 33.7};
        for (int k = 0; k < 5; ++k)
        {
            apDelay_[k] = std::clamp(static_cast<int>(std::lround(delaysMs[k] * 0.001 * sr_)), 1, 8191);
            apG_[k] = 0.62f;
        }
        // 400 Hz 6th-order Butterworth highpass (3 biquads), side diffuser front.
        const double q400[3] = {0.5176380902, 0.7071067812, 1.9318516526};
        for (int k = 0; k < 3; ++k)
            sideHp_[k].setHighpass(sr_, 400.0, q400[k]);
        // Feedback band 220-1400 Hz.
        fbHp_.setHighpass(sr_, 220.0, 0.7071067812);
        fbLp_.setLowpass(sr_, 1400.0, 0.7071067812);
        lastAnchor_ = -1.0;
        lastVoicing_ = -1;
        lastModeVoicing_ = -1;
        lastSizeK_ = -1.0f;
        lastDamping_ = -1.0f;
        lastFhole_ = -1.0f;
        lastLowGain_ = -1.0f;
        reset();
    }

    void reset() noexcept
    {
        voicing_ = 0;
        lastAnchor_ = -1.0;
        lastVoicing_ = -1;
        for (int k = 0; k < 2; ++k)
        {
            modeS1_[k] = simd::setzero();
            modeS2_[k] = simd::setzero();
        }
        for (int k = 0; k < 3; ++k)
            sideHp_[k].reset();
        for (int k = 0; k < 4; ++k)
            anchorHp_[k].reset();
        fbHp_.reset();
        fbLp_.reset();
        hp55Low_ = 0.0f;
        fbPrevX_ = 0.0f;
        fbPrevF_ = 0.0f;
        fbRms_ = 0.0;
        fbLim_ = 1.0;
        fbLimTarget_ = 1.0;
        std::memset(apBuf_, 0, sizeof(apBuf_));
        std::memset(apWr_, 0, sizeof(apWr_));
        std::memset(fbBuf_, 0, sizeof(fbBuf_));
        fbWr_ = 0;
        fbCtr_ = 0;
        for (int k = 0; k < 6; ++k)
            tilt_[k].reset();
    }

    // Process stereo L/R in-place. When CORE_CHAMBER=0 (r_c=0) the stage is a
    // strict no-op (including all chamber-only controls), preserving stereo.
    void process(float* __restrict__ L, float* __restrict__ R, int n, const ParameterSnapshot& s) noexcept
    {
        if (L == nullptr || R == nullptr || n <= 0)
            return;
        const float xch = std::clamp(s[Param::CORE_CHAMBER] / 100.0f, 0.0f, 1.0f);
        if (xch <= 0.0f)
            return;
        const float rc = std::clamp(xch / 0.05f, 0.0f, 1.0f);
        const int voicing = std::clamp(s.choice(Param::CORE_VOICING), 0, 2);
        const float sizeK = std::clamp(s[Param::ADV_BODY_SIZE], 0.80f, 1.25f);
        const float damping = std::clamp(s[Param::ADV_BODY_DAMPING] / 100.0f, 0.0f, 1.0f);
        const float fhole = std::clamp(s[Param::ADV_FHOLE_AIR] / 100.0f, 0.0f, 1.0f);
        const float width01 = std::clamp(s[Param::ADV_SOUNDBOARD_WIDTH] / 100.0f, 0.0f, 1.0f);
        const float bloom = std::clamp(s[Param::ADV_FEEDBACK_BLOOM] / 100.0f, 0.0f, 1.0f);
        const float anchorHz = std::clamp(s[Param::ADV_SUB_ANCHOR_HZ], 60.0f, 180.0f);
        const float chamberGain = rc * (0.25f + 0.75f * xch);
        const float lowGain = 0.42f * chamberGain;
        const float directGain = 1.0f;
        // 80/20 hybrid: Path B broad circular wood field with slightly wider
        // Path C-like open side field; width parameter scales it smoothly.
        const float sideGain = 0.64f * width01 * rc;
        const float fbGain = std::clamp(rc * 1.45f * bloom, 0.0f, 0.88f);

        if (lastAnchor_ < 0.0 || std::fabs(anchorHz - lastAnchor_) > 0.01f)
        {
            for (int k = 0; k < 4; ++k)
                anchorHp_[k].setHighpass(sr_, anchorHz, 0.7071067812);
            lastAnchor_ = anchorHz;
        }
        if (voicing != lastVoicing_)
        {
            setVoicingTilt(voicing);
            lastVoicing_ = voicing;
        }

        // Cache low-mode SVF coefficients across blocks; recompute only on change.
        if (voicing != lastModeVoicing_ || std::fabs(sizeK - lastSizeK_) > 1.0e-6f ||
            std::fabs(damping - lastDamping_) > 1.0e-6f || std::fabs(fhole - lastFhole_) > 1.0e-6f ||
            std::fabs(lowGain - lastLowGain_) > 1.0e-7f)
        {
            for (int k = 0; k < 8; ++k)
            {
                const int grp = k / 4;
                const int lane = k % 4;
                float f = kLowFreq_[voicing][k];
                float q = kLowQ_[voicing][k] * (1.35f - 0.70f * damping);
                q = std::clamp(q, 1.8f, 3.5f);
                float amp = kLowAmp_[voicing][k];
                if (k == 0)
                {
                    f *= 1.0f + 0.25f * (fhole - 0.5f);
                    amp *= (0.35f + 1.30f * fhole);
                }
                f = f / sizeK;
                f = std::clamp(f, 25.0f, 0.42f * static_cast<float>(sr_));
                const double w0 = 6.2831853071795864769 * static_cast<double>(f) / sr_;
                const float gg = static_cast<float>(std::tan(w0 * 0.5));
                const float rr = 1.0f / q;
                const float bb1 = 1.0f / (1.0f + gg * (gg + rr));
                const float bb2 = gg * bb1;
                const float bb3 = gg * bb2;
                modeB1_[grp][lane] = bb1;
                modeB2_[grp][lane] = bb2;
                modeB3_[grp][lane] = bb3;
                modeCw_[grp][lane] = amp * lowGain;
            }
            lastModeVoicing_ = voicing;
            lastSizeK_ = sizeK;
            lastDamping_ = damping;
            lastFhole_ = fhole;
            lastLowGain_ = lowGain;
        }
        simd::f32x4 vb1[2], vb2[2], vb3[2], vcw[2];
        for (int k = 0; k < 2; ++k)
        {
            vb1[k] = simd::loadu(modeB1_[k]);
            vb2[k] = simd::loadu(modeB2_[k]);
            vb3[k] = simd::loadu(modeB3_[k]);
            vcw[k] = simd::loadu(modeCw_[k]);
        }
        simd::f32x4 ms1a = modeS1_[0], ms2a = modeS2_[0];
        simd::f32x4 ms1b = modeS1_[1], ms2b = modeS2_[1];

        std::uint32_t fbCtr = fbCtr_;
        for (int i = 0; i < n; ++i)
        {
            const float midIn = 0.5f * (L[i] + R[i]);

            // Direct path voicing tilt (gentle, no boom, open top).
            float direct = midIn;
            for (int b = 0; b < tiltCount_; ++b)
                direct = tilt_[b].process(direct);

            // 55 Hz one-pole highpass excitation for the wooden modes.
            hp55Low_ += kHp55_ * (midIn - hp55Low_);
            const float exc = midIn - hp55Low_;

            // 8 low modes: 2x simd::f32x4 TPT/ZDF SVF (4 lanes each, state kept in registers).
            const simd::f32x4 xv = simd::set1(exc);
            simd::f32x4 accA, accB;
            {
                const simd::f32x4 vv = simd::sub(xv, ms2a);
                const simd::f32x4 ybp = simd::add(simd::mul(vb1[0], ms1a), simd::mul(vb2[0], vv));
                const simd::f32x4 ylp = simd::add(ms2a, simd::add(simd::mul(vb2[0], ms1a), simd::mul(vb3[0], vv)));
                ms1a = simd::sub(simd::add(ybp, ybp), ms1a);
                ms2a = simd::sub(simd::add(ylp, ylp), ms2a);
                accA = simd::mul(vcw[0], ybp);
            }
            {
                const simd::f32x4 vv = simd::sub(xv, ms2b);
                const simd::f32x4 ybp = simd::add(simd::mul(vb1[1], ms1b), simd::mul(vb2[1], vv));
                const simd::f32x4 ylp = simd::add(ms2b, simd::add(simd::mul(vb2[1], ms1b), simd::mul(vb3[1], vv)));
                ms1b = simd::sub(simd::add(ybp, ybp), ms1b);
                ms2b = simd::sub(simd::add(ylp, ylp), ms2b);
                accB = simd::mul(vcw[1], ybp);
            }
            const simd::f32x4 acc = simd::add(accA, accB);
            alignas(16) float tmp[4];
            simd::store(tmp, acc);
            const float lowM = (tmp[0] + tmp[1]) + (tmp[2] + tmp[3]);

            float midOut = directGain * direct + lowM;

            // Controlled semi-hollow feedback (fixed 5.5 ms delay, BPF 220-1400,
            // ADAA1 tanh, RMS loop limiter <0.92).
            if (fbGain > 1.0e-6f)
            {
                const float delayed = fbBuf_[(fbWr_ - kFbDelay_ + 4096) & 4095];
                const float fb = fbGain * static_cast<float>(fbLim_) * delayed;
                const float v = midOut + fb;
                float band = fbHp_.process(v);
                band = fbLp_.process(band);
                const float shaped = adaaTanh(band);
                const double sh2 = static_cast<double>(shaped) * shaped;
                if (sh2 > fbRms_)
                    fbRms_ += kFbAttack_ * (sh2 - fbRms_);
                else
                    fbRms_ += kFbRelease_ * (sh2 - fbRms_);
                if ((fbCtr & 15u) == 0)
                {
                    const double rms = std::sqrt(std::max(fbRms_, 0.0));
                    const double thr = 0.1995262315; // -14 dBFS
                    double targetLim = 1.0;
                    if (rms > thr && fbGain > 1.0e-6f)
                        targetLim = std::min(1.0, (0.92 * thr) / (fbGain * rms));
                    fbLimTarget_ = targetLim;
                }
                if (fbLimTarget_ < fbLim_)
                    fbLim_ += kFbAttack_ * (fbLimTarget_ - fbLim_);
                else
                    fbLim_ += kFbRelease_ * (fbLimTarget_ - fbLim_);
                fbLim_ = std::clamp(fbLim_, 0.0, 1.0);
                fbBuf_[fbWr_] = shaped;
                fbWr_ = (fbWr_ + 1) & 4095;
                midOut = v;
            }

            // Stereo field: HPF 400 -> 5x Schroeder allpass (unity magnitude).
            float side = midOut;
            for (int b = 0; b < 3; ++b)
                side = sideHp_[b].process(side);
            for (int k = 0; k < 5; ++k)
            {
                int rd = apWr_[k] - apDelay_[k];
                if (rd < 0)
                    rd += 8192;
                const float gk = apG_[k];
                const float y = -gk * side + apBuf_[k][rd];
                apBuf_[k][apWr_[k]] = side + gk * y;
                apWr_[k] = (apWr_[k] + 1) & 8191;
                side = y;
            }
            side *= sideGain;
            // Mid anchor: LR4+LR4 Side highpass at ADV_SUB_ANCHOR_HZ.
            for (int b = 0; b < 4; ++b)
                side = anchorHp_[b].process(side);

            L[i] = midOut + side;
            R[i] = midOut - side;
            ++fbCtr;
        }
        fbCtr_ = fbCtr;
        modeS1_[0] = ms1a; modeS2_[0] = ms2a;
        modeS1_[1] = ms1b; modeS2_[1] = ms2b;
    }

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
        void setLowpass(double sr, double f, double q) noexcept
        {
            const double w0 = 6.2831853071795864769 * f / sr;
            const double c = std::cos(w0), s = std::sin(w0);
            const double alpha = s / (2.0 * q);
            const double a0 = 1.0 + alpha;
            b0 = static_cast<float>((1.0 - c) * 0.5 / a0);
            b1 = static_cast<float>((1.0 - c) / a0);
            b2 = static_cast<float>((1.0 - c) * 0.5 / a0);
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

    inline float adaaTanh(float xn) noexcept
    {
        xn = std::clamp(xn, -16.0f, 16.0f);
        const float f = fastmath::logCosh(xn);
        const float dx = xn - fbPrevX_;
        float y;
        if (std::fabs(dx) > 1.0e-5f)
        {
            const simd::f32x4 vd = simd::set1(dx);
            simd::f32x4 r = simd::rcp(vd);
            r = simd::mul(r, simd::sub(simd::set1(2.0f), simd::mul(vd, r)));
            y = (f - fbPrevF_) * simd::cvtss(r);
        }
        else
            y = std::tanh(0.5f * (xn + fbPrevX_));
        fbPrevX_ = xn;
        fbPrevF_ = f;
        return y;
    }

    void setVoicingTilt(int v) noexcept
    {
        // 2A2-calibrated formant tilt: low-mid body, narrow 300-330 Hz dip,
        // open upper wood; no boom boost and no high-frequency blanket.
        if (v == 0)
        {
            tiltCount_ = 6;
            tilt_[0].setPeaking(sr_, 170.0, 1.5, 0.8);
            tilt_[1].setPeaking(sr_, 220.0, 1.2, 1.0);
            tilt_[2].setPeaking(sr_, 330.0, -2.0, 1.3);
            tilt_[3].setPeaking(sr_, 440.0, 1.8, 1.0);
            tilt_[4].setPeaking(sr_, 1500.0, 0.5, 0.8);
            tilt_[5].setPeaking(sr_, 3600.0, 2.2, 0.7);
        }
        else if (v == 1)
        {
            tiltCount_ = 4;
            tilt_[0].setPeaking(sr_, 150.0, 1.0, 0.8);
            tilt_[1].setPeaking(sr_, 300.0, -2.0, 1.2);
            tilt_[2].setPeaking(sr_, 1600.0, 5.5, 0.9);
            tilt_[3].setPeaking(sr_, 4400.0, -1.0, 0.8);
        }
        else
        {
            tiltCount_ = 5;
            tilt_[0].setPeaking(sr_, 170.0, 0.5, 0.8);
            tilt_[1].setPeaking(sr_, 300.0, -2.0, 1.2);
            tilt_[2].setPeaking(sr_, 900.0, 2.5, 0.8);
            tilt_[3].setPeaking(sr_, 2400.0, 5.0, 0.75);
            tilt_[4].setPeaking(sr_, 4500.0, 1.5, 0.8);
        }
    }

    // 8 soft wood modes per voicing (Path B tables).
    static constexpr float kLowFreq_[3][8] = {
        {82.0f, 112.0f, 148.0f, 196.0f, 250.0f, 310.0f, 372.0f, 440.0f},
        {82.0f, 98.0f, 132.0f, 172.0f, 222.0f, 282.0f, 352.0f, 430.0f},
        {96.0f, 144.0f, 192.0f, 240.0f, 288.0f, 336.0f, 390.0f, 450.0f}};
    static constexpr float kLowQ_[3][8] = {
        {3.0f, 2.9f, 2.6f, 2.4f, 2.2f, 2.0f, 1.9f, 1.8f},
        {3.1f, 2.9f, 2.6f, 2.4f, 2.2f, 2.0f, 1.9f, 1.8f},
        {3.0f, 2.8f, 2.6f, 2.4f, 2.2f, 2.0f, 1.9f, 1.8f}};
    static constexpr float kLowAmp_[3][8] = {
        {0.95f, 0.90f, 0.78f, 0.68f, 0.60f, 0.52f, 0.45f, 0.40f},
        {1.00f, 0.92f, 0.80f, 0.70f, 0.60f, 0.52f, 0.44f, 0.38f},
        {1.00f, 0.88f, 0.78f, 0.66f, 0.58f, 0.50f, 0.44f, 0.40f}};

    double sr_ = 48000.0;
    float kHp55_ = 0.0f;
    int kFbDelay_ = 264;
    double kFbAttack_ = 0.0, kFbRelease_ = 0.0;
    int voicing_ = 0;
    int lastVoicing_ = -1;
    double lastAnchor_ = -1.0;

    simd::f32x4 modeS1_[2];
    simd::f32x4 modeS2_[2];
    float modeB1_[2][4] = {};
    float modeB2_[2][4] = {};
    float modeB3_[2][4] = {};
    float modeCw_[2][4] = {};
    int lastModeVoicing_ = -1;
    float lastSizeK_ = -1.0f, lastDamping_ = -1.0f, lastFhole_ = -1.0f, lastLowGain_ = -1.0f;
    Biquad tilt_[6];
    int tiltCount_ = 3;
    Biquad sideHp_[3];
    Biquad anchorHp_[4];
    Biquad fbHp_, fbLp_;
    float hp55Low_ = 0.0f;

    float fbPrevX_ = 0.0f, fbPrevF_ = 0.0f;
    double fbRms_ = 0.0, fbLim_ = 1.0, fbLimTarget_ = 1.0;
    float fbBuf_[4096];
    int fbWr_ = 0;
    std::uint32_t fbCtr_ = 0;

    float apBuf_[5][8192];
    int apWr_[5];
    int apDelay_[5] = {254, 466, 725, 1118, 1618};
    float apG_[5] = {0.62f, 0.62f, 0.62f, 0.62f, 0.62f};
};

} // namespace vespera
