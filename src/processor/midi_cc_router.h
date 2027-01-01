#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "parameter_registry.h"

#include <array>
#include <atomic>
#include <cstdint>
#include <functional>

namespace vespera
{
/** Lock-free MIDI CC -> plugin parameter router with MIDI Learn.
    Audio thread: handleMidiBuffer() touches atomics only; applyAudioTargets()
    runs a host-independent smoothed DSP override so CC works in the same block
    and in offline bounce. Message thread: AsyncUpdater mirrors values into
    APVTS with begin/endChangeGesture + UndoManager, Timer closes gestures.
*/
class MidiCcRouter final : private juce::AsyncUpdater, private juce::Timer
{
public:
    explicit MidiCcRouter(juce::AudioProcessorValueTreeState& apvts,
                          juce::UndoManager* undoManager = nullptr);
    ~MidiCcRouter() override;

    /** Audio-thread safe: midiChannelChoice 0 = Omni, 1..16 = channel filter. */
    void handleMidiBuffer(const juce::MidiBuffer& midi, int midiChannelChoice) noexcept;

    /** Audio-thread safe, 0 allocations: applies smoothed CC values in the same
        block before engine processing. Runs even when message thread is idle. */
    void applyAudioTargets(ParameterSnapshot& snapshot, int numSamples, double sampleRate) noexcept;

    // Message-thread control / UI API.
    void startLearn(int paramIndex) noexcept;
    void cancelLearn() noexcept { learnTargetParam_.store(-1, std::memory_order_release); }
    void clearMappingForParam(int paramIndex) noexcept;
    void clearAllMappings() noexcept;
    void setMapping(int cc, int paramIndex) noexcept; // message-thread helper / tests
    int learnTarget() const noexcept { return learnTargetParam_.load(std::memory_order_acquire); }
    int mappedCcForParam(int paramIndex) const noexcept;
    int paramForCc(int cc) const noexcept;
    int mappingCount() const noexcept;
    int takePendingLearnedCc() noexcept
    {
        return static_cast<int>(pendingLearnedCc_.exchange(-1, std::memory_order_acq_rel));
    }
    uint32_t learnEventCounter() const noexcept
    {
        return learnEventCounter_.load(std::memory_order_acquire);
    }

    // Global per-instance persistence (never overwritten by preset loading).
    juce::String encodeMapping() const;
    void decodeMapping(const juce::String& text);

    void setActivityCallback(std::function<void()> cb) { activityCallback_ = std::move(cb); }
    void flushPendingForTest() noexcept
    {
        cancelPendingUpdate();
        handleAsyncUpdate();
    }
    long long asyncTriggerCountForTest() const noexcept
    {
        return asyncTriggerCount_.load(std::memory_order_relaxed);
    }
    bool gestureActiveForTest(int paramIndex) const noexcept
    {
        return paramIndex >= 0 && paramIndex < static_cast<int>(kParamCount)
                   ? gestureActive_[static_cast<std::size_t>(paramIndex)] : false;
    }
    bool gestureTimerRunningForTest() const noexcept { return isTimerRunning(); }
    long long gestureBeginCountForTest() const noexcept
    {
        return gestureBeginCount_.load(std::memory_order_relaxed);
    }
    long long gestureEndCountForTest() const noexcept
    {
        return gestureEndCount_.load(std::memory_order_relaxed);
    }
    static long long totalGestureEndEventsForTest() noexcept
    {
        return totalGestureEndEvents_.load(std::memory_order_relaxed);
    }

private:
    void handleAsyncUpdate() override;
    void timerCallback() override;

    juce::AudioProcessorValueTreeState& apvts_;
    juce::UndoManager* undoManager_ = nullptr;
    std::array<juce::RangedAudioParameter*, kParamCount> params_ {};
    std::array<juce::NormalisableRange<float>, kParamCount> ranges_ {};
    std::array<ParamType, kParamCount> types_ {};
    std::array<std::atomic<int8_t>, 128> ccToParam_ {};
    std::atomic<int8_t> learnTargetParam_ { -1 };
    std::atomic<int8_t> pendingLearnedCc_ { -1 };
    std::array<std::atomic<float>, kParamCount> pendingNorm_ {};
    std::atomic<uint64_t> dirtyMask_ { 0 };
    std::atomic<uint32_t> learnEventCounter_ { 0 };
    std::atomic<long long> asyncTriggerCount_ { 0 };

    // Audio-path lock-free target/smoothing state (no allocations/locks).
    std::array<std::atomic<float>, kParamCount> audioTargetNorm_ {};
    std::array<std::atomic<uint32_t>, kParamCount> ccSeq_ {};
    std::array<std::atomic<uint32_t>, kParamCount> syncedSeq_ {};
    std::array<float, kParamCount> audioCurActual_ {};
    std::array<uint8_t, kParamCount> audioHaveCur_ {};

    // Message-thread gesture state (only touched on message thread).
    std::array<bool, kParamCount> gestureActive_ {};
    std::array<double, kParamCount> lastCcMs_ {};
    std::atomic<long long> gestureBeginCount_ { 0 };
    std::atomic<long long> gestureEndCount_ { 0 };
    inline static std::atomic<long long> totalGestureEndEvents_ { 0 };
    std::function<void()> activityCallback_;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MidiCcRouter)
};
} // namespace vespera
