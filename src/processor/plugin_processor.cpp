#include "plugin_processor.h"

#include "parameter_layout.h"
#include "plugin_editor.h"

#include <algorithm>

namespace vespera
{
VesperaAudioProcessor::VesperaAudioProcessor()
    : juce::AudioProcessor(BusesProperties()
                               .withInput("Input", juce::AudioChannelSet::stereo(), true)
                               .withOutput("Output", juce::AudioChannelSet::stereo(), true))
    , apvts_(*this, nullptr, "VESPERA", createParameterLayout())
{
    for (std::size_t i = 0; i < kParamCount; ++i)
        rawParameters_[i] = apvts_.getRawParameterValue(kParamSpecs[i].id);
}

void VesperaAudioProcessor::prepareToPlay(double sampleRate, int samplesPerBlock)
{
    const int channels = std::clamp(getTotalNumOutputChannels(), 1, 2);
    engine_.prepare(sampleRate, samplesPerBlock, channels);
    setLatencySamples(0);
}

void VesperaAudioProcessor::releaseResources() {}

bool VesperaAudioProcessor::isBusesLayoutSupported(const BusesLayout& layouts) const
{
    const auto in = layouts.getMainInputChannelSet();
    const auto out = layouts.getMainOutputChannelSet();
    if (in != out)
        return false;
    return out == juce::AudioChannelSet::mono() || out == juce::AudioChannelSet::stereo();
}

void VesperaAudioProcessor::processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer& midiMessages)
{
    juce::ignoreUnused(midiMessages);
    juce::ScopedNoDenormals noDenormals;

    const int totalIn = getTotalNumInputChannels();
    const int totalOut = getTotalNumOutputChannels();
    for (int ch = totalIn; ch < totalOut; ++ch)
        buffer.clear(ch, 0, buffer.getNumSamples());

    // Snapshot is captured exactly once per block (no Strings, no allocations).
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        if (rawParameters_[i] != nullptr)
            snapshot_.values[i] = rawParameters_[i]->load(std::memory_order_relaxed);
    }

    const int numSamples = buffer.getNumSamples();
    const int channels = std::min({totalIn, totalOut, buffer.getNumChannels(), 2});
    if (channels <= 0 || numSamples <= 0)
        return;

    engine_.process(buffer.getArrayOfReadPointers(), buffer.getArrayOfWritePointers(), channels, numSamples,
                    snapshot_);
}

juce::AudioProcessorEditor* VesperaAudioProcessor::createEditor()
{
    return new VesperaAudioProcessorEditor(*this);
}

void VesperaAudioProcessor::getStateInformation(juce::MemoryBlock& destData)
{
    auto state = apvts_.copyState();
    if (state.isValid())
        if (auto xml = state.createXml())
            copyXmlToBinary(*xml, destData);
}

void VesperaAudioProcessor::setStateInformation(const void* data, int sizeInBytes)
{
    if (auto xml = getXmlFromBinary(data, sizeInBytes))
    {
        auto root = juce::ValueTree::fromXml(*xml);
        if (root.isValid())
            apvts_.replaceState(root);
    }
}

} // namespace vespera

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new vespera::VesperaAudioProcessor();
}
