// VESPERA - clean C++20 stereo engine (Iteration 2B: WARMTH + CHAMBER).
// Pure DSP core: no JUCE, no plugin-state, no file I/O, no allocations in process().
#pragma once

#include "parameter_registry.h"
#include "warmth_stage.h"
#include "chamber_stage.h"
#include "ml_harmony_brain.h"
#include "strings_stage.h"
#include "aether_stage.h"

#include <atomic>
#include <cstdint>
#include <vector>

#if defined(__SSE2__) || defined(_M_X64) || defined(_M_IX86)
#include <xmmintrin.h>
#include <pmmintrin.h>
#define VESPERA_HAS_MXCSR 1
#else
#define VESPERA_HAS_MXCSR 0
#endif

namespace vespera
{

// RAII MXCSR guard: FTZ + DAZ on entry, restore on exit.
class ScopedNoDenormals
{
public:
    ScopedNoDenormals() noexcept
    {
#if VESPERA_HAS_MXCSR
        saved_ = _mm_getcsr();
        _MM_SET_FLUSH_ZERO_MODE(_MM_FLUSH_ZERO_ON);
        _MM_SET_DENORMALS_ZERO_MODE(_MM_DENORMALS_ZERO_ON);
#endif
    }
    ~ScopedNoDenormals() noexcept
    {
#if VESPERA_HAS_MXCSR
        _mm_setcsr(saved_);
#endif
    }
    ScopedNoDenormals(const ScopedNoDenormals&) = delete;
    ScopedNoDenormals& operator=(const ScopedNoDenormals&) = delete;

private:
#if VESPERA_HAS_MXCSR
    unsigned int saved_ = 0;
#endif
};

struct EngineDiagnostics
{
    bool bypassLatched = true;
    bool sleeping = false;
    std::int64_t sleepTransitions = 0;
    std::int64_t wakeTransitions = 0;
    std::int64_t nonFiniteCount = 0;
    float preLimiterPeakDb = -160.0f;
    float optoGrMeanDb = 0.0f;
};

class VesperaEngine
{
public:
    VesperaEngine() = default;
    ~VesperaEngine() = default;

    VesperaEngine(const VesperaEngine&) = delete;
    VesperaEngine& operator=(const VesperaEngine&) = delete;

    void prepare(double sampleRate, int maxBlockSize, int numChannels) noexcept;
    void reset() noexcept;

    // Real-time path: 0 allocations, 0 mutexes, 0 syscalls, finite-sanitized.
    void process(const float* const* inputs, float* const* outputs, int numChannels, int numSamples,
                 const ParameterSnapshot& snapshot) noexcept;

    double sampleRate() const noexcept { return sampleRate_; }
    int maxBlockSize() const noexcept { return maxBlockSize_; }
    int preparedChannels() const noexcept { return numChannels_; }

