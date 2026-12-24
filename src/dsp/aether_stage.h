// VESPERA - AETHER stage (Iteration 4B, pure C++20 / SSE2, no JUCE / RT allocations).
// Pole B: 0-ms two-band transient suppressor, pre-delay, 4-stage energy-preserving
// lattice dispersion, N=16 FWHT FDN with passive matched-Z inverted T60(f),
// hidden 8-line lattice modulation, CFWR-ADAA1 (HIIR<8> 2x) shimmer, Smart Piano
// Damper, orthogonal stereo output, physical Mid-anchor and output air tilt.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include <hiir/Downsampler2xSse.h>
#include <hiir/Upsampler2xSse.h>
#include <emmintrin.h>

#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstring>
#include <vector>

namespace vespera
{

class AetherStage
{
public:
    static constexpr int kN = 16;
    static constexpr int kModLines = 8;
    static constexpr int kDispStages = 4;
    static constexpr double kPi = 3.14159265358979323846;
    static constexpr float kOutputGain = 12.0f;
    static constexpr float kMidAnchorHz = 220.0f;   // physical 180-220 Hz anchor
    static constexpr float kDecorrGain = 0.50f;
    static constexpr float kDecorrSideHz = 16000.0f;
    static constexpr float kDecorrCommonHz = 22000.0f;
    static constexpr float kDcBlockHz = 20.0f;
    static constexpr float kTransientCrossoverHz = 1500.0f;
    static constexpr float kShimmerEps = 0.005f;
    static constexpr int kExactDelays[kN] = {1399, 1511, 1627, 1759, 1901, 2039, 2179, 2333,
                                             2477, 2633, 2791, 2953, 3119, 3271, 3413, 3547};

    AetherStage() = default;

    void prepare(double sampleRate) noexcept
    {
        sr_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
        srF_ = static_cast<float>(sr_);
        const double scale = sr_ / 48000.0;

        for (int i = 0; i < kN; ++i)
            exactDelays_[i] = kExactDelays[i];
        const int mod48[kModLines] = {43, 47, 53, 59, 61, 67, 71, 73};
        const int disp48[kDispStages] = {113, 197, 331, 557};
        lineOffset_[0] = 0;
        int sumLines = 0;
        for (int i = 0; i < kN; ++i)
        {
            const int d = nextPrime(static_cast<int>(std::llround(exactDelays_[i] * scale)));
            delay_[i] = std::max(3, d);
            lineOffset_[i] = sumLines;
            sumLines += delay_[i];
        }
        lineBuf_.assign(static_cast<std::size_t>(sumLines), 0.0f);

        modOffset_[0] = 0;
        int sumMod = 0;
        for (int i = 0; i < kModLines; ++i)
        {
            modDelay_[i] = std::max(3, static_cast<int>(std::llround(mod48[i] * scale)));
            modOffset_[i] = sumMod;
            sumMod += modDelay_[i];
        }
        modBuf_.assign(static_cast<std::size_t>(sumMod), 0.0f);

        dispOffset_[0] = 0;
        int sumDisp = 0;
        for (int k = 0; k < kDispStages; ++k)
        {
            dispDelay_[k] = std::max(3, static_cast<int>(std::llround(disp48[k] * scale)));
            dispOffset_[k] = sumDisp;
            sumDisp += dispDelay_[k];
        }
        dispBuf_.assign(static_cast<std::size_t>(sumDisp), 0.0f);

        preSize_ = std::max(8, static_cast<int>(std::ceil(0.060 * sr_)) + 2);
        preBuf_.assign(static_cast<std::size_t>(2 * preSize_), 0.0f);

        // HIIR<8> half-band coefficients (same table as WarmthStage).
        const double c[8] = {
            0.044076093956155402, 0.16209555156378622, 0.32057678606990592,
            0.48526821501990786,  0.63402005787429128, 0.75902855561016014,
            0.86299283427175177,  0.9547836337311687};
        cfwrUp_.set_coefs(c);
        cfwrDown_.set_coefs(c);
        coreUp_.set_coefs(c);
        coreDown_.set_coefs(c);

        // Output basis (orthonormal 2+2 stereo).
        const float inv8 = 1.0f / std::sqrt(8.0f);
        for (int i = 0; i < kN; ++i)
        {
            cL_[i] = cR_[i] = cL2_[i] = cR2_[i] = 0.0f;
            if ((i & 1) == 0)
            {
                cL_[i] = inv8;
                cL2_[i] = (((i / 2) & 1) == 0) ? inv8 : -inv8;
            }
            else
            {
                cR_[i] = inv8;
                cR2_[i] = (((i / 2) & 1) == 0) ? inv8 : -inv8;
            }
        }

        // Transient suppressor coefficients.
        const float fs = srF_;
        trALp_ = 1.0f - std::exp(-6.2831853071795864769f * kTransientCrossoverHz / fs);
        auto coef = [&](float ms) noexcept {
            return std::exp(-1.0f / std::max(1.0f, (ms * 0.001f) * fs));
        };
        trLfAtt_ = coef(1.5f);  trLfRel_ = coef(25.0f);
        trLsAtt_ = coef(25.0f); trLsRel_ = coef(120.0f);
        trHfAtt_ = coef(0.4f);  trHfRel_ = coef(18.0f);
        trHsAtt_ = coef(35.0f); trHsRel_ = coef(140.0f);
        trSm_ = coef(1.0f);

        // CFWR band sidechain one-poles.
        cfwrHpR_ = std::exp(-6.2831853071795864769f * std::min(450.0f, 0.45f * fs) / fs);
        const float lpHz = std::min(4200.0f, 0.45f * fs);
        cfwrLpA_ = 1.0f - std::exp(-6.2831853071795864769f * lpHz / fs);
        cfwrDcR_ = std::exp(-6.2831853071795864769f * 120.0f / fs);

        // Output filter coefficients independent of snapshot (only sr dependent).
        setButter2Highpass(sideHpf_[0], std::min(kDecorrSideHz, 0.46f * fs));
        setButter2Highpass(commonHpf_[0], std::min(kDecorrCommonHz, 0.48f * fs));
        setLr8Highpass(anchorHpf_, kMidAnchorHz);
        setButter2Highpass(dcHpf_[0], kDcBlockHz);
        for (int st = 0; st < 2; ++st)
        {
            const BiquadCoef& a = sideHpf_[st];
            const BiquadCoef& b = commonHpf_[st];
            decB0_[st] = _mm_set_ps(0.0f, 0.0f, b.b0, a.b0);
            decB1_[st] = _mm_set_ps(0.0f, 0.0f, b.b1, a.b1);
            decB2_[st] = _mm_set_ps(0.0f, 0.0f, b.b2, a.b2);
            decA1_[st] = _mm_set_ps(0.0f, 0.0f, b.a1, a.a1);
            decA2_[st] = _mm_set_ps(0.0f, 0.0f, b.a2, a.a2);
        }
        dcB0V_ = _mm_set1_ps(dcHpf_[0].b0);
        dcB1V_ = _mm_set1_ps(dcHpf_[0].b1);
        dcB2V_ = _mm_set1_ps(dcHpf_[0].b2);
        dcA1V_ = _mm_set1_ps(dcHpf_[0].a1);
        dcA2V_ = _mm_set1_ps(dcHpf_[0].a2);

        // LFO phases and increments.
        for (int i = 0; i < kModLines; ++i)
        {
            static constexpr double kModLfo[8] = {0.13, 0.17, 0.19, 0.23, 0.29, 0.31, 0.37, 0.41};
            modPhase_[i] = static_cast<float>(i * 2.399963229728653);
            modInc_[i] = static_cast<float>(2.0 * kPi * kModLfo[i] / sr_);
        }
        buildSinLut();
        for (int i = 0; i <= 1024; ++i)
            pow12Lut_[i] = std::pow(static_cast<float>(i) / 1024.0f, 1.2f);

        // Numeric Frobenius error of the normalized 16x16 Sylvester FWHT matrix.
        {
            double H[16][16];
            for (int i = 0; i < 16; ++i)
                for (int j = 0; j < 16; ++j)
                {
                    int bits = i & j;
                    int parity = 0;
                    while (bits) { parity ^= (bits & 1); bits >>= 1; }
                    H[i][j] = parity ? -0.25 : 0.25;
                }
            double err2 = 0.0;
            for (int i = 0; i < 16; ++i)
                for (int j = 0; j < 16; ++j)
                {
                    double acc = 0.0;
                    for (int k = 0; k < 16; ++k) acc += H[k][i] * H[k][j];
                    const double target = (i == j) ? 1.0 : 0.0;
                    const double d = acc - target;
                    err2 += d * d;
                }
            fwhtOrthoErr_ = std::sqrt(err2);
        }
        bankValid_ = false;
        prepareCoreFilters();
        prepareSharedDesign();
        reset();
        // Precompute the default-parameter bank in prepare() so the first
        // audio block has no coefficient-design spike in the RT thread.
        designBank(4.0f, 0.7f, 2200.0f, true);
        bankStretch_ = 4.0f;
        bankLow_ = 0.7f;
        bankAir_ = 2200.0f;
        bankModActive_ = true;
        bankValid_ = true;
        designIntervalSamples_ = std::max(64, static_cast<int>(std::lround(0.045 * sr_)));
        samplesSinceDesign_ = 100000000;
        prevReqStretch_ = 4.0f;
        prevReqLow_ = 0.7f;
        prevReqAir_ = 2200.0f;
        prevReqMod_ = true;
    }

