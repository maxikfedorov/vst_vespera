#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "midi_cc_router.h"
#include "parameter_registry.h"
#include "vespera_engine.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <functional>
#include <limits>

namespace vespera
{
class VesperaAudioProcessor : public juce::AudioProcessor,
                              private juce::AudioProcessorValueTreeState::Listener,
                              private juce::AsyncUpdater
{
public:
    VesperaAudioProcessor();
    ~VesperaAudioProcessor() override;

    void prepareToPlay(double sampleRate, int samplesPerBlock) override;
    void releaseResources() override;
    bool isBusesLayoutSupported(const BusesLayout& layouts) const override;
    void processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer& midiMessages) override;

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }

    const juce::String getName() const override { return "Vespera"; }
    bool acceptsMidi() const override { return true; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override
    {
        auto raw = [this](Param p) noexcept -> float {
            const auto idx = static_cast<std::size_t>(p);
            const auto* ptr = rawParameters_[idx];
            return ptr != nullptr ? ptr->load(std::memory_order_relaxed)
                                  : kParamSpecs[idx].defaultValue;
        };
        const float harmony = raw(Param::CORE_HARMONY);
        const float strMode = raw(Param::ADV_STR_MODE);
        const float latch = raw(Param::ADV_AETHER_LATCH);
        const float aetherOn = raw(Param::CORE_AETHER_ON);
        const float pedal = raw(Param::CORE_PEDAL);
        // Infinite tails: LOCK harmony, Drone strings, Momentary Freeze.
        if (static_cast<int>(harmony + 0.5f) == 2 ||
            static_cast<int>(strMode + 0.5f) == 2 ||
            (static_cast<int>(latch + 0.5f) == 1 && aetherOn >= 0.5f && pedal > 0.0f))
            return std::numeric_limits<double>::infinity();
        const float stretch = std::clamp(raw(Param::CORE_STRETCH), 0.5f, 12.0f);
        return std::max(2.0, static_cast<double>(stretch) * 1.25);
    }

    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return "Init"; }
    void changeProgramName(int, const juce::String&) override {}

    void getStateInformation(juce::MemoryBlock& destData) override;
    void setStateInformation(const void* data, int sizeInBytes) override;

    juce::AudioProcessorValueTreeState& parameters() noexcept { return apvts_; }
    const juce::AudioProcessorValueTreeState& parameters() const noexcept { return apvts_; }
    juce::UndoManager& undoManager() noexcept { return undoManager_; }
    MidiCcRouter& midiRouter() noexcept { return midiRouter_; }
    const MidiCcRouter& midiRouter() const noexcept { return midiRouter_; }

    float snapshotValueForTest(int index) const noexcept
    {
        return (index >= 0 && index < static_cast<int>(kParamCount))
                   ? snapshot_.values[static_cast<std::size_t>(index)] : 0.0f;
    }
    EngineDiagnostics diagnostics() const noexcept { return engine_.diagnostics(); }
    float inputPeakDb() const noexcept { return engine_.inputPeakDb(); }
    float outputPeakDb() const noexcept { return engine_.outputPeakDb(); }
    float inputPeakLdb() const noexcept { return engine_.inputPeakLdb(); }
    float inputPeakRdb() const noexcept { return engine_.inputPeakRdb(); }
    float outputPeakLdb() const noexcept { return engine_.outputPeakLdb(); }
    float outputPeakRdb() const noexcept { return engine_.outputPeakRdb(); }
    void copyHarmonyTelemetry(HarmonyTelemetry& out) const noexcept
    {
        engine_.copyHarmonyTelemetry(out);
    }

    // Persistent UI / preset state (message thread only).
    int uiScalePercent() const noexcept { return uiScalePercent_; }
    void setUiScalePercent(int percent) noexcept { uiScalePercent_ = percent; }
    bool tooltipsEnabled() const noexcept { return tooltipsEnabled_; }
    void setTooltipsEnabled(bool enabled) noexcept { tooltipsEnabled_ = enabled; }
    bool reactiveArtwork() const noexcept { return reactiveArtwork_; }
    void setReactiveArtwork(bool enabled) noexcept { reactiveArtwork_ = enabled; }
    bool shadowsEnabled() const noexcept { return shadowsEnabled_; }
    void setShadowsEnabled(bool enabled) noexcept { shadowsEnabled_ = enabled; }
    bool mixLocked() const noexcept { return mixLocked_; }
    void setMixLocked(bool locked) noexcept { mixLocked_ = locked; }
    int activeAbSlot() const noexcept { return activeAbSlot_; }
    void setActiveAbSlot(int slot) noexcept { activeAbSlot_ = slot == 1 ? 1 : 0; }
    bool abSlotValid(int slot) const noexcept
    {
        return slot == 0 ? abSlotAValid_ : abSlotBValid_;
    }
    std::array<float, 48> abSlotValues(int slot) const noexcept
    {
        return slot == 0 ? abSlotA_ : abSlotB_;
    }
    void setAbSlotValues(int slot, const std::array<float, 48>& values) noexcept
    {
        if (slot == 0) { abSlotA_ = values; abSlotAValid_ = true; }
        else { abSlotB_ = values; abSlotBValid_ = true; }
    }
    juce::String currentPresetName() const { return currentPresetName_; }
    void setCurrentPreset(const juce::String& name, bool dirty)
    {
        currentPresetName_ = name;
        presetDirty_ = dirty;
    }
    bool presetDirty() const noexcept { return presetDirty_; }
    void setPresetDirty(bool dirty) noexcept { presetDirty_ = dirty; }

    void setUiWakeCallback(std::function<void()> cb) { uiWakeCallback_ = std::move(cb); }
    void setUiTimerActive(bool active) noexcept
    {
        uiTimerActive_.store(active, std::memory_order_relaxed);
    }

private:
    void parameterChanged(const juce::String& parameterID, float newValue) override;
    void handleAsyncUpdate() override;

    juce::UndoManager undoManager_;
    juce::AudioProcessorValueTreeState apvts_;
    MidiCcRouter midiRouter_;
    VesperaEngine engine_;
    ParameterSnapshot snapshot_ = makeDefaultSnapshot();
    std::array<std::atomic<float>*, static_cast<std::size_t>(kParamCount)> rawParameters_{};

    int uiScalePercent_ = 100;
    bool tooltipsEnabled_ = true;
    bool reactiveArtwork_ = true;
    bool shadowsEnabled_ = true;
    bool mixLocked_ = false;
    int activeAbSlot_ = 0;
    bool abSlotAValid_ = false;
    bool abSlotBValid_ = false;
    std::array<float, 48> abSlotA_ {};
    std::array<float, 48> abSlotB_ {};
    juce::String currentPresetName_ = "Init";
    bool presetDirty_ = false;

    std::atomic<bool> uiTimerActive_ { true };
    std::function<void()> uiWakeCallback_;

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(VesperaAudioProcessor)
};
} // namespace vespera
