#include "midi_cc_router.h"

#include <cmath>

namespace vespera
{
MidiCcRouter::MidiCcRouter(juce::AudioProcessorValueTreeState& apvts)
    : apvts_(apvts)
{
    for (auto& slot : ccToParam_)
        slot.store(-1, std::memory_order_relaxed);
    for (auto& slot : pendingNorm_)
        slot.store(0.0f, std::memory_order_relaxed);
    for (std::size_t i = 0; i < kParamCount; ++i)
        params_[i] = apvts_.getParameter(kParamSpecs[i].id);
}

MidiCcRouter::~MidiCcRouter()
{
    cancelPendingUpdate();
}

void MidiCcRouter::handleMidiBuffer(const juce::MidiBuffer& midi, int midiChannelChoice) noexcept
{
    if (midi.isEmpty())
        return;
    bool posted = false;
    for (const auto meta : midi)
    {
        if (meta.numBytes < 3 || meta.data == nullptr)
            continue;
        const uint8_t status = meta.data[0];
        if ((status & 0xF0u) != 0xB0u) // Control Change only
            continue;
        const int channel = static_cast<int>(status & 0x0Fu) + 1;
        if (midiChannelChoice > 0 && channel != midiChannelChoice)
            continue;
        const int cc = static_cast<int>(meta.data[1] & 0x7Fu);
        const int value = static_cast<int>(meta.data[2] & 0x7Fu);

        const int target = static_cast<int>(learnTargetParam_.load(std::memory_order_acquire));
        if (target >= 0 && target < static_cast<int>(kParamCount))
        {
            ccToParam_[static_cast<std::size_t>(cc)].store(static_cast<int8_t>(target),
                                                           std::memory_order_release);
            learnTargetParam_.store(-1, std::memory_order_release);
            pendingLearnedCc_.store(static_cast<int8_t>(cc), std::memory_order_release);
            learnEventCounter_.fetch_add(1, std::memory_order_release);
            if (! posted)
            {
                triggerAsyncUpdate();
                asyncTriggerCount_.fetch_add(1, std::memory_order_relaxed);
                posted = true;
            }
            continue;
        }

        const int mapped = static_cast<int>(ccToParam_[static_cast<std::size_t>(cc)].load(
            std::memory_order_acquire));
        if (mapped >= 0 && mapped < static_cast<int>(kParamCount))
        {
            const float norm = static_cast<float>(value) / 127.0f;
            pendingNorm_[static_cast<std::size_t>(mapped)].store(norm, std::memory_order_relaxed);
            dirtyMask_.fetch_or(1ull << mapped, std::memory_order_release);
            if (! posted)
            {
                triggerAsyncUpdate();
                asyncTriggerCount_.fetch_add(1, std::memory_order_relaxed);
                posted = true;
            }
        }
    }
}

void MidiCcRouter::handleAsyncUpdate()
{
    const uint64_t mask = dirtyMask_.exchange(0, std::memory_order_acq_rel);
    if (mask != 0)
    {
        for (int i = 0; i < static_cast<int>(kParamCount); ++i)
        {
            if ((mask & (1ull << i)) == 0)
                continue;
            auto* p = params_[static_cast<std::size_t>(i)];
            if (p == nullptr)
                continue;
            const float norm = juce::jlimit(0.0f, 1.0f,
                pendingNorm_[static_cast<std::size_t>(i)].load(std::memory_order_relaxed));
            p->setValueNotifyingHost(norm);
        }
    }
    if (activityCallback_)
        activityCallback_();
}

void MidiCcRouter::startLearn(int paramIndex) noexcept
{
    if (paramIndex < 0 || paramIndex >= static_cast<int>(kParamCount))
    {
        cancelLearn();
        return;
    }
    pendingLearnedCc_.store(-1, std::memory_order_release);
    learnTargetParam_.store(static_cast<int8_t>(paramIndex), std::memory_order_release);
}

void MidiCcRouter::clearMappingForParam(int paramIndex) noexcept
{
    for (auto& slot : ccToParam_)
    {
        if (static_cast<int>(slot.load(std::memory_order_acquire)) == paramIndex)
            slot.store(-1, std::memory_order_release);
    }
}

void MidiCcRouter::clearAllMappings() noexcept
{
    for (auto& slot : ccToParam_)
        slot.store(-1, std::memory_order_release);
    learnTargetParam_.store(-1, std::memory_order_release);
    pendingLearnedCc_.store(-1, std::memory_order_release);
}

void MidiCcRouter::setMapping(int cc, int paramIndex) noexcept
{
    if (cc < 0 || cc > 127)
        return;
    if (paramIndex < 0 || paramIndex >= static_cast<int>(kParamCount))
        ccToParam_[static_cast<std::size_t>(cc)].store(-1, std::memory_order_release);
    else
        ccToParam_[static_cast<std::size_t>(cc)].store(static_cast<int8_t>(paramIndex),
                                                       std::memory_order_release);
}

int MidiCcRouter::mappedCcForParam(int paramIndex) const noexcept
{
    for (int cc = 0; cc < 128; ++cc)
        if (static_cast<int>(ccToParam_[static_cast<std::size_t>(cc)].load(
                std::memory_order_acquire)) == paramIndex)
            return cc;
    return -1;
}

int MidiCcRouter::paramForCc(int cc) const noexcept
{
    if (cc < 0 || cc > 127)
        return -1;
    return static_cast<int>(ccToParam_[static_cast<std::size_t>(cc)].load(
        std::memory_order_acquire));
}

int MidiCcRouter::mappingCount() const noexcept
{
    int n = 0;
    for (const auto& slot : ccToParam_)
        if (static_cast<int>(slot.load(std::memory_order_acquire)) >= 0)
            ++n;
    return n;
}

juce::String MidiCcRouter::encodeMapping() const
{
    juce::String out;
    for (int cc = 0; cc < 128; ++cc)
    {
        const int p = paramForCc(cc);
        if (p < 0)
            continue;
        if (! out.isEmpty())
            out << ";";
        out << cc << ":" << p;
    }
    return out;
}

void MidiCcRouter::decodeMapping(const juce::String& text)
{
    for (auto& slot : ccToParam_)
        slot.store(-1, std::memory_order_release);
    const auto parts = juce::StringArray::fromTokens(text, ";", "");
    for (const auto& part : parts)
    {
        const int colon = part.indexOfChar(':');
        if (colon <= 0)
            continue;
        const int cc = part.substring(0, colon).getIntValue();
        const int p = part.substring(colon + 1).getIntValue();
        if (cc >= 0 && cc < 128 && p >= 0 && p < static_cast<int>(kParamCount))
            ccToParam_[static_cast<std::size_t>(cc)].store(static_cast<int8_t>(p),
                                                           std::memory_order_release);
    }
}
} // namespace vespera