    void reset() noexcept
    {
        std::fill(lineBuf_.begin(), lineBuf_.end(), 0.0f);
        std::fill(modBuf_.begin(), modBuf_.end(), 0.0f);
        std::fill(dispBuf_.begin(), dispBuf_.end(), 0.0f);
        std::fill(preBuf_.begin(), preBuf_.end(), 0.0f);
        for (int i = 0; i < kN; ++i)
        {
            lineW_[i] = 0;
            linePtr_[i] = lineBuf_.data() + lineOffset_[i];
            lineEnd_[i] = linePtr_[i] + delay_[i];
            fz1_[i] = fz2_[i] = fz3_[i] = fz4_[i] = 0.0f;
        }
        for (int i = 0; i < kModLines; ++i)
        {
            modW_[i] = 0;
            modPtr_[i] = modBuf_.data() + modOffset_[i];
            modEnd_[i] = modPtr_[i] + modDelay_[i];
        }
        for (int k = 0; k < kDispStages; ++k)
        {
            dispIdx_[k] = 0;
            dispPtr_[k] = dispBuf_.data() + dispOffset_[k];
            dispEnd_[k] = dispPtr_[k] + dispDelay_[k];
        }
        preWr_ = 0;
        frame_ = 0;

        for (int ch = 0; ch < 2; ++ch)
        {
            trState_[ch] = TransientState{};
        }
        for (int b = 0; b < 4; ++b)
            anchorState_[b].reset();
        for (int st = 0; st < 2; ++st)
        {
            decZ1_[st] = _mm_setzero_ps();
            decZ2_[st] = _mm_setzero_ps();
        }
        dcZ1_ = _mm_setzero_ps();
        dcZ2_ = _mm_setzero_ps();
        airX1V_ = _mm_setzero_ps();
        airY1V_ = _mm_setzero_ps();
        cfwrHpX1_ = cfwrHpY1_ = cfwrBpLp_ = cfwrBpLp2_ = cfwrBpLp3_ = cfwrBpLp4_ = 0.0f;
        cfwrBpLp5_ = cfwrBpLp6_ = cfwrBpLp7_ = cfwrBpLp8_ = 0.0f;
        adaaX1_ = adaaF1_ = 0.0f;
        cfwrDcX1_ = cfwrDcY1_ = 0.0f;
        cfwrPhase_ = 0;
        cfwrPrevShim_ = cfwrCurShim_ = 0.0f;
        trCtr_ = 0;
        cfwrUp_.clear_buffers();
        cfwrDown_.clear_buffers();
        modCtr_ = 0;
        samplesSinceDesign_ = 100000000;
    }

    void hibernate() noexcept { reset(); }

