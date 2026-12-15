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
} // namespace

void VesperaEngine::prepare(double sampleRate, int maxBlockSize, int numChannels) noexcept
{
    sampleRate_ = (sampleRate > 0.0) ? sampleRate : 48000.0;
    maxBlockSize_ = (maxBlockSize > 0) ? maxBlockSize : 512;
    numChannels_ = std::clamp(numChannels, 1, 2);
    trimCoeff_ = 1.0 - std::exp(-1.0 / (0.010 * sampleRate_));
    wetStep_ = 1.0 / (0.008 * sampleRate_);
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
}

void VesperaEngine::reset() noexcept
{
    resetAudioState();
    inputPeakDb_.store(-160.0f, std::memory_order_relaxed);
    outputPeakDb_.store(-160.0f, std::memory_order_relaxed);
    diagFlags_.store(3u, std::memory_order_relaxed);
    sleepTransitions_.store(0, std::memory_order_relaxed);
    wakeTransitions_.store(0, std::memory_order_relaxed);
    nonFiniteCount_.store(0, std::memory_order_relaxed);
}

void VesperaEngine::publishPeaks(float inPeak, float outPeak) noexcept
{
    const auto toDb = [](float p) noexcept {
        return p > 1.0e-12f ? 20.0f * std::log10(p) : -160.0f;
    };
    inputPeakDb_.store(toDb(inPeak), std::memory_order_relaxed);
    outputPeakDb_.store(toDb(outPeak), std::memory_order_relaxed);
    diagFlags_.store((diag_.bypassLatched ? 1u : 0u) | (diag_.sleeping ? 2u : 0u),
                     std::memory_order_relaxed);
    sleepTransitions_.store(diag_.sleepTransitions, std::memory_order_relaxed);
    wakeTransitions_.store(diag_.wakeTransitions, std::memory_order_relaxed);
    nonFiniteCount_.store(diag_.nonFiniteCount, std::memory_order_relaxed);
}

void VesperaEngine::process(const float* const* inputs, float* const* outputs, int numChannels, int numSamples,
                            const ParameterSnapshot& snapshot) noexcept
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
        for (int ch = 0; ch < channels; ++ch)
        {
            std::memcpy(outputs[ch], inputs[ch], sizeof(float) * static_cast<std::size_t>(numSamples));
            for (int i = 0; i < numSamples; ++i)
                inPeak = std::max(inPeak, std::fabs(inputs[ch][i]));
        }
        diag_.bypassLatched = true;
        diag_.sleeping = false;
        sleeping_ = false;
        silentSamples_ = 0;
        publishPeaks(inPeak, inPeak);
        return;
    }

    // ------------------------------------------------------------------
    // Zero-Idle Hibernation: if sleeping, skip all DSP for silent blocks and
    // wake in 0 samples on the first block containing |x| >= 1e-6.
    // ------------------------------------------------------------------
    float inPeak = 0.0f;
    bool inputHasFiniteLimit = true;
    (void) inputHasFiniteLimit;
    for (int ch = 0; ch < channels; ++ch)
    {
        for (int i = 0; i < numSamples; ++i)
            inPeak = std::max(inPeak, std::fabs(inputs[ch][i]));
    }
    const bool blockSilent = inPeak < static_cast<float>(kSilenceLinear);

    if (sleeping_)
    {
        if (blockSilent)
        {
            for (int ch = 0; ch < channels; ++ch)
                std::memset(outputs[ch], 0, sizeof(float) * static_cast<std::size_t>(numSamples));
            diag_.sleeping = true;
            diag_.bypassLatched = false;
            publishPeaks(inPeak, 0.0f);
            return;
        }
        sleeping_ = false;
        diag_.wakeTransitions += 1;
        diag_.sleeping = false;
        silentSamples_ = 0;
        // Wake is sample-accurate: the whole block is processed from sample 0.
    }

    if (active && bypassLatched_)
    {
        bypassLatched_ = false;
        wetGain_ = 0.0;
    }

    // Per-block parameter targets.
    const double trimDb = static_cast<double>(snapshot[Param::ADV_INPUT_TRIM]);
    const double trimTarget = std::pow(10.0, trimDb / 20.0);
    const double mix01 = std::clamp(static_cast<double>(snapshot[Param::SYS_MIX]) / 100.0, 0.0, 1.0);
    const double wetMixGain = std::sin(mix01 * 0.5 * kPi);
    const double dryMixGain = std::cos(mix01 * 0.5 * kPi);
    const double outputGain =
        std::pow(10.0, static_cast<double>(snapshot[Param::SYS_OUTPUT]) / 20.0);
    const bool enteringBypass = ! active;

    double gainWet = wetGain_;
    float outPeak = 0.0f;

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

        for (int ch = 0; ch < channels; ++ch)
        {
            float rawIn = inputs[ch][i];
            if (! std::isfinite(rawIn))
            {
                ++diag_.nonFiniteCount;
                rawIn = 0.0f;
            }

            // Smoothed ADV_INPUT_TRIM.
            double& tg = trimGain_[ch];
            tg += (trimTarget - tg) * trimCoeff_;
            const float trimmed = static_cast<float>(static_cast<double>(rawIn) * tg);

            // Active pole stubs (WARMTH/CHAMBER/STRINGS/ML/AETHER are implemented
            // in Iterations 2B-4B): finite-sanitized unity placeholder for now.
            float wet = sanitize(trimmed, diag_.nonFiniteCount);
            // Equal-power SYS_MIX (dry = trimmed input, wet = pole path).
            float mixed = static_cast<float>(wet * wetMixGain + trimmed * dryMixGain);
            mixed = static_cast<float>(static_cast<double>(mixed) * outputGain);
            mixed = sanitize(mixed, diag_.nonFiniteCount);
            mixed = safetyLimiter(mixed);
            mixed = sanitize(mixed, diag_.nonFiniteCount);

            // Complementary 8 ms hard-bypass crossfade to raw input.
            float outSample;
            if (gainWet >= 1.0)
                outSample = mixed;
            else if (gainWet <= 0.0)
                outSample = rawIn;
            else
                outSample = static_cast<float>(mixed * gainWet + rawIn * (1.0 - gainWet));
            outSample = sanitize(outSample, diag_.nonFiniteCount);
            // Guarantee the -0.1 dBFS ceiling during the 8 ms bypass transition too;
            // in latched hard-bypass (above) output stays bit-exact raw input.
            outSample = safetyLimiter(outSample);
            outputs[ch][i] = outSample;
            outPeak = std::max(outPeak, std::fabs(outSample));
        }
    }

    wetGain_ = gainWet;
    if (enteringBypass && wetGain_ <= 0.0)
    {
        bypassLatched_ = true;
        trimGain_[0] = 1.0;
        trimGain_[1] = 1.0;
        silentSamples_ = 0;
    }

    // Hibernation silence accounting (input and output below 1e-6 for 2.0 s).
    if (active && blockSilent && outPeak < static_cast<float>(kSilenceLinear))
    {
        silentSamples_ += numSamples;
        if (! sleeping_ && silentSamples_ >= static_cast<std::int64_t>(kSilenceSeconds * sampleRate_))
        {
            sleeping_ = true;
            diag_.sleepTransitions += 1;
            diag_.sleeping = true;
        }
    }
    else if (! blockSilent || outPeak >= static_cast<float>(kSilenceLinear))
    {
        silentSamples_ = 0;
    }

    diag_.bypassLatched = bypassLatched_;
    diag_.sleeping = sleeping_;
    publishPeaks(inPeak, outPeak);
}

} // namespace vespera
