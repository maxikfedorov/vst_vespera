#include "vespera_engine.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace vespera
{
namespace
{
constexpr double kPi = 3.14159265358979323846;
constexpr double kSilenceLinear = 1.0e-6;                 // hibernation input/output threshold
constexpr double kSilenceSeconds = 2.0;
constexpr float kLimiterKnee = 0.80f;
constexpr float kLimiterCeiling = 0.9885530946569389f;    // -0.1 dBFS

inline float sanitize(float x, std::int64_t& nonFinite) noexcept
{
    if (! std::isfinite(x))
    {
        ++nonFinite;
        return 0.0f;
    }
    return x;
}

inline float finiteOrZero(float x) noexcept
{
    return std::isfinite(x) ? x : 0.0f;
}

// Memoryless stereo SafetyLimiter: linear below 0.80, smooth tanh knee up to
// the hard -0.1 dBFS ceiling (guaranteed never exceeded).
inline float safetyLimiter(float x) noexcept
{
    const float ax = std::fabs(x);
    if (ax <= kLimiterKnee)
        return x;
    const float t = (ax - kLimiterKnee) / (1.0f - kLimiterKnee);
    const float shaped = kLimiterKnee + (kLimiterCeiling - kLimiterKnee) * std::tanh(t);
    const float clamped = std::min(shaped, kLimiterCeiling);
    return std::copysign(clamped, x);
}

inline float peakToDb(float p) noexcept
{
    return p > 1.0e-12f ? 20.0f * std::log10(p) : -160.0f;
}
} // namespace

void VesperaEngine::prepare(double sampleRate, int maxBlockSize, int numChannels) noexcept
{
    sampleRate_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
    maxBlockSize_ = (maxBlockSize > 0) ? maxBlockSize : 512;
    numChannels_ = std::clamp(numChannels, 1, 2);
    trimCoeff_ = 1.0 - std::exp(-1.0 / (0.010 * sampleRate_));
    wetStep_ = 1.0 / (0.008 * sampleRate_);
    const std::size_t cap = static_cast<std::size_t>(maxBlockSize_);
    dryL_.assign(cap, 0.0f);
    dryR_.assign(cap, 0.0f);
    workL_.assign(cap, 0.0f);
    workR_.assign(cap, 0.0f);
    strDirL_.assign(cap, 0.0f);
    strDirR_.assign(cap, 0.0f);
    strSendL_.assign(cap, 0.0f);
    strSendR_.assign(cap, 0.0f);
    aetherInL_.assign(cap, 0.0f);
    aetherInR_.assign(cap, 0.0f);
    aetherWetL_.assign(cap, 0.0f);
    aetherWetR_.assign(cap, 0.0f);
    warmth_.prepare(sampleRate_);
    chamber_.prepare(sampleRate_);
    brain_.prepare(sampleRate_);
    strings_.prepare(sampleRate_);
    aether_.prepare(sampleRate_);
    telemetryBuf_[0] = HarmonyTelemetry{};
    telemetryBuf_[1] = HarmonyTelemetry{};
    telemetrySeq_.store(0, std::memory_order_relaxed);
    prepared_ = true;
    reset();
}

void VesperaEngine::resetAudioState() noexcept
{
    trimGain_[0] = 1.0;
    trimGain_[1] = 1.0;
    wetGain_ = 0.0;
    bypassLatched_ = true;
    sleeping_ = false;
    silentSamples_ = 0;
    diag_ = EngineDiagnostics{};
    warmth_.reset();
    chamber_.reset();
    brain_.reset();
    strings_.reset();
    aether_.reset();
    aetherBypassPrev_ = false;
    telemetryBuf_[0] = HarmonyTelemetry{};
    telemetryBuf_[1] = HarmonyTelemetry{};
    telemetrySeq_.store(0, std::memory_order_relaxed);
}

void VesperaEngine::reset() noexcept
{
    resetAudioState();
    inputPeakDb_.store(-160.0f, std::memory_order_relaxed);
    outputPeakDb_.store(-160.0f, std::memory_order_relaxed);
    inputPeakLdb_.store(-160.0f, std::memory_order_relaxed);
    inputPeakRdb_.store(-160.0f, std::memory_order_relaxed);
    outputPeakLdb_.store(-160.0f, std::memory_order_relaxed);
    outputPeakRdb_.store(-160.0f, std::memory_order_relaxed);
    preLimiterPeakDb_.store(-160.0f, std::memory_order_relaxed);
    optoGrMeanDb_.store(0.0f, std::memory_order_relaxed);
    diagFlags_.store(3u, std::memory_order_relaxed);
    sleepTransitions_.store(0, std::memory_order_relaxed);
    wakeTransitions_.store(0, std::memory_order_relaxed);
    nonFiniteCount_.store(0, std::memory_order_relaxed);
}

void VesperaEngine::publishPeaks(float inPeak, float outPeak, float preLimPeak,
                                 float inPeakL, float inPeakR,
                                 float outPeakL, float outPeakR) noexcept
{
    inputPeakDb_.store(peakToDb(inPeak), std::memory_order_relaxed);
    outputPeakDb_.store(peakToDb(outPeak), std::memory_order_relaxed);
    if (inPeakL >= 0.0f)
    {
        inputPeakLdb_.store(peakToDb(inPeakL), std::memory_order_relaxed);
        inputPeakRdb_.store(peakToDb(inPeakR), std::memory_order_relaxed);
    }
    else
    {
        inputPeakLdb_.store(peakToDb(inPeak), std::memory_order_relaxed);
        inputPeakRdb_.store(peakToDb(inPeak), std::memory_order_relaxed);
    }
    if (outPeakL >= 0.0f)
    {
        outputPeakLdb_.store(peakToDb(outPeakL), std::memory_order_relaxed);
        outputPeakRdb_.store(peakToDb(outPeakR), std::memory_order_relaxed);
    }
    else
    {
        outputPeakLdb_.store(peakToDb(outPeak), std::memory_order_relaxed);
        outputPeakRdb_.store(peakToDb(outPeak), std::memory_order_relaxed);
    }
    preLimiterPeakDb_.store(peakToDb(preLimPeak), std::memory_order_relaxed);
    diagFlags_.store((diag_.bypassLatched ? 1u : 0u) | (diag_.sleeping ? 2u : 0u),
                     std::memory_order_relaxed);
    sleepTransitions_.store(diag_.sleepTransitions, std::memory_order_relaxed);
    wakeTransitions_.store(diag_.wakeTransitions, std::memory_order_relaxed);
    nonFiniteCount_.store(diag_.nonFiniteCount, std::memory_order_relaxed);
    optoGrMeanDb_.store(diag_.optoGrMeanDb, std::memory_order_relaxed);
}

void VesperaEngine::publishTelemetry() noexcept
{
    const std::uint32_t s = telemetrySeq_.load(std::memory_order_relaxed);
    const std::uint32_t idx = ((s >> 1) + 1u) & 1u;
    telemetrySeq_.store(s + 1u, std::memory_order_release);
    telemetryBuf_[idx] = brain_.telemetry();
    telemetrySeq_.store(s + 2u, std::memory_order_release);
}

void VesperaEngine::processChunk(const float* const* inputs, float* const* outputs, int channels,
                                 int numSamples, const ParameterSnapshot& snapshot, bool active,
                                 bool enteringBypass, double trimTarget, double mix01,
                                 double outputGain, double& gainWet, float& outPeak,
                                 float& preLimPeak, float& outPeakL, float& outPeakR) noexcept
{
    const bool chamberOn = snapshot.flag(Param::CORE_CHAMBER_ON);

    // 1) Sanitize, smooth input trim and prepare dry/working buffers.
    const bool trimUnity = std::fabs(trimTarget - 1.0) < 1.0e-12 &&
                           trimGain_[0] == 1.0 && trimGain_[1] == 1.0;
    if (trimUnity)
    {
        for (int i = 0; i < numSamples; ++i)
        {
            const float in0 = inputs[0][i];
            const float in1 = (channels > 1) ? inputs[1][i] : in0;
            if (! std::isfinite(in0)) ++diag_.nonFiniteCount;
            if (! std::isfinite(in1)) ++diag_.nonFiniteCount;
            dryL_[static_cast<std::size_t>(i)] = finiteOrZero(in0);
            dryR_[static_cast<std::size_t>(i)] = finiteOrZero(in1);
        }
    }
    else
    {
        for (int i = 0; i < numSamples; ++i)
        {
            float raw[2];
            raw[0] = finiteOrZero(inputs[0][i]);
            raw[1] = (channels > 1) ? finiteOrZero(inputs[1][i]) : raw[0];
            for (int ch = 0; ch < 2; ++ch)
            {
                if (! std::isfinite((ch == 0 ? inputs[0][i] : (channels > 1 ? inputs[1][i] : inputs[0][i]))))
                    ++diag_.nonFiniteCount;
                trimGain_[ch] += (trimTarget - trimGain_[ch]) * trimCoeff_;
                const float t = raw[ch] * static_cast<float>(trimGain_[ch]);
                if (ch == 0)
                    dryL_[static_cast<std::size_t>(i)] = t;
                else
                    dryR_[static_cast<std::size_t>(i)] = t;
            }
        }
    }
    const std::size_t nn = static_cast<std::size_t>(numSamples);
    std::memcpy(workL_.data(), dryL_.data(), nn * sizeof(float));
    std::memcpy(workR_.data(), dryR_.data(), nn * sizeof(float));

    // 2) ML sidechain (0 ms audio delay) -> Pole A -> AETHER routing.
    const bool aetherOn = snapshot.flag(Param::CORE_AETHER_ON);
    const float pedal = snapshot[Param::CORE_PEDAL];
    const bool aetherActive = aetherOn && pedal > 0.0f;
    if (active)
    {
        brain_.processBlock(dryL_.data(), dryR_.data(), numSamples, snapshot);
        publishTelemetry();
    }
    const int route = std::clamp(snapshot.choice(Param::ADV_ROUTING_MODE), 0, 2);
    bool aetherWetReady = false;
    if (active && chamberOn)
    {
        warmth_.processStage1(workL_.data(), workR_.data(), numSamples, snapshot);
        const bool optoPre = snapshot.choice(Param::ADV_OPTO_POSITION) == 0;
        if (optoPre)
            warmth_.processOpto(workL_.data(), workR_.data(), numSamples, snapshot);

        const HarmonyTelemetry& tel = brain_.telemetry();
        strings_.process(workL_.data(), workR_.data(),
                         strDirL_.data(), strDirR_.data(),
                         strSendL_.data(), strSendR_.data(),
                         numSamples, snapshot, tel.g_str, tel.damper_gate);
        for (int i = 0; i < numSamples; ++i)
        {
            const std::size_t k = static_cast<std::size_t>(i);
            workL_[k] += strSendL_[k];
            workR_[k] += strSendR_[k];
        }
        chamber_.process(workL_.data(), workR_.data(), numSamples, snapshot);
        if (! optoPre)
            warmth_.processOpto(workL_.data(), workR_.data(), numSamples, snapshot);
        if (aetherActive && route == 0)
        {
            for (int i = 0; i < numSamples; ++i)
            {
                const std::size_t k = static_cast<std::size_t>(i);
                workL_[k] += strDirL_[k];
                workR_[k] += strDirR_[k];
                aetherInL_[k] = workL_[k];
                aetherInR_[k] = workR_[k];
            }
        }
        else
        {
            for (int i = 0; i < numSamples; ++i)
            {
                const std::size_t k = static_cast<std::size_t>(i);
                workL_[k] += strDirL_[k];
                workR_[k] += strDirR_[k];
            }
        }
    }
    if (aetherActive)
    {
        if (route == 1)
        {
            std::memcpy(aetherInL_.data(), dryL_.data(), nn * sizeof(float));
            std::memcpy(aetherInR_.data(), dryR_.data(), nn * sizeof(float));
        }
        else if (route == 2)
        {
            for (int i = 0; i < numSamples; ++i)
            {
                const std::size_t k = static_cast<std::size_t>(i);
                aetherInL_[k] = strDirL_[k] + strSendL_[k];
                aetherInR_[k] = strDirR_[k] + strSendR_[k];
            }
        }
        else if (! chamberOn)
        {
            std::memcpy(aetherInL_.data(), workL_.data(), nn * sizeof(float));
            std::memcpy(aetherInR_.data(), workR_.data(), nn * sizeof(float));
        }
        const float dampGate = brain_.telemetry().damper_gate;
        aether_.processWet(aetherInL_.data(), aetherInR_.data(),
                           aetherWetL_.data(), aetherWetR_.data(),
                           numSamples, snapshot, dampGate);
        aetherWetReady = true;
        aetherBypassPrev_ = false;
    }
    else if (! aetherBypassPrev_)
    {
        aether_.reset();
        aetherBypassPrev_ = true;
    }

    // 3) Coherent linear SYS_MIX, SYS_OUTPUT, SafetyLimiter and bypass fade.
    const double dryMix = 1.0 - mix01;
    const double wetMix = mix01;
    const int outCh = (channels > 1) ? 2 : 1;
    const bool steadyActive = (! enteringBypass && gainWet >= 1.0);
    if (steadyActive)
    {
        gainWet = 1.0;
        const float* extraL = aetherWetReady ? aetherWetL_.data() : nullptr;
        const float* extraR = aetherWetReady ? aetherWetR_.data() : nullptr;
        for (int i = 0; i < numSamples; ++i)
        {
            const std::size_t k = static_cast<std::size_t>(i);
            const float wl = workL_[k] + (extraL != nullptr ? extraL[k] : 0.0f);
            const float wr = workR_[k] + (extraR != nullptr ? extraR[k] : 0.0f);
            for (int ch = 0; ch < outCh; ++ch)
            {
                const float d = (ch == 0) ? dryL_[k] : dryR_[k];
                const float w = (ch == 0) ? wl : wr;
                float mixed = static_cast<float>(d * dryMix + w * wetMix);
                mixed = static_cast<float>(static_cast<double>(mixed) * outputGain);
                mixed = sanitize(mixed, diag_.nonFiniteCount);
                preLimPeak = std::max(preLimPeak, std::fabs(mixed));
                mixed = safetyLimiter(mixed);
                mixed = sanitize(mixed, diag_.nonFiniteCount);
                outputs[ch][i] = mixed;
                const float am = std::fabs(mixed);
                if (ch == 0) outPeakL = std::max(outPeakL, am);
                else outPeakR = std::max(outPeakR, am);
                outPeak = std::max(outPeak, am);
            }
        }
    }
    else
    {
        for (int i = 0; i < numSamples; ++i)
        {
            if (enteringBypass)
            {
                gainWet -= wetStep_;
                if (gainWet < 0.0)
                    gainWet = 0.0;
            }
            else
            {
                gainWet += wetStep_;
                if (gainWet > 1.0)
                    gainWet = 1.0;
            }
            float raw[2];
            raw[0] = finiteOrZero(inputs[0][i]);
            raw[1] = (channels > 1) ? finiteOrZero(inputs[1][i]) : raw[0];
            const std::size_t k = static_cast<std::size_t>(i);
            const float wetBaseL = workL_[k] + (aetherWetReady ? aetherWetL_[k] : 0.0f);
            const float wetBaseR = workR_[k] + (aetherWetReady ? aetherWetR_[k] : 0.0f);
            for (int ch = 0; ch < outCh; ++ch)
            {
                const float dry = dryL_[k];
                const float d = (ch == 0) ? dry : dryR_[k];
                const float w = (ch == 0) ? wetBaseL : wetBaseR;
                float mixed = static_cast<float>(d * dryMix + w * wetMix);
                mixed = static_cast<float>(static_cast<double>(mixed) * outputGain);
                mixed = sanitize(mixed, diag_.nonFiniteCount);
                preLimPeak = std::max(preLimPeak, std::fabs(mixed));
                mixed = safetyLimiter(mixed);
                mixed = sanitize(mixed, diag_.nonFiniteCount);
                float outSample;
                if (gainWet >= 1.0)
                    outSample = mixed;
                else if (gainWet <= 0.0)
                    outSample = raw[ch];
                else
                    outSample = static_cast<float>(mixed * gainWet + raw[ch] * (1.0 - gainWet));
                outSample = sanitize(outSample, diag_.nonFiniteCount);
                outSample = safetyLimiter(outSample);
                outputs[ch][i] = outSample;
                const float ao = std::fabs(outSample);
                if (ch == 0) outPeakL = std::max(outPeakL, ao);
                else outPeakR = std::max(outPeakR, ao);
                outPeak = std::max(outPeak, ao);
            }
        }
    }
}
void VesperaEngine::process(const float* const* inputs, float* const* outputs, int numChannels,
                            int numSamples, const ParameterSnapshot& snapshot, bool offline) noexcept
{
    if (! prepared_ || numSamples <= 0 || inputs == nullptr || outputs == nullptr)
        return;

    ScopedNoDenormals noDenormals;

    const int channels = std::min({numChannels, numChannels_, 2});
    if (channels <= 0)
        return;

    const bool chamberOn = snapshot.flag(Param::CORE_CHAMBER_ON);
    const bool aetherOn = snapshot.flag(Param::CORE_AETHER_ON);
    const bool active = chamberOn || aetherOn;

    // ------------------------------------------------------------------
    // Hard bypass: when both poles are off and fade completed, bit-exact copy.
    // ------------------------------------------------------------------
    if (! active && bypassLatched_)
    {
        float inPeak = 0.0f;
        float inPeakL = 0.0f;
        float inPeakR = 0.0f;
        for (int ch = 0; ch < channels; ++ch)
        {
            std::memcpy(outputs[ch], inputs[ch], sizeof(float) * static_cast<std::size_t>(numSamples));
            float cp = 0.0f;
            for (int i = 0; i < numSamples; ++i)
                cp = std::max(cp, std::fabs(inputs[ch][i]));
            if (ch == 0) inPeakL = cp;
            else inPeakR = cp;
            inPeak = std::max(inPeak, cp);
        }
        if (channels == 1)
            inPeakR = inPeakL;
        diag_.bypassLatched = true;
        diag_.sleeping = false;
        sleeping_ = false;
        silentSamples_ = 0;
        publishPeaks(inPeak, inPeak, inPeak, inPeakL, inPeakR, inPeakL, inPeakR);
        return;
    }

    // ------------------------------------------------------------------
    // Zero-Idle Hibernation: skip all DSP for silent blocks while asleep and
    // wake in 0 samples on the first block containing |x| >= 1e-6.
    // ------------------------------------------------------------------
    float inPeak = 0.0f;
    float inPeakL = 0.0f;
    float inPeakR = 0.0f;
    for (int ch = 0; ch < channels; ++ch)
    {
        float cp = 0.0f;
        for (int i = 0; i < numSamples; ++i)
            cp = std::max(cp, std::fabs(inputs[ch][i]));
        if (ch == 0) inPeakL = cp;
        else inPeakR = cp;
        inPeak = std::max(inPeak, cp);
    }
    if (channels == 1)
        inPeakR = inPeakL;
    const bool blockSilentInput = inPeak < static_cast<float>(kSilenceLinear);
    const bool sleepForbidden = offline || (snapshot.choice(Param::CORE_HARMONY) == 2) ||
        (snapshot.choice(Param::ADV_AETHER_LATCH) == 1 && snapshot.flag(Param::CORE_AETHER_ON));
    // Offline bounce must be bit-exact/deterministic: wake immediately if asleep
    // and never enter Zero-Idle Hibernation while offline == true.
    if (sleeping_ && sleepForbidden)
    {
        sleeping_ = false;
        diag_.sleeping = false;
        diag_.wakeTransitions += 1;
        silentSamples_ = 0;
    }

    if (sleeping_)
    {
        if (blockSilentInput)
        {
            for (int ch = 0; ch < channels; ++ch)
                std::memset(outputs[ch], 0, sizeof(float) * static_cast<std::size_t>(numSamples));
            diag_.sleeping = true;
            diag_.bypassLatched = false;
            publishPeaks(inPeak, 0.0f, 0.0f, inPeakL, inPeakR, 0.0f, 0.0f);
            return;
        }
        sleeping_ = false;
        diag_.wakeTransitions += 1;
        diag_.sleeping = false;
        silentSamples_ = 0;
    }

    if (active && bypassLatched_)
    {
        bypassLatched_ = false;
        wetGain_ = 0.0;
    }

    const double trimDb = static_cast<double>(snapshot[Param::ADV_INPUT_TRIM]);
    const double trimTarget = std::pow(10.0, trimDb / 20.0);
    const double mix01 = std::clamp(static_cast<double>(snapshot[Param::SYS_MIX]) / 100.0, 0.0, 1.0);
    const double outputGain =
        std::pow(10.0, static_cast<double>(snapshot[Param::SYS_OUTPUT]) / 20.0);
    const bool enteringBypass = ! active;

    double gainWet = wetGain_;
    float outPeak = 0.0f;
    float preLimPeak = 0.0f;
    float outPeakL = 0.0f;
    float outPeakR = 0.0f;

    int offset = 0;
    while (offset < numSamples)
    {
        const int chunk = std::min(numSamples - offset, std::max(1, maxBlockSize_));
        const float* chunkIn[2] = {inputs[0] + offset, (channels > 1) ? inputs[1] + offset : nullptr};
        float* chunkOut[2] = {outputs[0] + offset, (channels > 1) ? outputs[1] + offset : nullptr};
        processChunk(chunkIn, chunkOut, channels, chunk, snapshot, active, enteringBypass,
                     trimTarget, mix01, outputGain, gainWet, outPeak, preLimPeak, outPeakL, outPeakR);
        offset += chunk;
    }

    wetGain_ = gainWet;
    if (enteringBypass && wetGain_ <= 0.0)
    {
        bypassLatched_ = true;
        trimGain_[0] = 1.0;
        trimGain_[1] = 1.0;
        silentSamples_ = 0;
        warmth_.reset();
        chamber_.reset();
        strings_.reset();
        brain_.reset();
        aether_.reset();
        aetherBypassPrev_ = false;
    }

    // Hibernation silence accounting: 2.0 s of silence on BOTH input and
    // processed output/tails below -120 dBFS. Disabled in LOCK/Freeze.
    const bool silentNow = blockSilentInput &&
        (outPeak < static_cast<float>(kSilenceLinear));
    if (active && ! sleepForbidden && silentNow)
    {
        silentSamples_ += numSamples;
        if (! sleeping_ && silentSamples_ >= static_cast<std::int64_t>(kSilenceSeconds * sampleRate_))
        {
            sleeping_ = true;
            diag_.sleepTransitions += 1;
            diag_.sleeping = true;
            warmth_.reset();
            chamber_.reset();
            strings_.reset();
            brain_.reset();
            aether_.hibernate();
            aetherBypassPrev_ = false;
        }
    }
    else
    {
        silentSamples_ = 0;
    }

    diag_.bypassLatched = bypassLatched_;
    diag_.sleeping = sleeping_;
    diag_.optoGrMeanDb = static_cast<float>(warmth_.meanOptoGrDb());
    if (channels == 1)
        outPeakR = outPeakL;
    publishPeaks(inPeak, outPeak, preLimPeak, inPeakL, inPeakR, outPeakL, outPeakR);
}

} // namespace vespera