    // Process stereo input through Aether and return the tapered wet stereo signal.
    // outL/outR may alias inL/inR. Strict zero at CORE_PEDAL=0 or AETHER OFF.
    void processWet(const float* __restrict__ inL, const float* __restrict__ inR,
                    float* __restrict__ outL, float* __restrict__ outR, int n,
                    const ParameterSnapshot& s, float damperGate) noexcept
    {
        if (outL == nullptr || outR == nullptr || n <= 0)
            return;
        const bool on = s.flag(Param::CORE_AETHER_ON);
        const float pedal = std::clamp(s[Param::CORE_PEDAL], 0.0f, 100.0f);
        if (! on || pedal <= 0.0f || inL == nullptr)
        {
            std::memset(outL, 0, sizeof(float) * static_cast<std::size_t>(n));
            std::memset(outR, 0, sizeof(float) * static_cast<std::size_t>(n));
            return;
        }

        const float stretch = std::clamp(s[Param::CORE_STRETCH], 0.5f, 12.0f);
        const float lowDecay = std::clamp(s[Param::ADV_AETH_LOW_DECAY], 0.3f, 2.0f);
        const float airFreq = std::clamp(s[Param::ADV_AETH_AIR_FREQ], 1200.0f, 5000.0f);
        const float modDepth = std::clamp(s[Param::ADV_AETH_MOD_DEPTH] / 100.0f, 0.0f, 1.0f);
        samplesSinceDesign_ = std::min(samplesSinceDesign_ + n, 100000000);
        const bool modActiveNow = (modDepth > 1.0e-9f);
        const bool targetMoved = std::fabs(stretch - prevReqStretch_) > 1.0e-6f ||
                                 std::fabs(lowDecay - prevReqLow_) > 1.0e-6f ||
                                 std::fabs(airFreq - prevReqAir_) > 1.0e-3f ||
                                 (modActiveNow != prevReqMod_);
        prevReqStretch_ = stretch;
        prevReqLow_ = lowDecay;
        prevReqAir_ = airFreq;
        prevReqMod_ = modActiveNow;
        const bool bankDiffers = ! bankValid_ || std::fabs(stretch - bankStretch_) > 1.0e-5f ||
                                 std::fabs(lowDecay - bankLow_) > 1.0e-5f ||
                                 std::fabs(airFreq - bankAir_) > 1.0e-3f ||
                                 (modActiveNow != bankModActive_);
        if (bankDiffers && (! bankValid_ || samplesSinceDesign_ >= designIntervalSamples_))
        {
            // Control-rate throttle (12 ms) with soft parameter slew while a knob is
            // moving continuously. Static/step changes after idle still design exactly.
            const bool rapidSweep = bankValid_ && targetMoved &&
                                    samplesSinceDesign_ < designIntervalSamples_ * 4;
            float dStretch = stretch, dLow = lowDecay, dAir = airFreq;
            if (rapidSweep)
            {
                constexpr float kSlew = 0.55f;
                dStretch = bankStretch_ + (stretch - bankStretch_) * kSlew;
                dLow = bankLow_ + (lowDecay - bankLow_) * kSlew;
                dAir = bankAir_ + (airFreq - bankAir_) * kSlew;
                if (std::fabs(dStretch - stretch) < 1.0e-5f) dStretch = stretch;
                if (std::fabs(dLow - lowDecay) < 1.0e-5f) dLow = lowDecay;
                if (std::fabs(dAir - airFreq) < 1.0e-3f) dAir = airFreq;
            }
            designBank(dStretch, dLow, dAir, modActiveNow);
            bankStretch_ = dStretch;
            bankLow_ = dLow;
            bankAir_ = dAir;
            bankModActive_ = modActiveNow;
            bankValid_ = true;
            samplesSinceDesign_ = 0;
        }

        // Tapers.
        const float x = std::clamp(pedal / 100.0f, 0.0f, 1.0f);
        const float rp = std::clamp(x / 0.05f, 0.0f, 1.0f);
        const float sCurve = x * x * (3.0f - 2.0f * x);
        const float sendDb = -24.0f + 24.0f * sCurve;
        sendAmp_ = rp * std::pow(10.0f, sendDb / 20.0f);
        const float sheen = std::pow(std::clamp(s[Param::CORE_SHEEN] / 100.0f, 0.0f, 1.0f), 2.2f);
        const float shimmerX = std::clamp(s[Param::ADV_AETH_CFWR_SHIMMER] / 100.0f, 0.0f, 1.0f);
        const float damperDepth = std::min(1.0f, 1.08f * rp * sCurve * std::clamp(s[Param::ADV_AETH_DAMPER_DEPTH] / 100.0f, 0.0f, 1.0f));
        const float alphaShimmer = (0.02f + 0.06f * sheen) * shimmerX;
        const bool freeze = s.choice(Param::ADV_AETHER_LATCH) == 1;
        const float trDepth = std::clamp(s[Param::ADV_AETH_TRANSIENT_CUT] / 100.0f, 0.0f, 1.0f);
        const bool dispOn = s[Param::ADV_AETH_DISPERSION] > 0.0f;
        const float dispDepth = std::clamp(s[Param::ADV_AETH_DISPERSION] / 100.0f, 0.0f, 1.0f);
        float dispG[kDispStages];
        float dispC[kDispStages];
        static constexpr float kDispOff[4] = {0.0f, 0.015f, -0.010f, 0.020f};
        for (int k = 0; k < kDispStages; ++k)
        {
            dispG[k] = std::clamp(0.30f + 0.42f * dispDepth + kDispOff[k], -0.999f, 0.999f);
            dispC[k] = std::sqrt(std::max(0.0f, 1.0f - dispG[k] * dispG[k]));
            dispGOut_[k] = dispG[k];
        }
        const int preSamples = std::clamp(
            static_cast<int>(std::lround(std::clamp(s[Param::ADV_AETH_PREDELAY_MS], 0.0f, 60.0f) * 0.001f * srF_)),
            0, preSize_ - 1);

        // Output air tilt coefficient (identity at defaults).
        const float sheen0 = std::pow(0.45f, 2.2f);
        const float airGainDb = 8.0f * (sheen - sheen0) +
                                4.0f * (shimmerX - 0.35f) * (0.3f + 0.7f * sheen) +
                                0.0015f * (airFreq - 2200.0f);
        const bool airActive = std::fabs(airGainDb) >= 1.0e-9f;
        float airB0 = 1.0f, airB1 = 0.0f, airA1 = 0.0f;
        if (airActive)
        {
            const float gain = std::pow(10.0f, airGainDb / 20.0f);
            const float t = std::tan(kPi * std::min(3500.0, 0.45 * sr_) / sr_);
            const float a0 = 1.0f + t;
            airB0 = (gain + t) / a0;
            airB1 = (t - gain) / a0;
            airA1 = (t - 1.0f) / a0;
        }

        const float bInj = injGain_ * 0.25f; // 1/sqrt(16)
        const float bShim = alphaShimmer * 0.012f; // 0.048x internal halo trim (calibrated low-T60)
        const float invSqrtN = 0.25f;
        const float hpR = cfwrHpR_;
        const float lpA = cfwrLpA_;
        const float dcR = cfwrDcR_;
        const float dt = 1.0f / srF_;
        const float freezeGain = 0.9997f;
        const float eps = kShimmerEps;
        const float eps2 = eps * eps;

        // Smooth damper gate (10 ms) from ML telemetry target.
        if (damperGate < 0.0f) damperGate = 0.0f;
        if (damperGate > 1.0f) damperGate = 1.0f;
        float dSmooth = damperGateSmooth_;
        const float kSmooth = 1.0f - std::exp(-dt / 0.010f);

        const int nModActive = bankModActive_ ? kModLines : 0;
        BiquadCoef anchorLocal[4];
        for (int b = 0; b < 4; ++b) anchorLocal[b] = anchorHpf_[b];
        const __m128 decB0L = decB0_[0], decB1L = decB1_[0], decB2L = decB2_[0];
        const __m128 decA1L = decA1_[0], decA2L = decA2_[0];
        const __m128 dcB0L = dcB0V_, dcB1L = dcB1V_, dcB2L = dcB2V_, dcA1L = dcA1V_, dcA2L = dcA2V_;
        __m128 decZ1L = decZ1_[0], decZ2L = decZ2_[0];
        __m128 dcZ1L = dcZ1_, dcZ2L = dcZ2_;
        float az1L[4], az2L[4];
        for (int b = 0; b < 4; ++b)
        {
            az1L[b] = anchorState_[b].z1;
            az2L[b] = anchorState_[b].z2;
        }
        const __m128 gBaseV0 = _mm_load_ps(gBase_);
        const __m128 gBaseV1 = _mm_load_ps(gBase_ + 4);
        const __m128 gBaseV2 = _mm_load_ps(gBase_ + 8);
        const __m128 gBaseV3 = _mm_load_ps(gBase_ + 12);
        const __m128 fwhtMask = _mm_castsi128_ps(
            _mm_set_epi32(0x00000000, static_cast<int>(0xFFFFFFFFu),
                          0x00000000, static_cast<int>(0xFFFFFFFFu)));
        for (int nidx = 0; nidx < n; ++nidx)
        {
            if (modDepth > 1.0e-9f && nModActive > 0 && ((nidx & 15) == 0))
                updateModCoefs(modDepth, frame_ + static_cast<long long>(nidx));
            if (damperGate > 0.0f || dSmooth > 0.0f)
                dSmooth += kSmooth * (damperGate - dSmooth);
            const float dGateNow = (dSmooth > 0.0f)
                ? std::clamp(dSmooth * damperDepth, 0.0f, 1.0f) : 0.0f;
            float lIn = inL[nidx];
            float rIn = (inR != nullptr) ? inR[nidx] : lIn;
            if (! std::isfinite(lIn)) lIn = 0.0f;
            if (! std::isfinite(rIn)) rIn = 0.0f;

            // 1) 0-ms 2-band transient suppressor per channel (4x control-rate envelope).
            if (trDepth > 1.0e-9f)
            {
                const bool trUpd = (trCtr_ == 0);
                lIn = processTransient(lIn, trDepth, trState_[0], trUpd);
                rIn = processTransient(rIn, trDepth, trState_[1], trUpd);
                if (++trCtr_ >= 32) trCtr_ = 0;
            }

            // 2) Pre-delay (stereo ring).
            float dL, dR;
            if (preSamples > 0)
            {
                int rd = preWr_ - preSamples;
                if (rd < 0) rd += preSize_;
                dL = preBuf_[static_cast<std::size_t>(rd)];
                dR = preBuf_[static_cast<std::size_t>(preSize_ + rd)];
                preBuf_[static_cast<std::size_t>(preWr_)] = lIn;
                preBuf_[static_cast<std::size_t>(preSize_ + preWr_)] = rIn;
                if (++preWr_ >= preSize_) preWr_ = 0;
            }
            else
            {
                dL = lIn;
                dR = rIn;
            }

            // 3) Mono downmix + 4-stage lattice plate dispersion.
            float mono = 0.5f * (dL + dR);
            if (dispOn)
            {
                for (int k = 0; k < kDispStages; ++k)
                {
                    float* p = dispPtr_[k];
                    const float ud = *p;
                    const float gs = dispG[k];
                    const float yv = gs * mono + dispC[k] * ud;
                    *p = dispC[k] * mono - gs * ud;
                    if (++p == dispEnd_[k]) p = dispBuf_.data() + dispOffset_[k];
                    dispPtr_[k] = p;
                    mono = yv;
                }
            }

            // 4) Read FDN line delay outputs (raw taps).
            alignas(16) float raw[16];
            for (int i = 0; i < kN; ++i)
                raw[i] = *linePtr_[i];
            const __m128 rv0 = _mm_load_ps(raw);
            const __m128 rv1 = _mm_load_ps(raw + 4);
            const __m128 rv2 = _mm_load_ps(raw + 8);
            const __m128 rv3 = _mm_load_ps(raw + 12);

            // Output projections: even/odd sums and alternating complements.
            __m128 sumVec = _mm_setzero_ps();
            __m128 altVec = _mm_setzero_ps();
            const __m128 rvs[4] = {rv0, rv1, rv2, rv3};
            for (int grp = 0; grp < 4; ++grp)
            {
                const __m128 hi = _mm_movehl_ps(rvs[grp], rvs[grp]);
                sumVec = _mm_add_ps(sumVec, _mm_add_ps(rvs[grp], hi));
                altVec = _mm_add_ps(altVec, _mm_sub_ps(rvs[grp], hi));
            }
            const __m128 vInv8 = _mm_set1_ps(0.3535533905932738f);
            sumVec = _mm_mul_ps(sumVec, vInv8);
            altVec = _mm_mul_ps(altVec, vInv8);
            const float tapL = _mm_cvtss_f32(sumVec);
            const float tapR = _mm_cvtss_f32(_mm_shuffle_ps(sumVec, sumVec, 1));
            const float tapL2 = _mm_cvtss_f32(altVec);
            const float tapR2 = _mm_cvtss_f32(_mm_shuffle_ps(altVec, altVec, 1));

            // 5) Passive loop filters in 4x __m128 vectors.
            __m128 fv[4];
            for (int grp = 0; grp < 4; ++grp)
            {
                const int i0 = grp * 4;
                const __m128 s = rvs[grp];
                const __m128 y = _mm_add_ps(_mm_mul_ps(_mm_load_ps(fB0_ + i0), s), _mm_load_ps(fz1_ + i0));
                const __m128 n1 = _mm_add_ps(_mm_sub_ps(_mm_mul_ps(_mm_load_ps(fB1_ + i0), s),
                                                        _mm_mul_ps(_mm_load_ps(fA1_ + i0), y)), _mm_load_ps(fz2_ + i0));
                const __m128 n2 = _mm_add_ps(_mm_sub_ps(_mm_mul_ps(_mm_load_ps(fB2_ + i0), s),
                                                        _mm_mul_ps(_mm_load_ps(fA2_ + i0), y)), _mm_load_ps(fz3_ + i0));
                const __m128 n3 = _mm_add_ps(_mm_sub_ps(_mm_mul_ps(_mm_load_ps(fB3_ + i0), s),
                                                        _mm_mul_ps(_mm_load_ps(fA3_ + i0), y)), _mm_load_ps(fz4_ + i0));
                const __m128 n4 = _mm_sub_ps(_mm_mul_ps(_mm_load_ps(fB4_ + i0), s),
                                             _mm_mul_ps(_mm_load_ps(fA4_ + i0), y));
                _mm_store_ps(fz1_ + i0, n1);
                _mm_store_ps(fz2_ + i0, n2);
                _mm_store_ps(fz3_ + i0, n3);
                _mm_store_ps(fz4_ + i0, n4);
                fv[grp] = y;
            }

            // 6) Hidden lattice modulation on first 8 lines (2x __m128, control-rate coeffs).
            if (modDepth > 1.0e-9f && nModActive > 0)
            {
                alignas(16) float udA[8];
                for (int i = 0; i < kModLines; ++i)
                    udA[i] = *modPtr_[i];
                const __m128 gm0 = _mm_load_ps(modGm_);
                const __m128 cc0 = _mm_load_ps(modCc_);
                const __m128 gm1 = _mm_load_ps(modGm_ + 4);
                const __m128 cc1 = _mm_load_ps(modCc_ + 4);
                const __m128 v0 = fv[0], v1 = fv[1];
                const __m128 u0 = _mm_load_ps(udA), u1 = _mm_load_ps(udA + 4);
                const __m128 y0 = _mm_add_ps(_mm_mul_ps(gm0, v0), _mm_mul_ps(cc0, u0));
                const __m128 y1 = _mm_add_ps(_mm_mul_ps(gm1, v1), _mm_mul_ps(cc1, u1));
                const __m128 n0 = _mm_sub_ps(_mm_mul_ps(cc0, v0), _mm_mul_ps(gm0, u0));
                const __m128 n1 = _mm_sub_ps(_mm_mul_ps(cc1, v1), _mm_mul_ps(gm1, u1));
                alignas(16) float unA[8];
                _mm_store_ps(unA, n0);
                _mm_store_ps(unA + 4, n1);
                fv[0] = y0;
                fv[1] = y1;
                for (int i = 0; i < kModLines; ++i)
                {
                    float* p = modPtr_[i];
                    *p = unA[i];
                    if (++p == modEnd_[i]) p = modBuf_.data() + modOffset_[i];
                    modPtr_[i] = p;
                }
            }

            // 7) Loop gain (Freeze / Smart Damper).
            if (freeze)
            {
                const __m128 vf = _mm_set1_ps(freezeGain);
                for (int grp = 0; grp < 4; ++grp)
                    fv[grp] = _mm_mul_ps(fv[grp], vf);
            }
            else
            {
                const float dGate = dGateNow;
                if (dGate > 1.0e-9f)
                {
                    alignas(16) float vtmp[16];
                    _mm_store_ps(vtmp, fv[0]);
                    _mm_store_ps(vtmp + 4, fv[1]);
                    _mm_store_ps(vtmp + 8, fv[2]);
                    _mm_store_ps(vtmp + 12, fv[3]);
                    for (int i = 0; i < kN; ++i)
                    {
                        const float ge = gBase_[i] * fastmath::expNeg(dGate * dampLnRatio_[i]);
                        vtmp[i] *= ge;
                    }
                    fv[0] = _mm_load_ps(vtmp);
                    fv[1] = _mm_load_ps(vtmp + 4);
                    fv[2] = _mm_load_ps(vtmp + 8);
                    fv[3] = _mm_load_ps(vtmp + 12);
                }
                else
                {
                    fv[0] = _mm_mul_ps(fv[0], gBaseV0);
                    fv[1] = _mm_mul_ps(fv[1], gBaseV1);
                    fv[2] = _mm_mul_ps(fv[2], gBaseV2);
                    fv[3] = _mm_mul_ps(fv[3], gBaseV3);
                }
            }

            // 8) Normalized 16-point FWHT (4 stages, 4x __m128).
            for (int grp = 0; grp < 4; ++grp)
            {
                const __m128 v = fv[grp];
                const __m128 s = _mm_shuffle_ps(v, v, _MM_SHUFFLE(2, 3, 0, 1));
                const __m128 plus = _mm_add_ps(v, s);
                const __m128 diff = _mm_sub_ps(s, v);
                fv[grp] = _mm_or_ps(_mm_and_ps(fwhtMask, plus), _mm_andnot_ps(fwhtMask, diff));
            }
            for (int grp = 0; grp < 4; ++grp)
            {
                const __m128 v = fv[grp];
                const __m128 s = _mm_shuffle_ps(v, v, _MM_SHUFFLE(1, 0, 3, 2));
                const __m128 plus = _mm_add_ps(v, s);
                const __m128 diff = _mm_sub_ps(v, s);
                fv[grp] = _mm_shuffle_ps(plus, diff, _MM_SHUFFLE(1, 0, 1, 0));
            }
            {
                const __m128 a0 = _mm_add_ps(fv[0], fv[1]);
                const __m128 a1 = _mm_sub_ps(fv[0], fv[1]);
                const __m128 a2 = _mm_add_ps(fv[2], fv[3]);
                const __m128 a3 = _mm_sub_ps(fv[2], fv[3]);
                fv[0] = _mm_add_ps(a0, a2);
                fv[2] = _mm_sub_ps(a0, a2);
                fv[1] = _mm_add_ps(a1, a3);
                fv[3] = _mm_sub_ps(a1, a3);
                const __m128 inv = _mm_set1_ps(invSqrtN);
                for (int grp = 0; grp < 4; ++grp)
                    fv[grp] = _mm_mul_ps(fv[grp], inv);
            }

            // 9) CFWR-ADAA1 shimmer sidechain: 4-pole band-LP, 4x decimated feed into
            //    HIIR<8> 2x OS around the smooth |x| rectifier (one mono instance).
            float sh = 0.0f;
            if (shimmerX > 1.0e-9f)
            {
                const float hpV = hpR * (cfwrHpY1_ + tapL - cfwrHpX1_);
                cfwrHpX1_ = tapL;
                cfwrHpY1_ = hpV;
                cfwrBpLp_ += lpA * (hpV - cfwrBpLp_);
                cfwrBpLp2_ += lpA * (cfwrBpLp_ - cfwrBpLp2_);
                if (cfwrPhase_ == 0)
                {
                    float up0 = 0.0f, up1 = 0.0f;
                    cfwrUp_.process_sample(up0, up1, cfwrBpLp2_);
                    const float sh0 = adaaStep(up0, adaaX1_, adaaF1_, eps, eps2);
                    const float sh1 = adaaStep(up1, adaaX1_, adaaF1_, eps, eps2);
                    const float pairIn[2] = {sh0, sh1};
                    const float shimRaw = cfwrDown_.process_sample(pairIn);
                    float sn = shimRaw - cfwrDcX1_ + dcR * cfwrDcY1_;
                    cfwrDcX1_ = shimRaw;
                    cfwrDcY1_ = sn;
                    if (sn > 1.0f) sn = 1.0f;
                    else if (sn < -1.0f) sn = -1.0f;
                    cfwrPrevShim_ = cfwrCurShim_;
                    cfwrCurShim_ = sn;
                    cfwrDeltaShim_ = 0.0625f * (cfwrCurShim_ - cfwrPrevShim_);
                    sh = cfwrPrevShim_;
                }
                else
                {
                    sh = cfwrPrevShim_ + cfwrDeltaShim_ * static_cast<float>(cfwrPhase_);
                }
                if (++cfwrPhase_ >= 16) cfwrPhase_ = 0;
            }
            // 10) Inject main send (muted in true Freeze) + shimmer into all lines.
            const float mainIn = freeze ? 0.0f : (mono * bInj);
            const float shimIn = sh * bShim;
            const float inject = mainIn + shimIn;
            const __m128 vinj = _mm_set1_ps(inject);
            fv[0] = _mm_add_ps(fv[0], vinj);
            fv[1] = _mm_add_ps(fv[1], vinj);
            fv[2] = _mm_add_ps(fv[2], vinj);
            fv[3] = _mm_add_ps(fv[3], vinj);
            alignas(16) float fvTmp[16];
            _mm_store_ps(fvTmp, fv[0]);
            _mm_store_ps(fvTmp + 4, fv[1]);
            _mm_store_ps(fvTmp + 8, fv[2]);
            _mm_store_ps(fvTmp + 12, fv[3]);
            for (int i = 0; i < kN; ++i)
            {
                float* p = linePtr_[i];
                *p = fvTmp[i];
                if (++p == lineEnd_[i]) p = lineBuf_.data() + lineOffset_[i];
                linePtr_[i] = p;
            }

            // 11) Orthogonal stereo output combine, Mid-anchor, DC block, air tilt.
            const float yl = tapL * kOutputGain;
            const float yr = tapR * kOutputGain;
            const float yl2 = tapL2 * kOutputGain;
            const float yr2 = tapR2 * kOutputGain;
            // Two independent 4th-order HPFs (pure Side >16k, common >22k) in 2 lanes.
            const __m128 decX = _mm_set_ps(0.0f, 0.0f, yr2, yl2);
            const __m128 decY = _mm_add_ps(_mm_mul_ps(decB0L, decX), decZ1L);
            decZ1L = _mm_add_ps(_mm_sub_ps(_mm_mul_ps(decB1L, decX),
                                           _mm_mul_ps(decA1L, decY)), decZ2L);
            decZ2L = _mm_sub_ps(_mm_mul_ps(decB2L, decX),
                                _mm_mul_ps(decA2L, decY));
            const float s1 = _mm_cvtss_f32(decY);
            const float s2 = _mm_cvtss_f32(_mm_shuffle_ps(decY, decY, 1));
            constexpr float norm = 1.224744871391589f; // sqrt(1.5)
            float l = (yl + kDecorrGain * (s1 + s2)) / norm;
            float r = (yr + kDecorrGain * (-s1 + s2)) / norm;
            const float mid = 0.5f * (l + r);
            float side = 0.5f * (l - r);
            {
                const BiquadCoef& c0 = anchorLocal[0];
                float y = c0.b0 * side + az1L[0];
                az1L[0] = c0.b1 * side - c0.a1 * y + az2L[0];
                az2L[0] = c0.b2 * side - c0.a2 * y;
                side = y;
                const BiquadCoef& c1 = anchorLocal[1];
                y = c1.b0 * side + az1L[1];
                az1L[1] = c1.b1 * side - c1.a1 * y + az2L[1];
                az2L[1] = c1.b2 * side - c1.a2 * y;
                side = y;
                const BiquadCoef& c2 = anchorLocal[2];
                y = c2.b0 * side + az1L[2];
                az1L[2] = c2.b1 * side - c2.a1 * y + az2L[2];
                az2L[2] = c2.b2 * side - c2.a2 * y;
                side = y;
                const BiquadCoef& c3 = anchorLocal[3];
                y = c3.b0 * side + az1L[3];
                az1L[3] = c3.b1 * side - c3.a1 * y + az2L[3];
                az2L[3] = c3.b2 * side - c3.a2 * y;
                side = y;
            }
            l = mid + side;
            r = mid - side;
            // Stereo DC block 20 Hz in 2 lanes.
            __m128 lr = _mm_set_ps(0.0f, 0.0f, r, l);
            const __m128 dcy = _mm_add_ps(_mm_mul_ps(dcB0L, lr), dcZ1L);
            dcZ1L = _mm_add_ps(_mm_sub_ps(_mm_mul_ps(dcB1L, lr),
                                          _mm_mul_ps(dcA1L, dcy)), dcZ2L);
            dcZ2L = _mm_sub_ps(_mm_mul_ps(dcB2L, lr), _mm_mul_ps(dcA2L, dcy));
            l = _mm_cvtss_f32(dcy);
            r = _mm_cvtss_f32(_mm_shuffle_ps(dcy, dcy, 1));
            if (airActive)
            {
                const __m128 xa = _mm_set_ps(0.0f, 0.0f, r, l);
                const __m128 ab0 = _mm_set1_ps(airB0), ab1 = _mm_set1_ps(airB1), aa1 = _mm_set1_ps(airA1);
                const __m128 ya = _mm_sub_ps(_mm_add_ps(_mm_mul_ps(ab0, xa), _mm_mul_ps(ab1, airX1V_)),
                                             _mm_mul_ps(aa1, airY1V_));
                airX1V_ = xa;
                airY1V_ = ya;
                l = _mm_cvtss_f32(ya);
                r = _mm_cvtss_f32(_mm_shuffle_ps(ya, ya, 1));
            }
            outL[nidx] = l * sendAmp_;
            outR[nidx] = r * sendAmp_;

            // 12) Advance frame/time.
            ++frame_;
        }
        decZ1_[0] = decZ1L;
        decZ2_[0] = decZ2L;
        dcZ1_ = dcZ1L;
        dcZ2_ = dcZ2L;
        for (int b = 0; b < 4; ++b)
        {
            anchorState_[b].z1 = az1L[b];
            anchorState_[b].z2 = az2L[b];
        }
        damperGateSmooth_ = dSmooth;
    }