    float inputPeakDb() const noexcept { return inputPeakDb_.load(std::memory_order_relaxed); }
    float outputPeakDb() const noexcept { return outputPeakDb_.load(std::memory_order_relaxed); }
    float inputPeakLdb() const noexcept { return inputPeakLdb_.load(std::memory_order_relaxed); }
    float inputPeakRdb() const noexcept { return inputPeakRdb_.load(std::memory_order_relaxed); }
    float outputPeakLdb() const noexcept { return outputPeakLdb_.load(std::memory_order_relaxed); }
    float outputPeakRdb() const noexcept { return outputPeakRdb_.load(std::memory_order_relaxed); }
    float preLimiterPeakDb() const noexcept { return preLimiterPeakDb_.load(std::memory_order_relaxed); }
    float optoGrMeanDb() const noexcept { return optoGrMeanDb_.load(std::memory_order_relaxed); }
    void copyHarmonyTelemetry(HarmonyTelemetry& out) const noexcept
    {
        for (int attempt = 0; attempt < 8; ++attempt)
        {
            const std::uint32_t s1 = telemetrySeq_.load(std::memory_order_acquire);
            if ((s1 & 1u) != 0u)
                continue;
            const std::uint32_t idx = (s1 >> 1) & 1u;
            out = telemetryBuf_[idx];
            const std::uint32_t s2 = telemetrySeq_.load(std::memory_order_acquire);
            if (s1 == s2)
                return;
        }
        out = HarmonyTelemetry{};
    }
    EngineDiagnostics diagnostics() const noexcept
    {
        const auto flags = diagFlags_.load(std::memory_order_relaxed);
        EngineDiagnostics d;
        d.bypassLatched = (flags & 1u) != 0u;
        d.sleeping = (flags & 2u) != 0u;
        d.sleepTransitions = sleepTransitions_.load(std::memory_order_relaxed);
        d.wakeTransitions = wakeTransitions_.load(std::memory_order_relaxed);
        d.nonFiniteCount = nonFiniteCount_.load(std::memory_order_relaxed);
        d.preLimiterPeakDb = preLimiterPeakDb_.load(std::memory_order_relaxed);
        d.optoGrMeanDb = optoGrMeanDb_.load(std::memory_order_relaxed);
        return d;
    }

private:
    void publishPeaks(float inPeak, float outPeak, float preLimPeak,
                      float inPeakL = -1.0f, float inPeakR = -1.0f,
                      float outPeakL = -1.0f, float outPeakR = -1.0f) noexcept;
    void publishTelemetry() noexcept;
    void resetAudioState() noexcept;
    void processChunk(const float* const* inputs, float* const* outputs, int channels, int numSamples,
                      const ParameterSnapshot& snapshot, bool active, bool enteringBypass,
                      double trimTarget, double mix01, double outputGain, double& gainWet,
                      float& outPeak, float& preLimPeak, float& outPeakL, float& outPeakR) noexcept;

    double sampleRate_ = 48000.0;
    int maxBlockSize_ = 512;
    int numChannels_ = 2;
    bool prepared_ = false;

    // Audio-thread state (no locks, no allocations).
    WarmthStage warmth_;
    ChamberStage chamber_;
    HarmonyBrain brain_;
    StringsStage strings_;
    AetherStage aether_;
    std::vector<float> dryL_, dryR_, workL_, workR_;
    std::vector<float> strDirL_, strDirR_, strSendL_, strSendR_;
    std::vector<float> aetherInL_, aetherInR_, aetherWetL_, aetherWetR_;
    bool aetherBypassPrev_ = false;
    double trimGain_[2] = {1.0, 1.0};
    double trimCoeff_ = 0.002;
    double wetGain_ = 0.0;
    double wetStep_ = 1.0 / (0.008 * 48000.0);
    bool bypassLatched_ = true;
    bool sleeping_ = false;
    std::int64_t silentSamples_ = 0;
    EngineDiagnostics diag_{};

    // Lock-free atomic telemetry (each atomic is natively lock-free).
    alignas(64) std::atomic<float> inputPeakDb_{-160.0f};
    alignas(64) std::atomic<float> outputPeakDb_{-160.0f};
    alignas(64) std::atomic<float> inputPeakLdb_{-160.0f};
    alignas(64) std::atomic<float> inputPeakRdb_{-160.0f};
    alignas(64) std::atomic<float> outputPeakLdb_{-160.0f};
    alignas(64) std::atomic<float> outputPeakRdb_{-160.0f};
    alignas(64) std::atomic<std::uint32_t> diagFlags_{3u};
    alignas(64) std::atomic<std::int64_t> sleepTransitions_{0};
    alignas(64) std::atomic<std::int64_t> wakeTransitions_{0};
    alignas(64) std::atomic<std::int64_t> nonFiniteCount_{0};
    alignas(64) std::atomic<float> preLimiterPeakDb_{-160.0f};
    alignas(64) std::atomic<float> optoGrMeanDb_{0.0f};
    alignas(64) HarmonyTelemetry telemetryBuf_[2]{};
    alignas(64) std::atomic<std::uint32_t> telemetrySeq_{0};
};

static_assert(std::atomic<float>::is_always_lock_free, "inputPeakDb must be lock-free");
static_assert(std::atomic<std::uint32_t>::is_always_lock_free, "diagFlags must be lock-free");
static_assert(std::atomic<std::int64_t>::is_always_lock_free, "counters must be lock-free");

} // namespace vespera
