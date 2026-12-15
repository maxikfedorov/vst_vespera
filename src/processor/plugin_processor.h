#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "parameter_registry.h"
#include "vespera_engine.h"

#include <array>
#include <atomic>

namespace vespera
{
class VesperaAudioProcessor : public juce::AudioProcessor
{
public:
    VesperaAudioProcessor();
    ~VesperaAudioProcessor() override = default;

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
    double getTailLengthSeconds() const override { return 0.0; }

    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return {}; }
    void changeProgramName(int, const juce::String&) override {}

    void getStateInformation(juce::MemoryBlock& destData) override;
    void setStateInformation(const void* data, int sizeInBytes) override;

    juce::AudioProcessorValueTreeState& parameters() noexcept { return apvts_; }
    const juce::AudioProcessorValueTreeState& parameters() const noexcept { return apvts_; }

    float snapshotValueForTest(int index) const noexcept
    {
        return (index >= 0 && index < static_cast<int>(kParamCount))
                   ? snapshot_.values[static_cast<std::size_t>(index)] : 0.0f;
    }
    EngineDiagnostics diagnostics() const noexcept { return engine_.diagnostics(); }
    float inputPeakDb() const noexcept { return engine_.inputPeakDb(); }
    float outputPeakDb() const noexcept { return engine_.outputPeakDb(); }

private:
    juce::AudioProcessorValueTreeState apvts_;
    VesperaEngine engine_;
    ParameterSnapshot snapshot_ = makeDefaultSnapshot();
    std::array<std::atomic<float>*, static_cast<std::size_t>(kParamCount)> rawParameters_{};

    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(VesperaAudioProcessor)
};
} // namespace vespera