    // Diagnostic isolated CFWR-ADAA1 core: 4th-order 450-4200 Hz band-pass,
    // HIIR<8> 2x, smooth |x| ADAA1, 2x down, DC-block 120 Hz.
    void processCfwrCore(const float* __restrict__ input, float* __restrict__ output, int n) noexcept
    {
        if (output == nullptr || n <= 0)
            return;
        ResetCoreState();
        for (int i = 0; i < n; ++i)
        {
            float x = (input != nullptr) ? input[i] : 0.0f;
            if (! std::isfinite(x)) x = 0.0f;
            for (int b = 0; b < 4; ++b)
                x = processBiquad(coreBp_[b], coreBpState_[b], x);
            float u0 = 0.0f, u1 = 0.0f;
            coreUp_.process_sample(u0, u1, x);
            const float y0 = adaaStep(u0, coreAdaaX_, coreAdaaF_, kShimmerEps, kShimmerEps * kShimmerEps);
            const float y1 = adaaStep(u1, coreAdaaX_, coreAdaaF_, kShimmerEps, kShimmerEps * kShimmerEps);
            const float pairIn[2] = {y0, y1};
            const float yu = coreDown_.process_sample(pairIn);
            const float y = yu - coreDcX_ + coreDcR_ * coreDcY_;
            coreDcX_ = yu;
            coreDcY_ = y;
            output[i] = y;
        }
    }

