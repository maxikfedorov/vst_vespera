// VESPERA - ML Harmony Brain (Iteration 3B, pure C++20 / SSE2, no JUCE / RT allocations).
// Sidechain: mid -> 4th-order decimator -> 48-bin complex VQT -> 50 features @100 Hz
// -> VesperaHarmNet (9222 params decoded once in prepare()) -> 24-state Temperley HMM
// with entropy/flat-fit gate -> g_str[12] + chord-change damper gate + telemetry.
#pragma once

#include "parameter_registry.h"
#include "vespera_harmnet_weights.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace vespera
{

struct alignas(64) HarmonyTelemetry
{
    float chroma[12];        // raw ML c_hat
    float g_str[12];         // final string weights
    float key_major[12];     // summed major-key posterior by tonic pc
    float key_minor[12];     // summed minor-key posterior by tonic pc
    float entropy;           // normalized H_t
    float w_key;             // key pull weight
    float p_chg;             // raw chord-change probability
    float damper_gate;       // 0..1 damper envelope
    int32_t key_index;       // 0..23
    uint32_t frame_counter;  // emitted frames
    uint8_t harmony_mode;    // 0 RAW / 1 ADAPT / 2 LOCK
    uint8_t scale_bias;      // 0..3
    uint8_t flags;           // bit0: trigger, bit1: valid
    uint8_t reserved;
    float pad[4];
};

static_assert(sizeof(HarmonyTelemetry) % 64 == 0, "HarmonyTelemetry must be 64-byte aligned size");

class HarmonyBrain
{
public:
    static constexpr int kNumBins = 48;
    static constexpr int kNumFeatures = 50;
    static constexpr int kNumStates = 24;
    static constexpr int kNumParams = harmnet::kNumParams; // 9222
    static constexpr int kNumLogits = 14;
    static constexpr int kRingDec = 2048;
    static constexpr int kHistFrames = 32;

    struct FrameView
    {
        const float* features;
        const float* logits;
        float voicing;
        const HarmonyTelemetry* telemetry;
    };
    using FrameCallback = void (*)(void*, const FrameView&);

    HarmonyBrain() = default;

    void prepare(double sampleRate) noexcept
    {
        sr_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
        D_ = std::max(1, static_cast<int>(std::lround(sr_ / 6000.0)));
        fsDec_ = sr_ / static_cast<double>(D_);
        hop_ = std::max(1, static_cast<int>(std::lround(fsDec_ / 100.0)));
        frameRate_ = fsDec_ / static_cast<double>(hop_);
        dt_ = 1.0 / frameRate_;

        buildDecimator();
        buildVqt();
        buildHmmTables();
        decodeWeights();
        reset();
    }

    void reset() noexcept
    {
        inCount_ = 0;
        decCount_ = 0;
        hopCount_ = 0;
        decRingPos_ = 0;
        blockSumSq_ = 0.0;
        sosState_[0][0] = sosState_[0][1] = 0.0;
        sosState_[1][0] = sosState_[1][1] = 0.0;
        for (int k = 0; k < kNumBins; ++k)
        {
            vqtRe_[k] = 0.0;
            vqtIm_[k] = 0.0;
            prevMag_[k] = 0.0f;
        }
        std::memset(decRing_, 0, sizeof(decRing_));
        std::memset(chromaHist_, 0, sizeof(chromaHist_));
        histPos_ = 0;
        frameIndex_ = 0;
        for (int k = 0; k < kNumStates; ++k)
            post_[k] = 1.0 / static_cast<double>(kNumStates);
        flatState_ = 0.0;
        hasLocked_ = false;
        lockCount_ = 0;
        for (int pc = 0; pc < 12; ++pc)
        {
            lockedChroma_[pc] = 0.0f;
            lockAcc_[pc] = 0.0f;
        }
        lastTrigFrame_ = -1000000;
        holdLeft_ = 0;
        damperState_ = 0.0;
        triggerTime_ = -1.0f;
        triggerFlag_ = 0;
        std::memset(&telemetry_, 0, sizeof(telemetry_));
        for (int i = 0; i < kNumFeatures; ++i)
            lastFeatures_[i] = 0.0f;
        for (int i = 0; i < kNumLogits; ++i)
            lastLogits_[i] = 0.0f;
        lastVoicing_ = 0.0f;
        for (float& g : grState_)
            g = 0.0f;
    }

    void setFrameCallback(FrameCallback cb, void* user) noexcept
    {
        callback_ = cb;
        callbackUser_ = user;
    }

    void setLockedChroma(const float* chroma12) noexcept
    {
        if (chroma12 == nullptr)
            return;
        for (int i = 0; i < 12; ++i)
            lockedChroma_[i] = chroma12[i];
        hasLocked_ = true;
        lockCount_ = 4;
    }

    const HarmonyTelemetry& telemetry() const noexcept { return telemetry_; }
    const float* lastFeatures() const noexcept { return lastFeatures_; }
    const float* lastLogits() const noexcept { return lastLogits_; }
    float lastVoicing() const noexcept { return lastVoicing_; }
    uint32_t frameCounter() const noexcept { return telemetry_.frame_counter; }
    float lastTriggerTime() const noexcept { return triggerTime_; }
    double frameRate() const noexcept { return frameRate_; }
    int decimationFactor() const noexcept { return D_; }

    void processBlock(const float* L, const float* R, int n, const ParameterSnapshot& s) noexcept
    {
        if (L == nullptr || n <= 0)
            return;
        if (R == nullptr)
        {
            for (int i = 0; i < n; ++i)
                processSample(L[i], s);
        }
        else
        {
            for (int i = 0; i < n; ++i)
                processSample(0.5f * (L[i] + R[i]), s);
        }
    }

    void processSample(float mid, const ParameterSnapshot& s) noexcept
    {
        // 4th-order Butterworth anti-alias LPF (2 biquads, Direct Form II transposed).
        double x = static_cast<double>(mid);
        for (int sec = 0; sec < 2; ++sec)
        {
            const double y = sosB_[sec][0] * x + sosState_[sec][0];
            sosState_[sec][0] = sosB_[sec][1] * x - sosA_[sec][1] * y + sosState_[sec][1];
            sosState_[sec][1] = sosB_[sec][2] * x - sosA_[sec][2] * y;
            x = y;
        }
        const int phase = inCount_ % D_;
        ++inCount_;
        if (phase == 0)
            pushDecimated(x, s);
    }

private:
    void buildDecimator() noexcept
    {
        const double fc = std::min(2200.0, 0.45 * fsDec_);
        const double pi = 3.14159265358979323846;
        const double om = 2.0 * std::tan(pi * fc / sr_);
        // Analog Butterworth order-4 poles paired as (0,3) and (1,2).
        double zr[2], zi[2];
        for (int pair = 0; pair < 2; ++pair)
        {
            const int k = pair; // analog pole index 0 and 1
            const double ang = pi * static_cast<double>(2 * k + 5) / 8.0;
            const double srp = om * std::cos(ang);
            const double sip = om * std::sin(ang);
            const double nr = 2.0 + srp;
            const double ni = sip;
            const double dr = 2.0 - srp;
            const double di = -sip;
            const double den = dr * dr + di * di;
            zr[pair] = (nr * dr + ni * di) / den;
            zi[pair] = (ni * dr - nr * di) / den;
        }
        double a1[2], a2[2];
        for (int pair = 0; pair < 2; ++pair)
        {
            a1[pair] = -2.0 * zr[pair];
            a2[pair] = zr[pair] * zr[pair] + zi[pair] * zi[pair];
        }
        const double dc1 = 1.0 + a1[0] + a2[0];
        const double dc2 = 1.0 + a1[1] + a2[1];
        const double g = dc1 * dc2 / 16.0;
        sosB_[0][0] = g;
        sosB_[0][1] = 2.0 * g;
        sosB_[0][2] = g;
        sosA_[0][0] = 1.0;
        sosA_[0][1] = a1[0];
        sosA_[0][2] = a2[0];
        sosB_[1][0] = 1.0;
        sosB_[1][1] = 2.0;
        sosB_[1][2] = 1.0;
        sosA_[1][0] = 1.0;
        sosA_[1][1] = a1[1];
        sosA_[1][2] = a2[1];
    }

    void buildVqt() noexcept
    {
        const double pi = 3.14159265358979323846;
        for (int k = 0; k < kNumBins; ++k)
        {
            const int midi = 36 + k;
            const double freq = 440.0 * std::pow(2.0, (static_cast<double>(midi) - 69.0) / 12.0);
            const double bw = freq / 16.82 + 14.0;
            const double r = std::exp(-pi * bw / fsDec_);
            const double ph = 2.0 * pi * freq / fsDec_;
            vqtARe_[k] = r * std::cos(ph);
            vqtAIm_[k] = r * std::sin(ph);
            vqtInputGain_[k] = 1.0 - r;
            vqtFreq_[k] = freq;
        }
    }

    static void buildProfiles(double out[24][12], const double* base, int mode) noexcept
    {
        // mode 0: rotated major/minor pair, centered and L2 normalised.
        for (int st = 0; st < 24; ++st)
        {
            const int isMinor = st >= 12 ? 1 : 0;
            const int root = st % 12;
            double mean = 0.0;
            for (int pc = 0; pc < 12; ++pc)
            {
                const int src = (pc - root + 12) % 12;
                double v = 0.0;
                if (isMinor == 0)
                    v = base[src];
                else
                    v = base[12 + src];
                out[st][pc] = v;
                mean += v;
            }
            mean /= 12.0;
            double nrm = 0.0;
            for (int pc = 0; pc < 12; ++pc)
            {
                out[st][pc] -= mean;
                nrm += out[st][pc] * out[st][pc];
            }
            nrm = std::sqrt(nrm) + 1.0e-12;
            for (int pc = 0; pc < 12; ++pc)
                out[st][pc] /= nrm;
        }
    }

    static void buildMaskSet(double out[24][12], const double major[12], const double minor[12]) noexcept
    {
        for (int st = 0; st < 24; ++st)
        {
            const int root = st % 12;
            for (int pc = 0; pc < 12; ++pc)
            {
                const int src = (pc - root + 12) % 12;
                out[st][pc] = (st < 12) ? major[src] : minor[src];
            }
        }
    }

    void buildHmmTables() noexcept
    {
        const double temperleyMajor[12] = {5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0};
        const double temperleyMinor[12] = {5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0};
        const double majorScale[12] = {1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 0, 1};
        const double minorScale[12] = {1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0};
        const double phrygianScale[12] = {1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0};
        const double darkProfile[12] = {5.0, 3.0, 2.0, 4.0, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.8, 3.5};
        double mmBase[24];
        for (int i = 0; i < 12; ++i)
        {
            mmBase[i] = majorScale[i] + 0.05;
            mmBase[12 + i] = minorScale[i] + 0.05;
        }
        double darkBase[24];
        for (int i = 0; i < 12; ++i)
        {
            darkBase[i] = darkProfile[i];
            darkBase[12 + i] = temperleyMinor[i];
        }
        {
            double base[24];
            for (int i = 0; i < 12; ++i)
            {
                base[i] = temperleyMajor[i];
                base[12 + i] = temperleyMinor[i];
            }
            buildProfiles(profiles_[0], base, 0);
        }
        buildProfiles(profiles_[1], mmBase, 0);
        buildProfiles(profiles_[2], darkBase, 0);
        for (int st = 0; st < 24; ++st)
            for (int pc = 0; pc < 12; ++pc)
                profiles_[3][st][pc] = 1.0 / 12.0;

        buildMaskSet(masks_[0], majorScale, minorScale);
        buildMaskSet(masks_[1], majorScale, minorScale);
        buildMaskSet(masks_[2], phrygianScale, minorScale);
        for (int st = 0; st < 24; ++st)
            for (int pc = 0; pc < 12; ++pc)
                masks_[3][st][pc] = 0.5;
        // Chromatic profiles are not centered; corr is bypassed in the tracker.

        const double pMod = 0.002;
        for (int k = 0; k < 24; ++k)
        {
            for (int c = 0; c < 24; ++c)
                trans_[k][c] = 0.0;
            trans_[k][k] += 1.0 - pMod;
            int cand[4];
            if (k < 12)
            {
                const int root = k;
                cand[0] = (root + 7) % 12;
                cand[1] = (root + 5) % 12;
                cand[2] = 12 + root;
                cand[3] = 12 + ((root + 9) % 12);
            }
            else
            {
                const int root = k - 12;
                cand[0] = (root + 7) % 12;
                cand[1] = (root + 5) % 12;
                cand[2] = root;
                cand[3] = (root + 9) % 12;
            }
            const double share = 0.5 * pMod / 4.0;
            for (int j = 0; j < 4; ++j)
                trans_[k][cand[j]] += share;
            const double rem = pMod - share * 4.0;
            if (rem > 0.0)
                for (int c = 0; c < 24; ++c)
                    trans_[k][c] += rem / 24.0;
        }
        for (int k = 0; k < 24; ++k)
        {
            double sum = 0.0;
            for (int c = 0; c < 24; ++c)
                sum += trans_[k][c];
            for (int c = 0; c < 24; ++c)
                trans_[k][c] /= sum;
        }
    }

    static int b64Value(char c) noexcept
    {
        if (c >= 'A' && c <= 'Z') return c - 'A';
        if (c >= 'a' && c <= 'z') return c - 'a' + 26;
        if (c >= '0' && c <= '9') return c - '0' + 52;
        if (c == '+') return 62;
        if (c == '/') return 63;
        return -1;
    }

    void decodeWeights() noexcept
    {
        unsigned char raw[harmnet::kRawBytes];
        const char* p = nullptr;
        int partIdx = 0;
        int state = 0;
        uint32_t acc = 0;
        int outIdx = 0;
        while (outIdx < harmnet::kRawBytes)
        {
            if (p == nullptr || *p == '\0')
            {
                if (partIdx >= harmnet::kWeightsBase64PartCount)
                    break;
                p = harmnet::kWeightsBase64Parts[partIdx++];
            }
            const char c = *p++;
            const int v = b64Value(c);
            if (v < 0)
                continue;
            acc = (acc << 6) | static_cast<uint32_t>(v);
            state += 6;
            if (state >= 8)
            {
                state -= 8;
                raw[outIdx++] = static_cast<unsigned char>((acc >> state) & 0xFFu);
            }
        }
        for (int i = outIdx; i < harmnet::kRawBytes; ++i)
            raw[i] = 0;
        // little-endian float32 decode
        for (int i = 0; i < kNumParams; ++i)
        {
            const uint32_t bits = static_cast<uint32_t>(raw[i * 4]) |
                                  (static_cast<uint32_t>(raw[i * 4 + 1]) << 8) |
                                  (static_cast<uint32_t>(raw[i * 4 + 2]) << 16) |
                                  (static_cast<uint32_t>(raw[i * 4 + 3]) << 24);
            float f = 0.0f;
            std::memcpy(&f, &bits, sizeof(float));
            weights_[i] = f;
        }
    }

    void pushDecimated(double x, const ParameterSnapshot& s) noexcept
    {
        ++decCount_;
        decRing_[decRingPos_] = x;
        decRingPos_ = (decRingPos_ + 1) & (kRingDec - 1);
        blockSumSq_ += x * x;

        // 48 complex single-pole VQT resonators (double precision for parity).
        // Split complex update and magnitude pass so SSE2 can vectorize the MACs.
        for (int k = 0; k < kNumBins; ++k)
        {
            const double re = vqtRe_[k];
            const double im = vqtIm_[k];
            vqtRe_[k] = vqtARe_[k] * re - vqtAIm_[k] * im + vqtInputGain_[k] * x;
            vqtIm_[k] = vqtARe_[k] * im + vqtAIm_[k] * re;
        }
        for (int k = 0; k < kNumBins; ++k)
        {
            const double nr = vqtRe_[k];
            const double ni = vqtIm_[k];
            magNow_[k] = static_cast<float>(std::sqrt(nr * nr + ni * ni));
        }
        ++hopCount_;
        if (hopCount_ >= hop_)
        {
            hopCount_ = 0;
            emitFrame(s);
        }
    }

    void emitFrame(const ParameterSnapshot& s) noexcept
    {
        // 50 features: u = ln(1+10|z|), flux, rms.
        float fluxSum = 0.0f;
        for (int k = 0; k < kNumBins; ++k)
        {
            const float m = magNow_[k];
            lastFeatures_[k] = static_cast<float>(std::log(1.0 + 10.0 * static_cast<double>(m)));
            const float d = m - prevMag_[k];
            if (d > 0.0f)
                fluxSum += d;
            prevMag_[k] = m;
        }
        float flux = 10.0f * (fluxSum / static_cast<float>(kNumBins));
        if (flux > 20.0f)
            flux = 20.0f;
        float rms = static_cast<float>(5.0 * std::sqrt(blockSumSq_ / static_cast<double>(hop_) + 1.0e-20));
        if (rms > 20.0f)
            rms = 20.0f;
        blockSumSq_ = 0.0;
        lastFeatures_[48] = flux;
        lastFeatures_[49] = rms;

        runHarmNet(lastFeatures_, lastLogits_);
        const float pChg = sigmoidf(lastLogits_[12]);
        const float voicing = sigmoidf(lastLogits_[13]);
        lastVoicing_ = voicing;
        float cHat[12];
        for (int i = 0; i < 12; ++i)
            cHat[i] = sigmoidf(lastLogits_[i]);

        updateTrackerAndDamper(cHat, pChg, voicing, s);

        telemetry_.frame_counter += 1;
        const float tSec = static_cast<float>(static_cast<double>(decCount_) / fsDec_);
        (void) tSec;
        if (callback_ != nullptr)
        {
            FrameView view;
            view.features = lastFeatures_;
            view.logits = lastLogits_;
            view.voicing = lastVoicing_;
            view.telemetry = &telemetry_;
            callback_(callbackUser_, view);
        }
        ++frameIndex_;
    }

    static inline float sigmoidf(float x) noexcept
    {
        if (x < -30.0f) x = -30.0f;
        if (x > 30.0f) x = 30.0f;
        return 1.0f / (1.0f + std::exp(-x));
    }

    void runHarmNet(const float* feat, float* logits) noexcept
    {
        float x[48];
        for (int i = 0; i < 48; ++i)
            x[i] = feat[i] * 8.0f;

        const float* convW = weights_ + 0;
        const float* convB = weights_ + 156;
        const float* octW = weights_ + 168;
        const float* octB = weights_ + 936;
        const float* cirW = weights_ + 952;
        const float* cirB = weights_ + 1592;
        const float* denseW = weights_ + 1600;
        const float* denseB = weights_ + 4736;
        const float* gruWih = weights_ + 4768;
        const float* gruWhh = weights_ + 7072;
        const float* gruB = weights_ + 8800;
        const float* headW = weights_ + 8872;
        const float* headB = weights_ + 9208;

        // (1) Pitch Conv1D k=13 pad=6, 12 channels, LeakyReLU, mean over channels.
        float pooled[48];
        for (int i = 0; i < 48; ++i)
        {
            float sumCh = 0.0f;
            for (int o = 0; o < 12; ++o)
            {
                float acc = convB[o];
                const float* w = convW + o * 13;
                for (int k = 0; k < 13; ++k)
                {
                    const int idx = i + k - 6;
                    if (idx >= 0 && idx < 48)
                        acc += w[k] * x[idx];
                }
                sumCh += (acc > 0.0f) ? acc : 0.1f * acc;
            }
            pooled[i] = sumCh * (1.0f / 12.0f);
        }

        // (2) Octave-folded projection: (4 oct x 12 pc) -> 16 channels.
        float oct[16][12];
        for (int c = 0; c < 16; ++c)
        {
            for (int pc = 0; pc < 12; ++pc)
            {
                float acc = octB[c];
                const float* w = octW + (c * 12 + pc) * 4;
                for (int o = 0; o < 4; ++o)
                    acc += w[o] * pooled[o * 12 + pc];
                oct[c][pc] = (acc > 0.0f) ? acc : 0.1f * acc;
            }
        }

        // (3) Pitch-circular Conv1D k=5, 16 -> 8 channels, LeakyReLU.
        float cir[8][12];
        for (int o = 0; o < 8; ++o)
        {
            for (int pc = 0; pc < 12; ++pc)
            {
                float acc = cirB[o];
                for (int c = 0; c < 16; ++c)
                {
                    const float* w = cirW + (o * 16 + c) * 5;
                    for (int k = 0; k < 5; ++k)
                    {
                        int src = pc + k - 2;
                        src = (src % 12 + 12) % 12;
                        acc += w[k] * oct[c][src];
                    }
                }
                cir[o][pc] = (acc > 0.0f) ? acc : 0.1f * acc;
            }
        }

        // (4) Dense 98 -> 32, ReLU.
        float din[98];
        for (int o = 0; o < 8; ++o)
            for (int pc = 0; pc < 12; ++pc)
                din[o * 12 + pc] = cir[o][pc];
        din[96] = feat[48];
        din[97] = feat[49];
        float dense[32];
        for (int o = 0; o < 32; ++o)
        {
            float acc = denseB[o];
            const float* w = denseW + o * 98;
            for (int j = 0; j < 98; ++j)
                acc += w[j] * din[j];
            dense[o] = (acc > 0.0f) ? acc : 0.0f;
        }

        // (5) Causal Tiny GRU 32 -> 24, gate order [r,z,n], separate biases.
        float xproj[72];
        for (int j = 0; j < 72; ++j)
        {
            float acc = gruB[j];
            const float* w = gruWih + j * 32;
            for (int i = 0; i < 32; ++i)
                acc += w[i] * dense[i];
            xproj[j] = acc;
        }
        float hp[72];
        for (int j = 0; j < 72; ++j)
        {
            float acc = 0.0f;
            const float* w = gruWhh + j * 24;
            for (int i = 0; i < 24; ++i)
                acc += w[i] * grState_[i];
            hp[j] = acc;
        }
        float newState[24];
        for (int u = 0; u < 24; ++u)
        {
            const float r = sigmoidf(xproj[u] + hp[u]);
            const float z = sigmoidf(xproj[24 + u] + hp[24 + u]);
            const float n = std::tanh(xproj[48 + u] + r * hp[48 + u]);
            newState[u] = (1.0f - z) * n + z * grState_[u];
        }
        for (int u = 0; u < 24; ++u)
            grState_[u] = newState[u];

        // (6) Head 24 -> 14.
        for (int o = 0; o < 14; ++o)
        {
            float acc = headB[o];
            const float* w = headW + o * 24;
            for (int i = 0; i < 24; ++i)
                acc += w[i] * grState_[i];
            logits[o] = acc;
        }
    }

    bool monophonicGate(float relax = 0.0f) noexcept
    {
        const int win = std::min(decCount_, std::min(kRingDec - 1,
            static_cast<int>(std::lround(0.14 * fsDec_))));
        if (win < 32)
            return false;
        double seg[1024];
        if (win > 1024)
            return false;
        const int start = (decRingPos_ - win) & (kRingDec - 1);
        double mean = 0.0;
        for (int j = 0; j < win; ++j)
        {
            seg[j] = decRing_[(start + j) & (kRingDec - 1)];
            mean += seg[j];
        }
        mean /= static_cast<double>(win);
        double energy = 0.0;
        for (int j = 0; j < win; ++j)
        {
            seg[j] -= mean;
            energy += seg[j] * seg[j];
        }
        if (energy < 1.0e-18)
            return true;
        const int minLag = std::max(1, static_cast<int>(fsDec_ / 500.0));
        const int maxLag = std::min(win / 2, static_cast<int>(fsDec_ / 50.0));
        if (maxLag <= minLag + 1)
            return false;

        // Normalised autocorrelation peak and YIN CMNDF minimum.
        double prefix[1025];
        prefix[0] = 0.0;
        for (int j = 0; j < win; ++j)
            prefix[j + 1] = prefix[j] + seg[j] * seg[j];
        double bestAcf = -1.0;
        double d[256];
        const int maxLagCap = std::min(maxLag, 255);
        for (int tau = 1; tau <= maxLagCap; ++tau)
        {
            double ac = 0.0;
            for (int j = 0; j < win - tau; ++j)
                ac += seg[j] * seg[j + tau];
            if (tau >= minLag)
            {
                const double a = ac / energy;
                if (a > bestAcf)
                    bestAcf = a;
            }
            const double e0 = prefix[win - tau];
            const double e1 = prefix[win] - prefix[tau];
            d[tau] = e0 + e1 - 2.0 * ac;
        }
        double cum = 0.0;
        double bestYin = 1.0e9;
        for (int tau = 1; tau <= maxLagCap; ++tau)
        {
            cum += d[tau];
            if (tau >= minLag)
            {
                const double cmndf = (d[tau] * static_cast<double>(tau)) /
                                     (cum + 1.0e-18);
                if (cmndf < bestYin)
                    bestYin = cmndf;
            }
        }
        // Single-note melody has high periodicity (high ACF / low YIN).
        // Above ADV_ML_CHORD_SENS=60% the monophony guard smoothly tightens,
        // letting dense chord changes through without changing default 60% behavior.
        const double r = static_cast<double>(std::clamp(relax, 0.0f, 1.0f));
        return (bestAcf > (0.37 + 0.45 * r)) || (bestYin < (0.40 - 0.25 * r));
    }

    bool harmonicShiftOk(const float* cHat, float relax = 0.0f) noexcept
    {
        int nValid = 0;
        double before[12];
        for (int i = 0; i < 12; ++i)
            before[i] = 0.0;
        for (int lag = 8; lag <= 25; ++lag)
        {
            const int idx = frameIndex_ - lag;
            if (idx < 0)
                continue;
            const int slot = ((histPos_ - lag) % kHistFrames + kHistFrames) % kHistFrames;
            for (int i = 0; i < 12; ++i)
                before[i] += chromaHist_[slot][i];
            ++nValid;
        }
        if (nValid > 0)
        {
            for (int i = 0; i < 12; ++i)
                before[i] /= static_cast<double>(nValid);
        }
        else if (frameIndex_ > 0)
        {
            const int slot = ((histPos_ - 1) % kHistFrames + kHistFrames) % kHistFrames;
            for (int i = 0; i < 12; ++i)
                before[i] = chromaHist_[slot][i];
        }
        else
        {
            for (int i = 0; i < 12; ++i)
                before[i] = cHat[i];
        }
        double l1 = 0.0;
        double dot = 0.0, na = 0.0, nb = 0.0;
        int active = 0;
        for (int i = 0; i < 12; ++i)
        {
            const double cur = cHat[i];
            const double b = before[i];
            l1 += std::fabs(cur - b);
            dot += cur * b;
            na += cur * cur;
            nb += b * b;
            if (cur > 0.25)
                ++active;
        }
        const double cos = dot / (std::sqrt(na * nb) + 1.0e-9);
        const double actFrac = static_cast<double>(active) / 12.0;
        const double r = static_cast<double>(std::clamp(relax, 0.0f, 1.0f));
        return (l1 >= (0.60 - 0.28 * r)) && (cos <= (0.98 + 0.019 * r)) &&
               (actFrac >= (0.68 - 0.28 * r));
    }

    void updateTrackerAndDamper(const float* cHat, float pChg, float voicing,
                                const ParameterSnapshot& s) noexcept
    {
        const int scaleBias = std::clamp(s.choice(Param::ADV_ML_SCALE_BIAS), 0, 3);
        const int profSet = (scaleBias == 1) ? 3 : ((scaleBias == 2) ? 1 : ((scaleBias == 3) ? 2 : 0));
        const int maskSet = profSet;
        const double guard = std::clamp(static_cast<double>(s[Param::ADV_ML_ENTROPY_GUARD]) / 100.0, 0.0, 1.0);
        const double adaptSpeed = std::max(static_cast<double>(s[Param::ADV_ML_ADAPT_SPEED]), 0.1);
        const double adaptDepth = std::clamp(static_cast<double>(s[Param::ADV_ML_ADAPT_DEPTH]) / 100.0, 0.0, 1.0);
        const float chordSens = s[Param::ADV_ML_CHORD_SENS];
        const float thetaChg = std::clamp(1.04f - 0.30f * std::clamp(chordSens / 100.0f, 0.0f, 1.0f),
                                          0.50f, 0.99f);
        const int holdFrames = std::max(1, static_cast<int>(std::lround(
            static_cast<double>(s[Param::ADV_ML_DAMPER_HOLD_MS]) * 0.001 * frameRate_)));
        const int refrFrames = static_cast<int>(std::lround(0.180 * frameRate_));
        const double attackFrames = std::max(1.0, 0.015 * frameRate_);
        const double releaseFrames = std::max(1.0, 0.100 * frameRate_);
        const double gamma = std::exp(-dt_ / adaptSpeed);

        // Predict with transition + forgetting.
        double pPred[24];
        for (int k = 0; k < 24; ++k)
        {
            double acc = 0.0;
            for (int c = 0; c < 24; ++c)
                acc += trans_[k][c] * post_[c];
            pPred[k] = acc;
        }
        double sum = 0.0;
        for (int k = 0; k < 24; ++k)
        {
            pPred[k] = std::pow(std::max(pPred[k], 1.0e-12), gamma);
            sum += pPred[k];
        }
        const double invSum = 1.0 / std::max(sum, 1.0e-12);
        for (int k = 0; k < 24; ++k)
            pPred[k] *= invSum;

        // Pearson correlation against key profiles and diatonic mask score.
        double cm = 0.0;
        for (int i = 0; i < 12; ++i)
            cm += cHat[i];
        cm /= 12.0;
        double cc[12];
        double cnorm = 0.0;
        for (int i = 0; i < 12; ++i)
        {
            cc[i] = cHat[i] - cm;
            cnorm += cc[i] * cc[i];
        }
        cnorm = std::sqrt(cnorm);

        double fracActive = 0.0;
        for (int i = 0; i < 12; ++i)
            if (cHat[i] > 0.25f)
                fracActive += 1.0;
        fracActive /= 12.0;
        flatState_ += 0.35 * (fracActive - flatState_);
        const double flatFit = std::clamp((0.58 - flatState_) / 0.10, 0.0, 1.0);

        double maxCorr = 0.0;
        double ell[24];
        for (int k = 0; k < 24; ++k)
            ell[k] = 0.0;
        if (cnorm > 1.0e-9 && scaleBias != 1)
        {
            double corr[24];
            double best = -1.0e9;
            for (int k = 0; k < 24; ++k)
            {
                double dot = 0.0;
                for (int i = 0; i < 12; ++i)
                    dot += profiles_[profSet][k][i] * cc[i];
                corr[k] = dot / (cnorm + 1.0e-12);
                if (corr[k] > best)
                    best = corr[k];
            }
            maxCorr = best;
            double maskScore[24];
            double meanMask = 0.0;
            for (int k = 0; k < 24; ++k)
            {
                double acc = 0.0;
                for (int i = 0; i < 12; ++i)
                    acc += masks_[maskSet][k][i] * cHat[i];
                maskScore[k] = acc;
                meanMask += acc;
            }
            meanMask = meanMask / 24.0 + 1.0e-9;
            for (int k = 0; k < 24; ++k)
            {
                const double ms = maskScore[k] / meanMask;
                ell[k] = 1.6 * (corr[k] - 0.35) + 0.35 * (ms - 1.0);
            }
        }

        // Bayesian update with likelihood temperature 0.35.
        double pt[24];
        double logits[24];
        double maxLog = -1.0e30;
        const double v = static_cast<double>(voicing);
        for (int k = 0; k < 24; ++k)
        {
            logits[k] = std::log(std::max(pPred[k], 1.0e-12)) + v * 0.35 * ell[k];
            if (logits[k] > maxLog)
                maxLog = logits[k];
        }
        sum = 0.0;
        for (int k = 0; k < 24; ++k)
        {
            pt[k] = std::exp(logits[k] - maxLog);
            sum += pt[k];
        }
        for (int k = 0; k < 24; ++k)
            pt[k] /= std::max(sum, 1.0e-12);

        double fit = 0.0;
        if (scaleBias != 1)
            fit = std::clamp(maxCorr / 0.45, 0.0, 1.0) * flatFit;
        const double uniform = 1.0 / 24.0;
        sum = 0.0;
        for (int k = 0; k < 24; ++k)
        {
            pt[k] = fit * pt[k] + (1.0 - fit) * uniform;
            sum += pt[k];
        }
        for (int k = 0; k < 24; ++k)
        {
            post_[k] = pt[k] / std::max(sum, 1.0e-12);
            pt[k] = post_[k];
        }

        double H = 0.0;
        for (int k = 0; k < 24; ++k)
            H -= pt[k] * std::log(std::max(pt[k], 1.0e-15));
        H /= std::log(24.0);
        const double wEntRaw = std::clamp((0.65 - H) / 0.40, 0.0, 1.0);
        double wEnt = 1.0 - guard * (1.0 - wEntRaw);
        double wInst = (1.0 / (1.0 + std::exp(-6.0 * (maxCorr - 0.25)))) * flatFit;
        if (scaleBias == 1)
        {
            wEnt = 1.0 - guard;
            wInst = 0.25 * flatFit;
        }
        const double wKey = std::clamp(wEnt * wInst, 0.0, 1.0);

        int keyIdx = 0;
        for (int k = 1; k < 24; ++k)
            if (pt[k] > pt[keyIdx])
                keyIdx = k;

        double keyPrior[12];
        for (int i = 0; i < 12; ++i)
            keyPrior[i] = 0.0;
        for (int k = 0; k < 24; ++k)
            for (int i = 0; i < 12; ++i)
                keyPrior[i] += pt[k] * masks_[maskSet][k][i];
        for (int i = 0; i < 12; ++i)
            keyPrior[i] = std::clamp(keyPrior[i], 0.0, 1.0);

        const int harmonyMode = std::clamp(s.choice(Param::CORE_HARMONY), 0, 2);
        float g[12];
        if (harmonyMode == 0)
        {
            for (int i = 0; i < 12; ++i)
                g[i] = cHat[i];
        }
        else if (harmonyMode == 2)
        {
            if (hasLocked_)
            {
                for (int i = 0; i < 12; ++i)
                    g[i] = lockedChroma_[i];
            }
            else
            {
                for (int i = 0; i < 12; ++i)
                    lockAcc_[i] += cHat[i];
                ++lockCount_;
                const float inv = 1.0f / static_cast<float>(std::max(lockCount_, 1));
                for (int i = 0; i < 12; ++i)
                {
                    lockedChroma_[i] = lockAcc_[i] * inv;
                    g[i] = lockedChroma_[i];
                }
                if (lockCount_ >= 4)
                    hasLocked_ = true;
            }
        }
        else
        {
            for (int i = 0; i < 12; ++i)
            {
                const double val = (1.0 - adaptDepth * wKey) * cHat[i] +
                                   adaptDepth * wKey * keyPrior[i];
                g[i] = static_cast<float>(val);
            }
        }

        // Chord-change detector with harmonic-shift and monophony guards.
        // Default sens=60% keeps the 3B behavior exactly (relax=0); above 60%
        // both guards smoothly relax so dense chord changes can trigger.
        const float sensRelax = std::clamp((chordSens - 60.0f) / 40.0f, 0.0f, 1.0f);
        bool trigger = false;
        if (pChg > thetaChg && voicing > 0.35f &&
            (frameIndex_ - lastTrigFrame_) >= refrFrames)
        {
            if (harmonicShiftOk(cHat, sensRelax) && !monophonicGate(sensRelax))
                trigger = true;
        }
        if (trigger)
        {
            lastTrigFrame_ = frameIndex_;
            holdLeft_ = holdFrames;
            triggerTime_ = static_cast<float>(static_cast<double>(decCount_) / fsDec_);
            triggerFlag_ = 1;
        }
        if (holdLeft_ > 0)
        {
            damperState_ = std::min(1.0, damperState_ + 1.0 / attackFrames);
            --holdLeft_;
        }
        else
        {
            damperState_ = std::max(0.0, damperState_ - 1.0 / releaseFrames);
        }

        // Store history and publish telemetry.
        for (int i = 0; i < 12; ++i)
        {
            chromaHist_[histPos_][i] = cHat[i];
            telemetry_.chroma[i] = cHat[i];
            telemetry_.g_str[i] = g[i];
        }
        histPos_ = (histPos_ + 1) % kHistFrames;
        for (int i = 0; i < 12; ++i)
        {
            telemetry_.key_major[i] = static_cast<float>(post_[i]);
            telemetry_.key_minor[i] = static_cast<float>(post_[12 + i]);
        }
        telemetry_.entropy = static_cast<float>(H);
        telemetry_.w_key = static_cast<float>(wKey);
        telemetry_.p_chg = pChg;
        telemetry_.damper_gate = static_cast<float>(damperState_);
        telemetry_.key_index = static_cast<int32_t>(keyIdx);
        telemetry_.harmony_mode = static_cast<uint8_t>(harmonyMode);
        telemetry_.scale_bias = static_cast<uint8_t>(scaleBias);
        telemetry_.flags = static_cast<uint8_t>((trigger ? 1u : 0u) | 2u);
        triggerFlag_ = 0;
    }

    double sr_ = 48000.0;
    int D_ = 8;
    double fsDec_ = 6000.0;
    int hop_ = 60;
    double frameRate_ = 100.0;
    double dt_ = 0.01;

    double sosB_[2][3] = {{1, 0, 0}, {1, 0, 0}};
    double sosA_[2][3] = {{1, 0, 0}, {1, 0, 0}};
    double sosState_[2][2] = {{0, 0}, {0, 0}};

    int inCount_ = 0;
    int decCount_ = 0;
    int hopCount_ = 0;
    double blockSumSq_ = 0.0;

    double vqtARe_[kNumBins] = {};
    double vqtAIm_[kNumBins] = {};
    double vqtInputGain_[kNumBins] = {};
    double vqtFreq_[kNumBins] = {};
    double vqtRe_[kNumBins] = {};
    double vqtIm_[kNumBins] = {};
    float magNow_[kNumBins] = {};
    float prevMag_[kNumBins] = {};

    double decRing_[kRingDec] = {};
    int decRingPos_ = 0;

    alignas(32) float weights_[kNumParams] = {};
    float grState_[24] = {};
    float lastFeatures_[kNumFeatures] = {};
    float lastLogits_[kNumLogits] = {};
    float lastVoicing_ = 0.0f;

    double profiles_[4][kNumStates][12] = {};
    double masks_[4][kNumStates][12] = {};
    double trans_[kNumStates][kNumStates] = {};
    double post_[kNumStates] = {};
    double flatState_ = 0.0;

    float chromaHist_[kHistFrames][12] = {};
    int histPos_ = 0;
    int frameIndex_ = 0;
    bool hasLocked_ = false;
    int lockCount_ = 0;
    float lockedChroma_[12] = {};
    float lockAcc_[12] = {};

    int lastTrigFrame_ = -1000000;
    int holdLeft_ = 0;
    double damperState_ = 0.0;
    float triggerTime_ = -1.0f;
    int triggerFlag_ = 0;

    HarmonyTelemetry telemetry_{};
    FrameCallback callback_ = nullptr;
    void* callbackUser_ = nullptr;
};

} // namespace vespera
