#include "plugin_processor.h"

#include "parameter_layout.h"
#include "plugin_editor.h"

#include <algorithm>

namespace vespera
{
namespace
{
juce::String encodeValues(const std::array<float, 48>& values)
{
    juce::String out;
    for (size_t i = 0; i < values.size(); ++i)
    {
        if (i > 0)
            out << ",";
        out << juce::String(values[i], 6);
    }
    return out;
}

std::array<float, 48> decodeValues(const juce::String& text)
{
    std::array<float, 48> values {};
    const auto tokens = juce::StringArray::fromTokens(text, ",", "");
    for (int i = 0; i < juce::jmin(48, tokens.size()); ++i)
        values[static_cast<size_t>(i)] = tokens[i].getFloatValue();
    return values;
}
} // namespace

VesperaAudioProcessor::VesperaAudioProcessor()
    : juce::AudioProcessor(BusesProperties()
                               .withInput("Input", juce::AudioChannelSet::stereo(), true)
                               .withOutput("Output", juce::AudioChannelSet::stereo(), true))
    , apvts_(*this, &undoManager_, "VESPERA", createParameterLayout())
    , midiRouter_(apvts_)
{
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        rawParameters_[i] = apvts_.getRawParameterValue(kParamSpecs[i].id);
        apvts_.addParameterListener(kParamSpecs[i].id, this);
    }
    midiRouter_.setActivityCallback([this]
    {
        if (uiWakeCallback_)
            uiWakeCallback_();
    });
}

VesperaAudioProcessor::~VesperaAudioProcessor()
{
    cancelPendingUpdate();
    for (std::size_t i = 0; i < kParamCount; ++i)
        apvts_.removeParameterListener(kParamSpecs[i].id, this);
}

void VesperaAudioProcessor::parameterChanged(const juce::String&, float)
{
    presetDirty_ = true;
}

void VesperaAudioProcessor::handleAsyncUpdate()
{
    if (uiWakeCallback_)
        uiWakeCallback_();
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

    if (! midiMessages.isEmpty())
    {
        const int midiChannel = static_cast<int>(snapshot_.values[12] + 0.5f);
        midiRouter_.handleMidiBuffer(midiMessages, midiChannel);
    }

    const int numSamples = buffer.getNumSamples();
    const int channels = std::min({totalIn, totalOut, buffer.getNumChannels(), 2});
    if (channels <= 0 || numSamples <= 0)
        return;

    engine_.process(buffer.getArrayOfReadPointers(), buffer.getArrayOfWritePointers(), channels, numSamples,
                    snapshot_);

    // Wake the idle GUI timer (edge-triggered, coalesced by AsyncUpdater).
    if (! uiTimerActive_.load(std::memory_order_relaxed)
        && (engine_.inputPeakDb() > -96.0f || engine_.outputPeakDb() > -96.0f))
        triggerAsyncUpdate();
}

juce::AudioProcessorEditor* VesperaAudioProcessor::createEditor()
{
    return new VesperaAudioProcessorEditor(*this);
}

void VesperaAudioProcessor::getStateInformation(juce::MemoryBlock& destData)
{
    auto state = apvts_.copyState();
    if (state.isValid())
    {
        state.setProperty("uiScale", uiScalePercent_, nullptr);
        state.setProperty("tooltips", tooltipsEnabled_, nullptr);
        state.setProperty("reactiveArtwork", reactiveArtwork_, nullptr);
        state.setProperty("mixLocked", mixLocked_, nullptr);
        state.setProperty("activeAbSlot", activeAbSlot_, nullptr);
        state.setProperty("currentPreset", currentPresetName_, nullptr);
        state.setProperty("presetDirty", presetDirty_, nullptr);
        state.setProperty("abSlotAValid", abSlotAValid_, nullptr);
        state.setProperty("abSlotBValid", abSlotBValid_, nullptr);
        state.setProperty("abSlotA", encodeValues(abSlotA_), nullptr);
        state.setProperty("abSlotB", encodeValues(abSlotB_), nullptr);
        state.setProperty("MIDI_CC_MAP", midiRouter_.encodeMapping(), nullptr);
        if (auto xml = state.createXml())
            copyXmlToBinary(*xml, destData);
    }
}

void VesperaAudioProcessor::setStateInformation(const void* data, int sizeInBytes)
{
    if (auto xml = getXmlFromBinary(data, sizeInBytes))
    {
        auto root = juce::ValueTree::fromXml(*xml);
        if (root.isValid())
        {
            uiScalePercent_ = static_cast<int>(root.getProperty("uiScale", 100));
            tooltipsEnabled_ = static_cast<bool>(root.getProperty("tooltips", true));
            reactiveArtwork_ = static_cast<bool>(root.getProperty("reactiveArtwork", true));
            mixLocked_ = static_cast<bool>(root.getProperty("mixLocked", false));
            activeAbSlot_ = static_cast<int>(root.getProperty("activeAbSlot", 0)) == 1 ? 1 : 0;
            currentPresetName_ = root.getProperty("currentPreset", "Init").toString();
            presetDirty_ = static_cast<bool>(root.getProperty("presetDirty", false));
            abSlotAValid_ = static_cast<bool>(root.getProperty("abSlotAValid", false));
            abSlotBValid_ = static_cast<bool>(root.getProperty("abSlotBValid", false));
            abSlotA_ = decodeValues(root.getProperty("abSlotA", "").toString());
            abSlotB_ = decodeValues(root.getProperty("abSlotB", "").toString());
            midiRouter_.decodeMapping(root.getProperty("MIDI_CC_MAP", "").toString());
            apvts_.replaceState(root);
        }
    }
}

} // namespace vespera

juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter()
{
    return new vespera::VesperaAudioProcessor();
}