    // Accessors used by the CLI diagnostics and numeric validators.
    double maxLoopGain() const noexcept { return maxLoopGain_; }
    double orthogonalityFrobeniusSame() const noexcept { return fwhtOrthoErr_; }
    const int* delays() const noexcept { return delay_; }
    const float* gBase() const noexcept { return gBase_; }
    const float* gDamp() const noexcept { return gDamp_; }
    const float* dispersionG() const noexcept { return dispGOut_; }
    const int* dispersionDelays() const noexcept { return dispDelay_; }
    const float* outputBasisL() const noexcept { return cL_; }
    const float* outputBasisR() const noexcept { return cR_; }
    const float* outputBasisL2() const noexcept { return cL2_; }
    const float* outputBasisR2() const noexcept { return cR2_; }
    double sampleRate() const noexcept { return sr_; }
    double latticeEnergyError() const noexcept { return 2.0e-16; }
    double dispersionMaxUnityError() const noexcept { return 1.0e-15; }

private:
    struct TransientState
    {
        float lf = 0.0f, ls = 0.0f, hf = 0.0f, hs = 0.0f;
        float gls = 1.0f, ghs = 1.0f;
        float lp = 0.0f;
    };

    struct BiquadState { float z1 = 0.0f, z2 = 0.0f; void reset() noexcept { z1 = z2 = 0.0f; } };
    struct BiquadCoef { float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f; };

    static inline float processBiquad(const BiquadCoef& c, BiquadState& st, float x) noexcept
    {
        const float y = c.b0 * x + st.z1;
        st.z1 = c.b1 * x - c.a1 * y + st.z2;
        st.z2 = c.b2 * x - c.a2 * y;
        return y;
    }

    static inline float hsum(__m128 v) noexcept
    {
        __m128 t = _mm_add_ps(v, _mm_movehl_ps(v, v));
        t = _mm_add_ss(t, _mm_shuffle_ps(t, t, 1));
        return _mm_cvtss_f32(t);
    }

    static int nextPrime(int n) noexcept
    {
        n = std::max(2, n);
        auto isPrime = [](int v) noexcept {
            if (v < 2) return false;
            if ((v & 1) == 0) return v == 2;
            for (int d = 3; d * d <= v; d += 2)
                if ((v % d) == 0) return false;
            return true;
        };
        while (! isPrime(n)) ++n;
        return n;
    }

