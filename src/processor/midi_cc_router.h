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
    Audio thread: handleMidiBuffer() only touches atomics (0 allocations / locks /
    juce::String / setValueNotifyingHost).  Message thread: AsyncUpdater applies
    pending normalized values to APVTS and invokes the UI activity callback.
*/
class MidiCcRouter final : private juce::AsyncUpdater
{
public:
    explicit MidiCcRouter(juce::AudioProcessorValueTreeState& apvts);
    ~MidiCcRouter() override;

    /** Audio-thread safe: midiChannelChoice 0 = Omni, 1..16 = channel filter. */
    void handleMidiBuffer(const juce::MidiBuffer& midi, int midiChannelChoice) noexcept;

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

private:
    void handleAsyncUpdate() override;

    juce::AudioProcessorValueTreeState& apvts_;
    std::array<juce::RangedAudioParameter*, kParamCount> params_ {};
    std::array<std::atomic<int8_t>, 128> ccToParam_ {};
    std::atomic<int8_t> learnTargetParam_ { -1 };
    std::atomic<int8_t> pendingLearnedCc_ { -1 };
    std::array<std::atomic<float>, kParamCount> pendingNorm_ {};
    std::atomic<uint64_t> dirtyMask_ { 0 };
    std::atomic<uint32_t> learnEventCounter_ { 0 };
    std::atomic<long long> asyncTriggerCount_ { 0 };
    std::function<void()> activityCallback_;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(MidiCcRouter)
};
} // namespace vespera
