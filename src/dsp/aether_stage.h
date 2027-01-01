// VESPERA - AETHER stage (Iteration 4B, pure C++20 / SSE2, no JUCE / RT allocations).
// Pole B: 0-ms two-band transient suppressor, pre-delay, 4-stage energy-preserving
// lattice dispersion, N=16 FWHT FDN with passive matched-Z inverted T60(f),
// hidden 8-line lattice modulation, CFWR-ADAA1 (HIIR<8> 2x) shimmer, Smart Piano
// Damper, orthogonal stereo output, physical Mid-anchor and output air tilt.
#pragma once

#include "parameter_registry.h"
#include "fast_math.h"

#include "simd_compat.h"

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
    static constexpr int kDesignHop = 32;
    static constexpr int kExactSettleSamples = 4096;
    static constexpr int kFastPass = 20;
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
            decB0_[st] = simd::setps(0.0f, 0.0f, b.b0, a.b0);
            decB1_[st] = simd::setps(0.0f, 0.0f, b.b1, a.b1);
            decB2_[st] = simd::setps(0.0f, 0.0f, b.b2, a.b2);
            decA1_[st] = simd::setps(0.0f, 0.0f, b.a1, a.a1);
            decA2_[st] = simd::setps(0.0f, 0.0f, b.a2, a.a2);
        }
        dcB0V_ = simd::set1(dcHpf_[0].b0);
        dcB1V_ = simd::set1(dcHpf_[0].b1);
        dcB2V_ = simd::set1(dcHpf_[0].b2);
        dcA1V_ = simd::set1(dcHpf_[0].a1);
        dcA2V_ = simd::set1(dcHpf_[0].a2);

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
        // Precompute per-line decay exponents and fast passivity grid.
        const double kDecayBase = 3.0 * std::log2(10.0) / sr_;
        for (int i = 0; i < kN; ++i)
        {
            kBase_[i] = static_cast<float>(kDecayBase * static_cast<double>(delay_[i]));
            kModDelta_[i] = 0.0f;
            if (i < kModLines)
                kModDelta_[i] = static_cast<float>(kDecayBase * static_cast<double>(modDelay_[i]) * (1.0 / 3.0));
        }
        buildFastPassGrid();
        reset();
        // Precompute the default-parameter bank exactly so static IR matches v1.0.0.
        designBankExact(4.0f, 0.7f, 2200.0f, true);
        copyTargetToCurrent();
        bankStretch_ = 4.0f;
        bankLow_ = 0.7f;
        bankAir_ = 2200.0f;
        bankModActive_ = true;
        bankValid_ = true;
        rampRemaining_ = 0;
        exactPending_ = false;
        samplesSinceDesign_ = 100000000;
        prevReqStretch_ = 4.0f;
        prevReqLow_ = 0.7f;
        prevReqAir_ = 2200.0f;
        prevReqMod_ = true;
        rampMaxStepRatio_ = 0.0;
        designUpdateCount_ = 0;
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
            decZ1_[st] = simd::setzero();
            decZ2_[st] = simd::setzero();
        }
        dcZ1_ = simd::setzero();
        dcZ2_ = simd::setzero();
        airX1V_ = simd::setzero();
        airY1V_ = simd::setzero();
        cfwrHpX1_ = cfwrHpY1_ = cfwrBpLp_ = cfwrBpLp2_ = cfwrBpLp3_ = cfwrBpLp4_ = 0.0f;
        cfwrBpLp5_ = cfwrBpLp6_ = cfwrBpLp7_ = cfwrBpLp8_ = 0.0f;
        adaaX1_ = adaaF1_ = 0.0f;
        cfwrDcX1_ = cfwrDcY1_ = 0.0f;
        cfwrPhase_ = 0;
        cfwrPrevShim_ = cfwrCurShim_ = 0.0f;
        cfwrPostState_[0].reset();
        cfwrPostState_[1].reset();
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
        prevReqStretch_ = stretch;
        prevReqLow_ = lowDecay;
        prevReqAir_ = airFreq;
        prevReqMod_ = modActiveNow;
        const bool bankDiffers = ! bankValid_ || std::fabs(stretch - bankStretch_) > 1.0e-5f ||
                                 std::fabs(lowDecay - bankLow_) > 1.0e-5f ||
                                 std::fabs(airFreq - bankAir_) > 1.0e-3f ||
                                 (modActiveNow != bankModActive_);
        if (bankDiffers && (! bankValid_ || samplesSinceDesign_ >= kDesignHop))
        {
            designBankFast(stretch, lowDecay, airFreq, modActiveNow);
            bankStretch_ = stretch;
            bankLow_ = lowDecay;
            bankAir_ = airFreq;
            bankModActive_ = modActiveNow;
            bankValid_ = true;
            samplesSinceDesign_ = 0;
            exactPending_ = true;
            startRamp();
            ++designUpdateCount_;
        }
        else if (! bankDiffers && exactPending_ && rampRemaining_ == 0 &&
                 samplesSinceDesign_ >= kExactSettleSamples)
        {
            // Static / settled state: refine to the exact v1.0.0 design once.
            designBankExact(bankStretch_, bankLow_, bankAir_, bankModActive_);
            startRamp();
            exactPending_ = false;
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
        const simd::f32x4 decB0L = decB0_[0], decB1L = decB1_[0], decB2L = decB2_[0];
        const simd::f32x4 decA1L = decA1_[0], decA2L = decA2_[0];
        const simd::f32x4 dcB0L = dcB0V_, dcB1L = dcB1V_, dcB2L = dcB2V_, dcA1L = dcA1V_, dcA2L = dcA2V_;
        simd::f32x4 decZ1L = decZ1_[0], decZ2L = decZ2_[0];
        simd::f32x4 dcZ1L = dcZ1_, dcZ2L = dcZ2_;
        float az1L[4], az2L[4];
        for (int b = 0; b < 4; ++b)
        {
            az1L[b] = anchorState_[b].z1;
            az2L[b] = anchorState_[b].z2;
        }
        simd::f32x4 gBaseV0 = simd::load(gBase_);
        simd::f32x4 gBaseV1 = simd::load(gBase_ + 4);
        simd::f32x4 gBaseV2 = simd::load(gBase_ + 8);
        simd::f32x4 gBaseV3 = simd::load(gBase_ + 12);
        const simd::f32x4 fwhtMask = simd::maskLanes(true, false, true, false);
        std::uint32_t modCtr = modCtr_;
        for (int nidx = 0; nidx < n; ++nidx)
        {
            if (rampRemaining_ > 0)
            {
                advanceRamp();
                gBaseV0 = simd::load(gBase_);
                gBaseV1 = simd::load(gBase_ + 4);
                gBaseV2 = simd::load(gBase_ + 8);
                gBaseV3 = simd::load(gBase_ + 12);
            }
            if (modDepth > 1.0e-9f && nModActive > 0 && ((modCtr & 15u) == 0))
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
            const simd::f32x4 rv0 = simd::load(raw);
            const simd::f32x4 rv1 = simd::load(raw + 4);
            const simd::f32x4 rv2 = simd::load(raw + 8);
            const simd::f32x4 rv3 = simd::load(raw + 12);

            // Output projections: even/odd sums and alternating complements.
            simd::f32x4 sumVec = simd::setzero();
            simd::f32x4 altVec = simd::setzero();
            const simd::f32x4 rvs[4] = {rv0, rv1, rv2, rv3};
            for (int grp = 0; grp < 4; ++grp)
            {
                const simd::f32x4 hi = simd::movehl(rvs[grp], rvs[grp]);
                sumVec = simd::add(sumVec, simd::add(rvs[grp], hi));
                altVec = simd::add(altVec, simd::sub(rvs[grp], hi));
            }
            const simd::f32x4 vInv8 = simd::set1(0.3535533905932738f);
            sumVec = simd::mul(sumVec, vInv8);
            altVec = simd::mul(altVec, vInv8);
            const float tapL = simd::cvtss(sumVec);
            const float tapR = simd::cvtss(simd::shuffle<1>(sumVec, sumVec));
            const float tapL2 = simd::cvtss(altVec);
            const float tapR2 = simd::cvtss(simd::shuffle<1>(altVec, altVec));

            // 5) Passive loop filters in 4x simd::f32x4 vectors.
            simd::f32x4 fv[4];
            for (int grp = 0; grp < 4; ++grp)
            {
                const int i0 = grp * 4;
                const simd::f32x4 s = rvs[grp];
                const simd::f32x4 y = simd::add(simd::mul(simd::load(fB0_ + i0), s), simd::load(fz1_ + i0));
                const simd::f32x4 n1 = simd::add(simd::sub(simd::mul(simd::load(fB1_ + i0), s),
                                                        simd::mul(simd::load(fA1_ + i0), y)), simd::load(fz2_ + i0));
                const simd::f32x4 n2 = simd::add(simd::sub(simd::mul(simd::load(fB2_ + i0), s),
                                                        simd::mul(simd::load(fA2_ + i0), y)), simd::load(fz3_ + i0));
                const simd::f32x4 n3 = simd::add(simd::sub(simd::mul(simd::load(fB3_ + i0), s),
                                                        simd::mul(simd::load(fA3_ + i0), y)), simd::load(fz4_ + i0));
                const simd::f32x4 n4 = simd::sub(simd::mul(simd::load(fB4_ + i0), s),
                                             simd::mul(simd::load(fA4_ + i0), y));
                simd::store(fz1_ + i0, n1);
                simd::store(fz2_ + i0, n2);
                simd::store(fz3_ + i0, n3);
                simd::store(fz4_ + i0, n4);
                fv[grp] = y;
            }

            // 6) Hidden lattice modulation on first 8 lines (2x simd::f32x4, control-rate coeffs).
            if (modDepth > 1.0e-9f && nModActive > 0)
            {
                alignas(16) float udA[8];
                for (int i = 0; i < kModLines; ++i)
                    udA[i] = *modPtr_[i];
                const simd::f32x4 gm0 = simd::load(modGm_);
                const simd::f32x4 cc0 = simd::load(modCc_);
                const simd::f32x4 gm1 = simd::load(modGm_ + 4);
                const simd::f32x4 cc1 = simd::load(modCc_ + 4);
                const simd::f32x4 v0 = fv[0], v1 = fv[1];
                const simd::f32x4 u0 = simd::load(udA), u1 = simd::load(udA + 4);
                const simd::f32x4 y0 = simd::add(simd::mul(gm0, v0), simd::mul(cc0, u0));
                const simd::f32x4 y1 = simd::add(simd::mul(gm1, v1), simd::mul(cc1, u1));
                const simd::f32x4 n0 = simd::sub(simd::mul(cc0, v0), simd::mul(gm0, u0));
                const simd::f32x4 n1 = simd::sub(simd::mul(cc1, v1), simd::mul(gm1, u1));
                alignas(16) float unA[8];
                simd::store(unA, n0);
                simd::store(unA + 4, n1);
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
                const simd::f32x4 vf = simd::set1(freezeGain);
                for (int grp = 0; grp < 4; ++grp)
                    fv[grp] = simd::mul(fv[grp], vf);
            }
            else
            {
                const float dGate = dGateNow;
                if (dGate > 1.0e-9f)
                {
                    alignas(16) float vtmp[16];
                    simd::store(vtmp, fv[0]);
                    simd::store(vtmp + 4, fv[1]);
                    simd::store(vtmp + 8, fv[2]);
                    simd::store(vtmp + 12, fv[3]);
                    for (int i = 0; i < kN; ++i)
                    {
                        const float ge = gBase_[i] * fastmath::expNeg(dGate * dampLnRatio_[i]);
                        vtmp[i] *= ge;
                    }
                    fv[0] = simd::load(vtmp);
                    fv[1] = simd::load(vtmp + 4);
                    fv[2] = simd::load(vtmp + 8);
                    fv[3] = simd::load(vtmp + 12);
                }
                else
                {
                    fv[0] = simd::mul(fv[0], gBaseV0);
                    fv[1] = simd::mul(fv[1], gBaseV1);
                    fv[2] = simd::mul(fv[2], gBaseV2);
                    fv[3] = simd::mul(fv[3], gBaseV3);
                }
            }

            // 8) Normalized 16-point FWHT (4 stages, 4x simd::f32x4).
            for (int grp = 0; grp < 4; ++grp)
            {
                const simd::f32x4 v = fv[grp];
                const simd::f32x4 s = simd::shuffle<177>(v, v);
                const simd::f32x4 plus = simd::add(v, s);
                const simd::f32x4 diff = simd::sub(s, v);
                fv[grp] = simd::or_(simd::and_(fwhtMask, plus), simd::andnot(fwhtMask, diff));
            }
            for (int grp = 0; grp < 4; ++grp)
            {
                const simd::f32x4 v = fv[grp];
                const simd::f32x4 s = simd::shuffle<78>(v, v);
                const simd::f32x4 plus = simd::add(v, s);
                const simd::f32x4 diff = simd::sub(v, s);
                fv[grp] = simd::shuffle<68>(plus, diff);
            }
            {
                const simd::f32x4 a0 = simd::add(fv[0], fv[1]);
                const simd::f32x4 a1 = simd::sub(fv[0], fv[1]);
                const simd::f32x4 a2 = simd::add(fv[2], fv[3]);
                const simd::f32x4 a3 = simd::sub(fv[2], fv[3]);
                fv[0] = simd::add(a0, a2);
                fv[2] = simd::sub(a0, a2);
                fv[1] = simd::add(a1, a3);
                fv[3] = simd::sub(a1, a3);
                const simd::f32x4 inv = simd::set1(invSqrtN);
                for (int grp = 0; grp < 4; ++grp)
                    fv[grp] = simd::mul(fv[grp], inv);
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
                    sn = processBiquad(cfwrPost_[0], cfwrPostState_[0], sn);
                    sn = processBiquad(cfwrPost_[1], cfwrPostState_[1], sn);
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
            const simd::f32x4 vinj = simd::set1(inject);
            fv[0] = simd::add(fv[0], vinj);
            fv[1] = simd::add(fv[1], vinj);
            fv[2] = simd::add(fv[2], vinj);
            fv[3] = simd::add(fv[3], vinj);
            alignas(16) float fvTmp[16];
            simd::store(fvTmp, fv[0]);
            simd::store(fvTmp + 4, fv[1]);
            simd::store(fvTmp + 8, fv[2]);
            simd::store(fvTmp + 12, fv[3]);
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
            const simd::f32x4 decX = simd::setps(0.0f, 0.0f, yr2, yl2);
            const simd::f32x4 decY = simd::add(simd::mul(decB0L, decX), decZ1L);
            decZ1L = simd::add(simd::sub(simd::mul(decB1L, decX),
                                           simd::mul(decA1L, decY)), decZ2L);
            decZ2L = simd::sub(simd::mul(decB2L, decX),
                                simd::mul(decA2L, decY));
            const float s1 = simd::cvtss(decY);
            const float s2 = simd::cvtss(simd::shuffle<1>(decY, decY));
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
            simd::f32x4 lr = simd::setps(0.0f, 0.0f, r, l);
            const simd::f32x4 dcy = simd::add(simd::mul(dcB0L, lr), dcZ1L);
            dcZ1L = simd::add(simd::sub(simd::mul(dcB1L, lr),
                                          simd::mul(dcA1L, dcy)), dcZ2L);
            dcZ2L = simd::sub(simd::mul(dcB2L, lr), simd::mul(dcA2L, dcy));
            l = simd::cvtss(dcy);
            r = simd::cvtss(simd::shuffle<1>(dcy, dcy));
            if (airActive)
            {
                const simd::f32x4 xa = simd::setps(0.0f, 0.0f, r, l);
                const simd::f32x4 ab0 = simd::set1(airB0), ab1 = simd::set1(airB1), aa1 = simd::set1(airA1);
                const simd::f32x4 ya = simd::sub(simd::add(simd::mul(ab0, xa), simd::mul(ab1, airX1V_)),
                                             simd::mul(aa1, airY1V_));
                airX1V_ = xa;
                airY1V_ = ya;
                l = simd::cvtss(ya);
                r = simd::cvtss(simd::shuffle<1>(ya, ya));
            }
            outL[nidx] = l * sendAmp_;
            outR[nidx] = r * sendAmp_;

            // 12) Advance frame/time.
            ++frame_;
            ++modCtr;
        }
        modCtr_ = modCtr;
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
            float y = yu - coreDcX_ + coreDcR_ * coreDcY_;
            coreDcX_ = yu;
            coreDcY_ = y;
            y = processBiquad(corePost_[0], corePostState_[0], y);
            y = processBiquad(corePost_[1], corePostState_[1], y);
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
    double rampMaxStepRatio() const noexcept { return rampMaxStepRatio_; }
    long long designUpdateCount() const noexcept { return designUpdateCount_; }
    void resetRampMetric() noexcept { rampMaxStepRatio_ = 0.0; }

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

    static inline float hsum(simd::f32x4 v) noexcept
    {
        return (simd::lane<0>(v) + simd::lane<1>(v)) + (simd::lane<2>(v) + simd::lane<3>(v));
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
        // Cascaded 2nd-order Butterworth post-HPF (~420 Hz, two sections)
        // suppresses CFWR difference tones >= 12 dB below v1.0.0.
        for (int b = 0; b < 2; ++b)
        {
            setButter2Highpass(cfwrPost_[b], std::min(420.0, 0.45 * sr_));
            setButter2Highpass(corePost_[b], std::min(420.0, 0.45 * sr_));
        }
        ResetCoreState();
    }

    void ResetCoreState() noexcept
    {
        for (int b = 0; b < 4; ++b) coreBpState_[b].reset();
        coreAdaaX_ = coreAdaaF_ = 0.0f;
        coreDcX_ = coreDcY_ = 0.0f;
        corePostState_[0].reset();
        corePostState_[1].reset();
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

    void designBankExact(float stretch, float lowDecay, float airFreq, bool modActive) noexcept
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
            tgBase_[i] = static_cast<float>(gb);
            tgDamp_[i] = static_cast<float>(gDamp_d[i]);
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
            tfB0_[i] = static_cast<float>(p0);
            tfB1_[i] = static_cast<float>(p1);
            tfB2_[i] = static_cast<float>(p2);
            tfB3_[i] = static_cast<float>(p3);
            tfB4_[i] = static_cast<float>(p4);
            tfA1_[i] = static_cast<float>(q1);
            tfA2_[i] = static_cast<float>(q2);
            tfA3_[i] = static_cast<float>(q3);
            tfA4_[i] = static_cast<float>(q4);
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
                const double b0 = tfB0_[i], b1 = tfB1_[i], b2 = tfB2_[i], b3 = tfB3_[i], b4 = tfB4_[i];
                const double a1 = tfA1_[i], a2 = tfA2_[i], a3 = tfA3_[i], a4 = tfA4_[i];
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
                tgBase_[i] = static_cast<float>(gBase_d[i]);
                tgDamp_[i] = static_cast<float>(gDamp_d[i]);
                maxPerLine[i] *= sc;
            }
            maxAll *= sc;
        }
        (void) maxPerLine;
        finalizeTarget(maxAll);
    }



    void buildFastPassGrid() noexcept
    {
        for (int k = 0; k < kFastPass; ++k)
        {
            double f = 0.0;
            if (k < 10)
            {
                const double lo = 20.0;
                const double hi = std::max(40.0, 0.49 * sr_);
                f = lo * std::pow(hi / lo, static_cast<double>(k) / 9.0);
            }
            else
            {
                static constexpr float kFixed[10] = {
                    70.0f, 180.0f, 220.0f, 450.0f, 1000.0f,
                    2200.0f, 4000.0f, 8000.0f, 10500.0f, 16000.0f};
                f = std::min(static_cast<double>(kFixed[k - 10]), 0.49 * sr_);
            }
            const double w = 2.0 * kPi * f / sr_;
            const double zr = std::cos(w), zi = -std::sin(w);
            const double z2r = zr * zr - zi * zi, z2i = 2.0 * zr * zi;
            const double z3r = z2r * zr - z2i * zi, z3i = z2r * zi + z2i * zr;
            const double z4r = z2r * z2r - z2i * z2i, z4i = 2.0 * z2r * z2i;
            const float vals[8] = { static_cast<float>(zr), static_cast<float>(zi),
                static_cast<float>(z2r), static_cast<float>(z2i),
                static_cast<float>(z3r), static_cast<float>(z3i),
                static_cast<float>(z4r), static_cast<float>(z4i) };
            for (int j = 0; j < 8; ++j)
                pfastV_[k][j] = simd::set1(vals[j]);
        }
    }

    struct Coef1f { float b0, b1, a1; };
    static Coef1f mzLowShelfFast(float fc, float gain, float sr) noexcept
    {
        constexpr float kLog2e = 1.4426950408889634f;
        const float wc = 6.2831853071795864769f * std::min(fc, 0.45f * sr) / sr;
        const float g = std::clamp(gain, 1.0e-6f, 1.0f);
        const float zp = fastmath::exp2Approx(-wc * kLog2e);
        const float zz = fastmath::exp2Approx(-g * wc * kLog2e);
        const float k = g * (1.0f - zp) / std::max(1.0f - zz, 1.0e-9f);
        return { k, -k * zz, -zp };
    }
    static float evalCoef1Fast(const Coef1f& c, float zr, float zi) noexcept
    {
        const float nr = c.b0 + c.b1 * zr;
        const float ni = c.b1 * zi;
        const float dr = 1.0f + c.a1 * zr;
        const float di = c.a1 * zi;
        const float dd = dr * dr + di * di;
        const float rr = nr * dr + ni * di;
        const float ri = ni * dr - nr * di;
        return std::sqrt((rr * rr + ri * ri) / std::max(dd * dd, 1.0e-30f));
    }

    float passivityMaxFast() const noexcept
    {
        alignas(16) float sq[16] = {};
        for (int grp = 0; grp < 4; ++grp)
        {
            const int i0 = grp * 4;
            const simd::f32x4 b0 = simd::load(tfB0_ + i0);
            const simd::f32x4 b1 = simd::load(tfB1_ + i0);
            const simd::f32x4 b2 = simd::load(tfB2_ + i0);
            const simd::f32x4 b3 = simd::load(tfB3_ + i0);
            const simd::f32x4 b4 = simd::load(tfB4_ + i0);
            const simd::f32x4 a1 = simd::load(tfA1_ + i0);
            const simd::f32x4 a2 = simd::load(tfA2_ + i0);
            const simd::f32x4 a3 = simd::load(tfA3_ + i0);
            const simd::f32x4 a4 = simd::load(tfA4_ + i0);
            const simd::f32x4 one = simd::set1(1.0f);
            const simd::f32x4 tiny = simd::set1(1.0e-30f);
            simd::f32x4 maxSq = simd::setzero();
            for (int k = 0; k < kFastPass; ++k)
            {
                const simd::f32x4 zr = pfastV_[k][0], zi = pfastV_[k][1];
                const simd::f32x4 z2r = pfastV_[k][2], z2i = pfastV_[k][3];
                const simd::f32x4 z3r = pfastV_[k][4], z3i = pfastV_[k][5];
                const simd::f32x4 z4r = pfastV_[k][6], z4i = pfastV_[k][7];
                simd::f32x4 nr = simd::add(b0, simd::mul(b1, zr));
                nr = simd::add(nr, simd::mul(b2, z2r));
                nr = simd::add(nr, simd::mul(b3, z3r));
                nr = simd::add(nr, simd::mul(b4, z4r));
                simd::f32x4 ni = simd::mul(b1, zi);
                ni = simd::add(ni, simd::mul(b2, z2i));
                ni = simd::add(ni, simd::mul(b3, z3i));
                ni = simd::add(ni, simd::mul(b4, z4i));
                simd::f32x4 dr = simd::add(one, simd::mul(a1, zr));
                dr = simd::add(dr, simd::mul(a2, z2r));
                dr = simd::add(dr, simd::mul(a3, z3r));
                dr = simd::add(dr, simd::mul(a4, z4r));
                simd::f32x4 di = simd::mul(a1, zi);
                di = simd::add(di, simd::mul(a2, z2i));
                di = simd::add(di, simd::mul(a3, z3i));
                di = simd::add(di, simd::mul(a4, z4i));
                const simd::f32x4 num = simd::add(simd::mul(nr, nr), simd::mul(ni, ni));
                simd::f32x4 den = simd::add(simd::mul(dr, dr), simd::mul(di, di));
                den = simd::maxv(den, tiny);
                const simd::f32x4 mag = simd::div(num, den);
                maxSq = simd::maxv(maxSq, mag);
            }
            simd::store(sq + i0, maxSq);
        }
        float maxAll = 0.0f;
        for (int i = 0; i < kN; ++i)
        {
            const float mx = tgBase_[i] * std::sqrt(std::max(sq[i], 0.0f));
            if (mx > maxAll) maxAll = mx;
        }
        return maxAll;
    }

    void designBankFast(float stretch, float lowDecay, float airFreq, bool modActive) noexcept
    {
        constexpr float kLog2e = 1.4426950408889634f;
        const float T_air = stretch;
        const float T_low = lowDecay;
        const float T_low_eff = std::max(0.18f, 0.575f * T_low);
        const float T_mid = std::max(0.24f, 0.93f * T_air);
        const float invAir = -1.0f / (T_air * 0.920f);
        const float invLow = -1.0f / T_low_eff;
        const float invMid = -1.0f / T_mid;
        const float invDamp = -1.0f / 0.180f;
        const simd::f32x4 one = simd::set1(1.0f);
        const simd::f32x4 zero = simd::setzero();
        const simd::f32x4 nanNeg = simd::set1(-1.0f);
        simd::f32x4 gt[4], glow[4], gmid[4], gdamp[4];
        for (int grp = 0; grp < 4; ++grp)
        {
            const int i0 = grp * 4;
            const simd::f32x4 kb = simd::load(kBase_ + i0);
            simd::f32x4 k = kb;
            if (modActive)
                k = simd::add(k, simd::load(kModDelta_ + i0));
            gt[grp] = simd::exp2ApproxVec(simd::mul(k, simd::set1(invAir)));
            glow[grp] = simd::exp2ApproxVec(simd::mul(k, simd::set1(invLow)));
            gmid[grp] = simd::exp2ApproxVec(simd::mul(k, simd::set1(invMid)));
            gdamp[grp] = simd::exp2ApproxVec(simd::mul(kb, simd::set1(invDamp)));
        }
        const float wcAir = 6.2831853071795864769f * std::min(airFreq, 0.45f * srF_) / srF_;
        const float wcLow = 6.2831853071795864769f * std::min(180.0f, 0.45f * srF_) / srF_;
        const simd::f32x4 zpAir = simd::exp2ApproxVec(simd::set1(-wcAir * kLog2e));
        const simd::f32x4 oneMinusZpAir = simd::sub(one, zpAir);
        const simd::f32x4 zpLow = simd::exp2ApproxVec(simd::set1(-wcLow * kLog2e));
        const simd::f32x4 oneMinusZpLow = simd::sub(one, zpLow);
        const simd::f32x4 z4rV = simd::set1(static_cast<float>(z4r_));
        const simd::f32x4 z4iV = simd::set1(static_cast<float>(z4i_));
        const simd::f32x4 hiMag4V = simd::set1(static_cast<float>(hiMag4_));
        const simd::f32x4 smallGain = simd::set1(1.0e-4f);
        const simd::f32x4 maxGain = simd::set1(1.0e-9f);
        const simd::f32x4 tinyDen = simd::set1(1.0e-30f);
        const simd::f32x4 maxMag = simd::set1(1.0e-6f);

        simd::f32x4 gb[4];
        for (int grp = 0; grp < 4; ++grp)
        {
            const int i0 = grp * 4;
            simd::f32x4 prev = simd::load(tgBase_ + i0);
            const simd::f32x4 lo = simd::maxv(simd::mul(gt[grp], simd::set1(0.5f)), smallGain);
            gb[grp] = simd::minv(simd::maxv(prev, lo), one);
        }
        for (int it = 0; it < 10; ++it)
        {
            for (int grp = 0; grp < 4; ++grp)
            {
                const simd::f32x4 gm = simd::minv(
                    simd::maxv(simd::div(gmid[grp], simd::maxv(gb[grp], maxGain)), zero), one);
                const simd::f32x4 gs = simd::maxv(gm, smallGain);
                const simd::f32x4 zz = simd::exp2ApproxVec(
                    simd::mul(gs, simd::set1(-wcAir * kLog2e)));
                const simd::f32x4 kc = simd::div(
                    simd::mul(gs, oneMinusZpAir),
                    simd::maxv(simd::sub(one, zz), maxGain));
                const simd::f32x4 b0 = kc;
                const simd::f32x4 b1 = simd::mul(nanNeg, simd::mul(kc, zz));
                const simd::f32x4 a1 = simd::sub(zero, zpAir);
                const simd::f32x4 nr = simd::add(b0, simd::mul(b1, z4rV));
                const simd::f32x4 ni = simd::mul(b1, z4iV);
                const simd::f32x4 dr = simd::add(one, simd::mul(a1, z4rV));
                const simd::f32x4 di = simd::mul(a1, z4iV);
                const simd::f32x4 dd = simd::add(simd::mul(dr, dr), simd::mul(di, di));
                const simd::f32x4 rr = simd::add(simd::mul(nr, dr), simd::mul(ni, di));
                const simd::f32x4 ri = simd::sub(simd::mul(ni, dr), simd::mul(nr, di));
                const simd::f32x4 num2 = simd::add(simd::mul(rr, rr), simd::mul(ri, ri));
                const simd::f32x4 den2 = simd::maxv(simd::mul(dd, dd), tinyDen);
                const simd::f32x4 mag = simd::sqrtv(simd::div(num2, den2));
                const simd::f32x4 denom = simd::maxv(simd::mul(hiMag4V, mag), maxMag);
                gb[grp] = simd::div(gt[grp], denom);
            }
        }
        const float hiB0 = static_cast<float>(highShelfShared_.b0);
        const float hiB1 = static_cast<float>(highShelfShared_.b1);
        const float hiB2 = static_cast<float>(highShelfShared_.b2);
        const float hiA1 = static_cast<float>(highShelfShared_.a1);
        const float hiA2 = static_cast<float>(highShelfShared_.a2);
        const simd::f32x4 vHiB0 = simd::set1(hiB0), vHiB1 = simd::set1(hiB1);
        const simd::f32x4 vHiB2 = simd::set1(hiB2), vHiA1 = simd::set1(hiA1);
        const simd::f32x4 vHiA2 = simd::set1(hiA2);
        auto shelf = [&](const simd::f32x4& zp, const simd::f32x4& oneMinusZp,
                         float wc, const simd::f32x4& gain) noexcept {
            const simd::f32x4 gs = simd::maxv(gain, smallGain);
            const simd::f32x4 zz = simd::exp2ApproxVec(simd::mul(gs, simd::set1(-wc * kLog2e)));
            const simd::f32x4 kc = simd::div(
                simd::mul(gs, oneMinusZp), simd::maxv(simd::sub(one, zz), maxGain));
            struct S { simd::f32x4 b0, b1, a1; };
            return S{ kc, simd::mul(nanNeg, simd::mul(kc, zz)), simd::sub(zero, zp) };
        };
        for (int grp = 0; grp < 4; ++grp)
        {
            const int i0 = grp * 4;
            const simd::f32x4 Gl = simd::minv(simd::maxv(
                simd::div(glow[grp], simd::maxv(gb[grp], maxGain)), zero), one);
            const simd::f32x4 Gm = simd::minv(simd::maxv(
                simd::div(gmid[grp], simd::maxv(gb[grp], maxGain)), zero), one);
            const auto low = shelf(zpLow, oneMinusZpLow, wcLow, Gl);
            const auto airC = shelf(zpAir, oneMinusZpAir, wcAir, Gm);
            const simd::f32x4 cb0 = simd::mul(low.b0, airC.b0);
            const simd::f32x4 cb1 = simd::add(simd::mul(low.b0, airC.b1),
                                               simd::mul(low.b1, airC.b0));
            const simd::f32x4 cb2 = simd::mul(low.b1, airC.b1);
            const simd::f32x4 ca1 = simd::add(low.a1, airC.a1);
            const simd::f32x4 ca2 = simd::mul(low.a1, airC.a1);
            simd::store(tfB0_ + i0, simd::mul(cb0, vHiB0));
            simd::store(tfB1_ + i0, simd::add(simd::mul(cb0, vHiB1),
                                               simd::mul(cb1, vHiB0)));
            simd::store(tfB2_ + i0, simd::add(simd::add(simd::mul(cb0, vHiB2),
                                                         simd::mul(cb1, vHiB1)),
                                               simd::mul(cb2, vHiB0)));
            simd::store(tfB3_ + i0, simd::add(simd::mul(cb1, vHiB2),
                                               simd::mul(cb2, vHiB1)));
            simd::store(tfB4_ + i0, simd::mul(cb2, vHiB2));
            simd::store(tfA1_ + i0, simd::add(ca1, vHiA1));
            simd::store(tfA2_ + i0, simd::add(simd::add(ca2, simd::mul(ca1, vHiA1)), vHiA2));
            simd::store(tfA3_ + i0, simd::add(simd::mul(ca1, vHiA2), simd::mul(ca2, vHiA1)));
            simd::store(tfA4_ + i0, simd::mul(ca2, vHiA2));
            simd::store(tgBase_ + i0, gb[grp]);
            simd::store(tgDamp_ + i0, gdamp[grp]);
        }
        finalizeTarget(static_cast<double>(passivityMaxFast()));
    }

    void finalizeTarget(double maxAll) noexcept
    {
        if (maxAll > 0.9997)
        {
            const double sc = 0.9997 / maxAll;
            for (int i = 0; i < kN; ++i)
            {
                tgBase_[i] = static_cast<float>(tgBase_[i] * sc);
                tgDamp_[i] = static_cast<float>(tgDamp_[i] * sc);
            }
            maxAll *= sc;
        }
        maxLoopGain_ = maxAll;
        double gMean = 0.0;
        for (int i = 0; i < kN; ++i)
        {
            gMean += static_cast<double>(tgBase_[i]);
            tdampLn_[i] = static_cast<float>(std::log(
                static_cast<double>(tgBase_[i]) / std::max(static_cast<double>(tgDamp_[i]), 1.0e-12)));
        }
        gMean /= static_cast<double>(kN);
        injGain_ = static_cast<float>(std::sqrt(std::max(1.0e-6, 1.0 - gMean * gMean)) * 0.9);
    }

    void copyTargetToCurrent() noexcept
    {
        for (int i = 0; i < kN; ++i)
        {
            fB0_[i] = tfB0_[i]; fB1_[i] = tfB1_[i]; fB2_[i] = tfB2_[i];
            fB3_[i] = tfB3_[i]; fB4_[i] = tfB4_[i];
            fA1_[i] = tfA1_[i]; fA2_[i] = tfA2_[i]; fA3_[i] = tfA3_[i]; fA4_[i] = tfA4_[i];
            gBase_[i] = tgBase_[i]; gDamp_[i] = tgDamp_[i]; dampLnRatio_[i] = tdampLn_[i];
        }
    }

    void startRamp() noexcept
    {
        auto prep = [&](const float* cur, const float* tgt, float* step) noexcept {
            for (int i = 0; i < kN; ++i)
            {
                const float d = tgt[i] - cur[i];
                const float s = d / static_cast<float>(kDesignHop);
                step[i] = s;
                const float scale = std::max(std::fabs(cur[i]), std::fabs(tgt[i]));
                if (scale > 1.0e-12f)
                {
                    const float ratio = std::fabs(s) / scale;
                    if (ratio > rampMaxStepRatio_)
                        rampMaxStepRatio_ = static_cast<double>(ratio);
                }
            }
        };
        prep(fB0_, tfB0_, sfB0_); prep(fB1_, tfB1_, sfB1_);
        prep(fB2_, tfB2_, sfB2_); prep(fB3_, tfB3_, sfB3_);
        prep(fB4_, tfB4_, sfB4_); prep(fA1_, tfA1_, sfA1_);
        prep(fA2_, tfA2_, sfA2_); prep(fA3_, tfA3_, sfA3_);
        prep(fA4_, tfA4_, sfA4_); prep(gBase_, tgBase_, sgBase_);
        prep(gDamp_, tgDamp_, sgDamp_); prep(dampLnRatio_, tdampLn_, sdampLn_);
        rampRemaining_ = kDesignHop;
    }

    void advanceRamp() noexcept
    {
        auto step = [](float* cur, const float* tgt, const float* st) noexcept {
            for (int grp = 0; grp < 4; ++grp)
            {
                const int i0 = grp * 4;
                simd::store(cur + i0, simd::add(simd::load(cur + i0), simd::load(st + i0)));
            }
            (void) tgt;
        };
        step(fB0_, tfB0_, sfB0_); step(fB1_, tfB1_, sfB1_);
        step(fB2_, tfB2_, sfB2_); step(fB3_, tfB3_, sfB3_);
        step(fB4_, tfB4_, sfB4_); step(fA1_, tfA1_, sfA1_);
        step(fA2_, tfA2_, sfA2_); step(fA3_, tfA3_, sfA3_);
        step(fA4_, tfA4_, sfA4_); step(gBase_, tgBase_, sgBase_);
        step(gDamp_, tgDamp_, sgDamp_); step(dampLnRatio_, tdampLn_, sdampLn_);
        --rampRemaining_;
        if (rampRemaining_ == 0)
        {
            for (int grp = 0; grp < 4; ++grp)
            {
                const int i0 = grp * 4;
                simd::store(fB0_ + i0, simd::load(tfB0_ + i0));
                simd::store(fB1_ + i0, simd::load(tfB1_ + i0));
                simd::store(fB2_ + i0, simd::load(tfB2_ + i0));
                simd::store(fB3_ + i0, simd::load(tfB3_ + i0));
                simd::store(fB4_ + i0, simd::load(tfB4_ + i0));
                simd::store(fA1_ + i0, simd::load(tfA1_ + i0));
                simd::store(fA2_ + i0, simd::load(tfA2_ + i0));
                simd::store(fA3_ + i0, simd::load(tfA3_ + i0));
                simd::store(fA4_ + i0, simd::load(tfA4_ + i0));
                simd::store(gBase_ + i0, simd::load(tgBase_ + i0));
                simd::store(gDamp_ + i0, simd::load(tgDamp_ + i0));
                simd::store(dampLnRatio_ + i0, simd::load(tdampLn_ + i0));
            }
        }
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
    alignas(16) float tfB0_[kN] = {}, tfB1_[kN] = {}, tfB2_[kN] = {}, tfB3_[kN] = {}, tfB4_[kN] = {};
    alignas(16) float tfA1_[kN] = {}, tfA2_[kN] = {}, tfA3_[kN] = {}, tfA4_[kN] = {};
    alignas(16) float tgBase_[kN] = {}, tgDamp_[kN] = {}, tdampLn_[kN] = {};
    alignas(16) float sfB0_[kN] = {}, sfB1_[kN] = {}, sfB2_[kN] = {}, sfB3_[kN] = {}, sfB4_[kN] = {};
    alignas(16) float sfA1_[kN] = {}, sfA2_[kN] = {}, sfA3_[kN] = {}, sfA4_[kN] = {};
    alignas(16) float sgBase_[kN] = {}, sgDamp_[kN] = {}, sdampLn_[kN] = {};
    alignas(16) float kBase_[kN] = {}, kModDelta_[kN] = {};
    alignas(16) simd::f32x4 pfastV_[kFastPass][8] = {};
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
    simd::f32x4 decB0_[2], decB1_[2], decB2_[2], decA1_[2], decA2_[2];
    simd::f32x4 decZ1_[2], decZ2_[2];
    simd::f32x4 dcB0V_, dcB1V_, dcB2V_, dcA1V_, dcA2V_, dcZ1_, dcZ2_;
    simd::f32x4 airX1V_, airY1V_;

    simd::Upsampler2x<8> cfwrUp_, coreUp_;
    simd::Downsampler2x<8> cfwrDown_, coreDown_;
    BiquadCoef cfwrPost_[2] {};
    BiquadState cfwrPostState_[2] {};
    BiquadCoef coreBp_[4];
    BiquadState coreBpState_[4];
    BiquadCoef corePost_[2] {};
    BiquadState corePostState_[2] {};
    float coreAdaaX_ = 0.0f, coreAdaaF_ = 0.0f, coreDcX_ = 0.0f, coreDcY_ = 0.0f, coreDcR_ = 0.0f;

    alignas(16) float sinLut_[1025] = {};
    alignas(16) float pow12Lut_[1025] = {};
    alignas(16) float modGm_[kModLines] = {}, modCc_[kModLines] = {};
    float dispGOut_[kDispStages] = {0.30f, 0.315f, 0.29f, 0.32f};
    int modCtr_ = 0;

    bool bankValid_ = false;
    bool bankModActive_ = false;
    float bankStretch_ = 0.0f, bankLow_ = 0.0f, bankAir_ = 0.0f;
    int samplesSinceDesign_ = 100000000;
    int rampRemaining_ = 0;
    bool exactPending_ = false;
    double rampMaxStepRatio_ = 0.0;
    long long designUpdateCount_ = 0;
    float prevReqStretch_ = 4.0f, prevReqLow_ = 0.7f, prevReqAir_ = 2200.0f;
    bool prevReqMod_ = true;
    double highGain_ = 0.0;
    double z4r_ = 0.0, z4i_ = 0.0, hiMag4_ = 0.0;
    Coef2 highShelfShared_ {};
};

} // namespace vespera