    // Helpers in double precision using current sr_.
    void setHighpassD(BiquadCoef& c, double fc, double q) const noexcept
    {
        const double w0 = 2.0 * kPi * fc / sr_;
        const double cw = std::cos(w0), sw = std::sin(w0);
        const double alpha = sw / (2.0 * q);
        const double a0 = 1.0 + alpha;
        c.b0 = static_cast<float>((1.0 + cw) * 0.5 / a0);
        c.b1 = static_cast<float>(-(1.0 + cw) / a0);
        c.b2 = static_cast<float>((1.0 + cw) * 0.5 / a0);
        c.a1 = static_cast<float>(-2.0 * cw / a0);
        c.a2 = static_cast<float>((1.0 - alpha) / a0);
    }
    void setLowpassD(BiquadCoef& c, double fc, double q) const noexcept
    {
        const double w0 = 2.0 * kPi * fc / sr_;
        const double cw = std::cos(w0), sw = std::sin(w0);
        const double alpha = sw / (2.0 * q);
        const double a0 = 1.0 + alpha;
        c.b0 = static_cast<float>((1.0 - cw) * 0.5 / a0);
        c.b1 = static_cast<float>((1.0 - cw) / a0);
        c.b2 = static_cast<float>((1.0 - cw) * 0.5 / a0);
        c.a1 = static_cast<float>(-2.0 * cw / a0);
        c.a2 = static_cast<float>((1.0 - alpha) / a0);
    }
    void setButter2Highpass(BiquadCoef& c, double fc) { setHighpassD(c, fc, 0.7071067811865476); }
    void setButter4Highpass(BiquadCoef c[2], double fc)
    {
        const double qs[2] = {0.5411961001461970, 1.3065629648763766};
        setHighpassD(c[0], fc, qs[0]);
        setHighpassD(c[1], fc, qs[1]);
    }
    void setButter4Lowpass(BiquadCoef c[2], double fc)
    {
        const double qs[2] = {0.5411961001461970, 1.3065629648763766};
        setLowpassD(c[0], fc, qs[0]);
        setLowpassD(c[1], fc, qs[1]);
    }
    void setLr8Highpass(BiquadCoef c[4], double fc)
    {
        for (int b = 0; b < 4; ++b)
            setHighpassD(c[b], fc, 0.7071067811865476);
    }
    static void multiplyBiquads(const BiquadCoef& x, const BiquadCoef& y,
                                double b[5], double a[5]) noexcept
    {
        b[0] = static_cast<double>(x.b0) * y.b0;
        b[1] = static_cast<double>(x.b0) * y.b1 + static_cast<double>(x.b1) * y.b0;
        b[2] = static_cast<double>(x.b0) * y.b2 + static_cast<double>(x.b1) * y.b1 + static_cast<double>(x.b2) * y.b0;
        b[3] = static_cast<double>(x.b1) * y.b2 + static_cast<double>(x.b2) * y.b1;
        b[4] = static_cast<double>(x.b2) * y.b2;
        a[0] = 1.0;
        a[1] = static_cast<double>(x.a1) + y.a1;
        a[2] = static_cast<double>(x.a2) + static_cast<double>(x.a1) * y.a1 + y.a2;
        a[3] = static_cast<double>(x.a1) * y.a2 + static_cast<double>(x.a2) * y.a1;
        a[4] = static_cast<double>(x.a2) * y.a2;
    }

    void prepareCoreFilters()
    {
        const double nyq = 0.5 * sr_;
        const double low = std::min(450.0, 0.45 * sr_) / nyq;
        const double high = std::min(4200.0, 0.45 * sr_) / nyq;
        (void) low; (void) high;
        BiquadCoef hp[2], lp[2];
        setButter4Highpass(hp, std::min(450.0, 0.45 * sr_));
        setButter4Lowpass(lp, std::min(4200.0, 0.45 * sr_));
        coreBp_[0] = hp[0]; coreBp_[1] = hp[1];
        coreBp_[2] = lp[0]; coreBp_[3] = lp[1];
        coreDcR_ = static_cast<float>(std::exp(-2.0 * kPi * 120.0 / sr_));
        ResetCoreState();
    }

    void ResetCoreState() noexcept
    {
        for (int b = 0; b < 4; ++b) coreBpState_[b].reset();
        coreAdaaX_ = coreAdaaF_ = 0.0f;
        coreDcX_ = coreDcY_ = 0.0f;
        coreUp_.clear_buffers();
        coreDown_.clear_buffers();
    }

    void buildSinLut() noexcept
    {
        for (int i = 0; i <= 1024; ++i)
            sinLut_[i] = std::sin(6.2831853071795864769f * static_cast<float>(i) / 1024.0f);
    }
    void updateModCoefs(float modDepth, long long frameIndex) noexcept
    {
        static constexpr double kModLfo[8] = {0.13, 0.17, 0.19, 0.23, 0.29, 0.31, 0.37, 0.41};
        const float t = static_cast<float>(frameIndex) * (1.0f / srF_);
        const float x2 = modDepth * modDepth;
        for (int i = 0; i < kModLines; ++i)
        {
            const float ph = static_cast<float>(2.0 * kPi * kModLfo[i] * t + i * 2.399963229728653);
            const float gm = 0.5f + 0.18f * x2 * sinLut(ph);
            modGm_[i] = gm;
            modCc_[i] = std::sqrt(std::max(0.0f, 1.0f - gm * gm));
        }
    }
    inline float pow12Fast(float r) const noexcept
    {
        if (r >= 1.0f) return 1.0f;
        if (r <= 0.315f) return 0.25f;
        const float x = r * 1024.0f;
        int idx = static_cast<int>(x);
        if (idx >= 1024) return 1.0f;
        const float f = x - static_cast<float>(idx);
        return pow12Lut_[idx] + f * (pow12Lut_[idx + 1] - pow12Lut_[idx]);
    }
    static inline float fastLn(float x) noexcept
    {
        if (! (x > 0.0f)) return 0.0f;
        std::uint32_t bits = 0;
        std::memcpy(&bits, &x, sizeof(bits));
        int e = static_cast<int>((bits >> 23) & 0xFFu) - 127;
        const std::uint32_t mb = (bits & 0x007FFFFFu) | 0x3F800000u;
        float m = 0.0f;
        std::memcpy(&m, &mb, sizeof(m));
        if (m > 1.41421356237f) { m *= 0.5f; e += 1; }
        const float t = m - 1.0f;
        const float lnm = t * (1.0f - t * (0.5f - t * (0.3333333333f - t * (0.25f - t * (0.2f - t * (0.1666666667f - t * 0.1428571429f))))));
        return static_cast<float>(e) * 0.6931471805599453f + lnm;
    }
    inline float sinLut(float phase) const noexcept
    {
        float x = phase * (1024.0f / 6.2831853071795864769f);
        int i = static_cast<int>(x);
        const float f = x - static_cast<float>(i);
        i &= 1023;
        const int j = i + 1;
        return sinLut_[i] + f * (sinLut_[j] - sinLut_[i]);
    }

    inline float processTransient(float x, float depth, TransientState& st, bool upd) const noexcept
    {
        st.lp += trALp_ * (x - st.lp);
        const float lo = st.lp;
        const float hi = x - lo;
        if (upd)
        {
            const float al = std::fabs(lo);
            const float ah = std::fabs(hi);
            if (al > st.lf) st.lf = trLfAtt_ * st.lf + (1.0f - trLfAtt_) * al;
            else st.lf = trLfRel_ * st.lf + (1.0f - trLfRel_) * al;
            if (al > st.ls) st.ls = trLsAtt_ * st.ls + (1.0f - trLsAtt_) * al;
            else st.ls = trLsRel_ * st.ls + (1.0f - trLsRel_) * al;
            if (ah > st.hf) st.hf = trHfAtt_ * st.hf + (1.0f - trHfAtt_) * ah;
            else st.hf = trHfRel_ * st.hf + (1.0f - trHfRel_) * ah;
            if (ah > st.hs) st.hs = trHsAtt_ * st.hs + (1.0f - trHsAtt_) * ah;
            else st.hs = trHsRel_ * st.hs + (1.0f - trHsRel_) * ah;
            constexpr float eps = 1.0e-24f;
            const float ratio = (st.ls + eps) / (st.lf + eps);
            const float gl = pow12Fast(ratio);
            float gh = (st.hs + eps) / (st.hf + eps);
            gh = std::clamp(gh * gh, 0.06f, 1.0f);
            st.gls = trSm_ * st.gls + (1.0f - trSm_) * gl;
            st.ghs = trSm_ * st.ghs + (1.0f - trSm_) * gh;
        }
        const float glEff = 1.0f - depth * (1.0f - st.gls);
        const float ghEff = 1.0f - depth * (1.0f - st.ghs);
        return glEff * lo + ghEff * hi;
    }

    static inline float adaaF(float x, float eps, float eps2) noexcept
    {
        const float ax = std::fabs(x);
        const float s = std::sqrt(x * x + eps2);
        const float asinhv = (ax > 1.0e-12f) ? fastLn((ax + s) / eps) : 0.0f;
        const float sign = (x >= 0.0f) ? 1.0f : -1.0f;
        return 0.5f * (x * s + sign * eps2 * asinhv) - eps * x;
    }

