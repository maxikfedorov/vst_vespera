#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "vespera_look_and_feel.h"

namespace vespera
{
class VesperaAudioProcessor;

class VesperaAudioProcessorEditor : public juce::AudioProcessorEditor
{
public:
    explicit VesperaAudioProcessorEditor(VesperaAudioProcessor& processor);
    ~VesperaAudioProcessorEditor() override;

    void paint(juce::Graphics& g) override;
    void resized() override {}

private:
    VesperaLookAndFeel lookAndFeel_;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(VesperaAudioProcessorEditor)
};
} // namespace vespera