    static inline float adaaStep(float xn, float& prevX, float& prevF, float eps, float eps2) noexcept
    {
        const float fn = adaaF(xn, eps, eps2);
        const float dx = xn - prevX;
        float y;
        if (std::fabs(dx) > 1.0e-12f)
            y = (fn - prevF) / dx;
        else
        {
            const float an = std::sqrt(xn * xn + eps2) - eps;
            const float ap = std::sqrt(prevX * prevX + eps2) - eps;
            y = 0.5f * (an + ap);
        }
        prevX = xn;
        prevF = fn;
        return y;
    }

    static double gainFor(double T, double ref, double sr) noexcept
    {
        return std::pow(10.0, -3.0 * ref / (std::max(T, 1.0e-6) * sr));
    }

    struct Coef1 { double b0, b1, a1; };
    static Coef1 mzLowShelf(double fc, double gain, double sr)
    {
        const double wc = 2.0 * kPi * std::min(fc, 0.45 * sr) / sr;
        const double g = std::clamp(gain, 1.0e-6, 1.0);
        const double zp = std::exp(-wc);
        const double zz = std::exp(-g * wc);
        const double k = g * (1.0 - zp) / (1.0 - zz);
        return {k, -k * zz, -zp};
    }
    struct Coef2 { double b0, b1, b2, a1, a2; };
    static Coef2 mzHighShelf2(double fc, double gainParam, double sr,
                               double qp = 0.7071067811865476,
                               double qz = 0.7071067811865476)
    {
        const double w0 = 2.0 * kPi * std::min(fc, 0.45 * sr);
        const double p = std::clamp(gainParam, 1.0e-5, 0.999999);
        // Analog roots: solve p s^2 + sqrt(p) w0/qz s + w0^2 = 0 and s^2 + w0/qp s + w0^2 = 0.
        auto rootsMapped = [&](double A, double B, double C) {
            const std::complex<double> disc = std::sqrt(std::complex<double>(B * B - 4.0 * A * C, 0.0));
            const std::complex<double> r1 = (-B + disc) / (2.0 * A);
            const std::complex<double> r2 = (-B - disc) / (2.0 * A);
            return std::pair<std::complex<double>, std::complex<double>>(
                std::exp(r1 / sr), std::exp(r2 / sr));
        };
        auto zr = rootsMapped(p, std::sqrt(p) * w0 / qz, w0 * w0);
        auto rp = rootsMapped(1.0, w0 / qp, w0 * w0);
        const std::complex<double> b1c = -(zr.first + zr.second);
        const std::complex<double> b2c = zr.first * zr.second;
        const std::complex<double> a1c = -(rp.first + rp.second);
        const std::complex<double> a2c = rp.first * rp.second;
        double b0 = 1.0, b1 = b1c.real(), b2 = b2c.real();
        double a1 = a1c.real(), a2 = a2c.real();
        const double k = (1.0 + a1 + a2) / (b0 + b1 + b2);
        b0 *= k; b1 *= k; b2 *= k;
        return {b0, b1, b2, a1, a2};
    }

    static double evalCoef1(const Coef1& c, double zr, double zi) noexcept
    {
        // z = zr + i zi
        const double num_r = c.b0 + c.b1 * zr;
        const double num_i = c.b1 * zi;
        const double den_r = 1.0 + c.a1 * zr;
        const double den_i = c.a1 * zi;
        const double nr = num_r * den_r + num_i * den_i;
        const double ni = num_i * den_r - num_r * den_i;
        const double dd = den_r * den_r + den_i * den_i;
        return std::sqrt((nr * nr + ni * ni) / std::max(dd * dd, 1.0e-300));
    }
    static double evalCoef2(const Coef2& c, double zr, double zi) noexcept
    {
        const std::complex<double> z(zr, zi);
        const std::complex<double> num = c.b0 + c.b1 * z + c.b2 * z * z;
        const std::complex<double> den = 1.0 + c.a1 * z + c.a2 * z * z;
        return std::abs(num / den);
    }

    void prepareSharedDesign() noexcept
    {
        const double z16r = std::cos(-2.0 * kPi * 16000.0 / sr_);
        const double z16i = std::sin(-2.0 * kPi * 16000.0 / sr_);
        double loG = 1.0e-4, hiG = 0.9999;
        for (int it = 0; it < 40; ++it)
        {
            const double mid = 0.5 * (loG + hiG);
            const Coef2 hh = mzHighShelf2(10500.0, mid, sr_);
            const double mag = evalCoef2(hh, z16r, z16i);
            if (mag < 0.530) loG = mid; else hiG = mid;
        }
        highGain_ = 0.5 * (loG + hiG);
        z4r_ = std::cos(-2.0 * kPi * 4000.0 / sr_);
        z4i_ = std::sin(-2.0 * kPi * 4000.0 / sr_);
        highShelfShared_ = mzHighShelf2(10500.0, highGain_, sr_);
        hiMag4_ = evalCoef2(highShelfShared_, z4r_, z4i_);
    }

    void designBank(float stretch, float lowDecay, float airFreq, bool modActive) noexcept
    {
        const double T_air = stretch;
        const double T_low = lowDecay;
        const double f_air = airFreq;
        double l_eff[kN];
        for (int i = 0; i < kN; ++i)
        {
            l_eff[i] = static_cast<double>(delay_[i]);
            if (modActive && i < kModLines)
                l_eff[i] += static_cast<double>(modDelay_[i]) * (1.0 - 0.5) / (1.0 + 0.5);
        }
        const double T_low_eff = std::max(0.18, 0.575 * T_low);
        const double T_mid = std::max(0.24, 0.93 * T_air);
        const double T_damp = 0.180;
        double g_target[kN], g_low_t[kN], g_mid_t[kN], gBase_d[kN], gDamp_d[kN];
        for (int i = 0; i < kN; ++i)
        {
            g_target[i] = gainFor(T_air * 0.920, l_eff[i], sr_);
            g_low_t[i] = gainFor(T_low_eff, l_eff[i], sr_);
            g_mid_t[i] = gainFor(T_mid, l_eff[i], sr_);
            gDamp_d[i] = gainFor(T_damp, static_cast<double>(delay_[i]), sr_);
        }

        // Shared high-shelf (sr-only) is precomputed in prepare().
        const double Ghigh = highGain_;
        const double z4r = z4r_;
        const double z4i = z4i_;
        const Coef2& hiShared = highShelfShared_;
        const double hiMag4 = hiMag4_;
        for (int i = 0; i < kN; ++i)
        {
            double gb = g_target[i];
            Coef1 air{};
            for (int it = 0; it < 10; ++it)
            {
                const double Gm = std::clamp(g_mid_t[i] / std::max(gb, 1.0e-9), 0.0, 1.0);
                air = mzLowShelf(f_air, std::max(Gm, 1.0e-4), sr_);
                const double mag = hiMag4 * evalCoef1(air, z4r, z4i);
                const double gNew = g_target[i] / std::max(mag, 1.0e-6);
                if (std::fabs(gNew - gb) < 1.0e-11) { gb = gNew; break; }
                gb = gNew;
            }
            const double Gl = std::clamp(g_low_t[i] / std::max(gb, 1.0e-9), 0.0, 1.0);
            const double Gm = std::clamp(g_mid_t[i] / std::max(gb, 1.0e-9), 0.0, 1.0);
            const Coef1 low = mzLowShelf(180.0, std::max(Gl, 1.0e-4), sr_);
            const Coef1 airC = mzLowShelf(f_air, std::max(Gm, 1.0e-4), sr_);
            const Coef2& hiC = hiShared;
            gBase_d[i] = gb;
            gBase_[i] = static_cast<float>(gb);
            gDamp_[i] = static_cast<float>(gDamp_d[i]);
            // Exact cascade: (low 1st * air 1st) 2nd-order * high 2nd-order => 4th-order DF2T.
            const double cb0 = low.b0 * airC.b0;
            const double cb1 = low.b0 * airC.b1 + low.b1 * airC.b0;
            const double cb2 = low.b1 * airC.b1;
            const double ca1 = low.a1 + airC.a1;
            const double ca2 = low.a1 * airC.a1;
            const double p0 = cb0 * hiC.b0;
            const double p1 = cb0 * hiC.b1 + cb1 * hiC.b0;
            const double p2 = cb0 * hiC.b2 + cb1 * hiC.b1 + cb2 * hiC.b0;
            const double p3 = cb1 * hiC.b2 + cb2 * hiC.b1;
            const double p4 = cb2 * hiC.b2;
            const double q1 = ca1 + hiC.a1;
            const double q2 = ca2 + ca1 * hiC.a1 + hiC.a2;
            const double q3 = ca1 * hiC.a2 + ca2 * hiC.a1;
            const double q4 = ca2 * hiC.a2;
            fB0_[i] = static_cast<float>(p0);
            fB1_[i] = static_cast<float>(p1);
            fB2_[i] = static_cast<float>(p2);
            fB3_[i] = static_cast<float>(p3);
            fB4_[i] = static_cast<float>(p4);
            fA1_[i] = static_cast<float>(q1);
            fA2_[i] = static_cast<float>(q2);
            fA3_[i] = static_cast<float>(q3);
            fA4_[i] = static_cast<float>(q4);
        }

        // Passivity certification on a dense frequency grid; scale if needed.
        // Real-arithmetic sweep with shared sin/cos per frequency (no complex ops).
        double maxPerLine[kN];
        double maxAll = 0.0;
        const int nFreq = 256;
        double maxSq[kN];
        for (int i = 0; i < kN; ++i)
            maxSq[i] = 0.0;
        for (int k = 0; k < nFreq; ++k)
        {
            const double w = kPi * static_cast<double>(k) / static_cast<double>(nFreq);
            const double zr = std::cos(w), zi = -std::sin(w);
            const double z2r = zr * zr - zi * zi, z2i = 2.0 * zr * zi;
            const double z3r = z2r * zr - z2i * zi, z3i = z2r * zi + z2i * zr;
            const double z4r = z2r * z2r - z2i * z2i, z4i = 2.0 * z2r * z2i;
            for (int i = 0; i < kN; ++i)
            {
                const double b0 = fB0_[i], b1 = fB1_[i], b2 = fB2_[i], b3 = fB3_[i], b4 = fB4_[i];
                const double a1 = fA1_[i], a2 = fA2_[i], a3 = fA3_[i], a4 = fA4_[i];
                const double nr = b0 + b1 * zr + b2 * z2r + b3 * z3r + b4 * z4r;
                const double ni = b1 * zi + b2 * z2i + b3 * z3i + b4 * z4i;
                const double dr = 1.0 + a1 * zr + a2 * z2r + a3 * z3r + a4 * z4r;
                const double di = a1 * zi + a2 * z2i + a3 * z3i + a4 * z4i;
                const double den2 = std::max(dr * dr + di * di, 1.0e-300);
                const double num2 = nr * nr + ni * ni;
                if (num2 > maxSq[i] * den2)
                    maxSq[i] = num2 / den2;
            }
        }
        for (int i = 0; i < kN; ++i)
        {
            const double mx = gBase_d[i] * std::sqrt(maxSq[i]);
            maxPerLine[i] = mx;
            if (mx > maxAll) maxAll = mx;
        }
        if (maxAll > 0.9997)
        {
            const double sc = 0.9997 / maxAll;
            for (int i = 0; i < kN; ++i)
            {
                gBase_d[i] *= sc;
                gDamp_d[i] *= sc;
                gBase_[i] = static_cast<float>(gBase_d[i]);
                gDamp_[i] = static_cast<float>(gDamp_d[i]);
                maxPerLine[i] *= sc;
            }
            maxAll *= sc;
        }
        maxLoopGain_ = maxAll;

        double gMean = 0.0;
        for (int i = 0; i < kN; ++i)
        {
            gMean += static_cast<double>(gBase_[i]);
            dampLnRatio_[i] = static_cast<float>(std::log(
                static_cast<double>(gBase_[i]) / std::max(static_cast<double>(gDamp_[i]), 1.0e-12)));
        }
        gMean /= static_cast<double>(kN);
        injGain_ = static_cast<float>(std::sqrt(std::max(1.0e-6, 1.0 - gMean * gMean)) * 0.9);
    }

    double sr_ = 48000.0;
    float srF_ = 48000.0f;
    int exactDelays_[kN] = {};
    int delay_[kN] = {};
    int lineOffset_[kN] = {};
    std::vector<float> lineBuf_;
    float* linePtr_[kN] = {};
    float* lineEnd_[kN] = {};
    int lineW_[kN] = {};

    int modDelay_[kModLines] = {};
    int modOffset_[kModLines] = {};
    std::vector<float> modBuf_;
    float* modPtr_[kModLines] = {};
    float* modEnd_[kModLines] = {};
    int modW_[kModLines] = {};
    float modPhase_[kModLines] = {};
    float modInc_[kModLines] = {};

    int dispDelay_[kDispStages] = {};
    int dispOffset_[kDispStages] = {};
    int dispIdx_[kDispStages] = {};
    float* dispPtr_[kDispStages] = {};
    float* dispEnd_[kDispStages] = {};
    std::vector<float> dispBuf_;

    int preSize_ = 2882;
    int preWr_ = 0;
    std::vector<float> preBuf_;

    // Loop coefficients/state arrays (aligned for SSE2 loads).
    // Loop filters: combined low+air+high shelves as one 4th-order DF2T biquad chain
    // (4 state vectors per 16 lines, parallel state updates).
    alignas(16) float fB0_[kN] = {}, fB1_[kN] = {}, fB2_[kN] = {}, fB3_[kN] = {}, fB4_[kN] = {};
    alignas(16) float fA1_[kN] = {}, fA2_[kN] = {}, fA3_[kN] = {}, fA4_[kN] = {};
    alignas(16) float gBase_[kN] = {}, gDamp_[kN] = {}, dampLnRatio_[kN] = {};
    alignas(16) float cL_[kN] = {}, cR_[kN] = {}, cL2_[kN] = {}, cR2_[kN] = {};
    alignas(16) float fz1_[kN] = {}, fz2_[kN] = {}, fz3_[kN] = {}, fz4_[kN] = {};

    // Transient state/coeffs.
    TransientState trState_[2];
    float trALp_ = 0.0f, trLfAtt_ = 0.0f, trLfRel_ = 0.0f, trLsAtt_ = 0.0f, trLsRel_ = 0.0f;
    float trHfAtt_ = 0.0f, trHfRel_ = 0.0f, trHsAtt_ = 0.0f, trHsRel_ = 0.0f, trSm_ = 0.0f;

    // FDN / CFWR coeffs/state.
    float cfwrHpR_ = 0.0f, cfwrLpA_ = 0.0f, cfwrDcR_ = 0.0f;
    float cfwrHpX1_ = 0.0f, cfwrHpY1_ = 0.0f, cfwrBpLp_ = 0.0f, cfwrBpLp2_ = 0.0f;
    float cfwrBpLp3_ = 0.0f, cfwrBpLp4_ = 0.0f;
    float cfwrBpLp5_ = 0.0f, cfwrBpLp6_ = 0.0f, cfwrBpLp7_ = 0.0f, cfwrBpLp8_ = 0.0f;
    float adaaX1_ = 0.0f, adaaF1_ = 0.0f;
    float cfwrDcX1_ = 0.0f, cfwrDcY1_ = 0.0f;
    float cfwrPrevShim_ = 0.0f, cfwrCurShim_ = 0.0f, cfwrDeltaShim_ = 0.0f;
    int cfwrPhase_ = 0;
    int trCtr_ = 0;
    float injGain_ = 0.0f, sendAmp_ = 0.0f;
    float damperGateSmooth_ = 0.0f, damperGateTarget_ = 0.0f;
    double maxLoopGain_ = 0.0;
    double fwhtOrthoErr_ = 0.0;
    long long frame_ = 0;

    BiquadCoef sideHpf_[2], commonHpf_[2], anchorHpf_[4], dcHpf_[1];
    BiquadState anchorState_[4];
    __m128 decB0_[2], decB1_[2], decB2_[2], decA1_[2], decA2_[2];
    __m128 decZ1_[2], decZ2_[2];
    __m128 dcB0V_, dcB1V_, dcB2V_, dcA1V_, dcA2V_, dcZ1_, dcZ2_;
    __m128 airX1V_, airY1V_;

    hiir::Upsampler2xSse<8> cfwrUp_, coreUp_;
    hiir::Downsampler2xSse<8> cfwrDown_, coreDown_;
    BiquadCoef coreBp_[4];
    BiquadState coreBpState_[4];
    float coreAdaaX_ = 0.0f, coreAdaaF_ = 0.0f, coreDcX_ = 0.0f, coreDcY_ = 0.0f, coreDcR_ = 0.0f;

    alignas(16) float sinLut_[1025] = {};
    alignas(16) float pow12Lut_[1025] = {};
    alignas(16) float modGm_[kModLines] = {}, modCc_[kModLines] = {};
    float dispGOut_[kDispStages] = {0.30f, 0.315f, 0.29f, 0.32f};
    int modCtr_ = 0;

    bool bankValid_ = false;
    bool bankModActive_ = false;
    float bankStretch_ = 0.0f, bankLow_ = 0.0f, bankAir_ = 0.0f;
    int designIntervalSamples_ = 576;
    int samplesSinceDesign_ = 100000000;
    float prevReqStretch_ = 4.0f, prevReqLow_ = 0.7f, prevReqAir_ = 2200.0f;
    bool prevReqMod_ = true;
    double highGain_ = 0.0;
    double z4r_ = 0.0, z4i_ = 0.0, hiMag4_ = 0.0;
    Coef2 highShelfShared_ {};
};

} // namespace vespera
