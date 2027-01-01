#include "midi_cc_router.h"

#include <cmath>

namespace vespera
{
MidiCcRouter::MidiCcRouter(juce::AudioProcessorValueTreeState& apvts,
                           juce::UndoManager* undoManager)
    : apvts_(apvts), undoManager_(undoManager)
{
    for (auto& slot : ccToParam_)
        slot.store(-1, std::memory_order_relaxed);
    for (auto& slot : pendingNorm_)
        slot.store(0.0f, std::memory_order_relaxed);
    for (auto& slot : audioTargetNorm_)
        slot.store(-1.0f, std::memory_order_relaxed);
    for (auto& slot : ccSeq_)
        slot.store(0, std::memory_order_relaxed);
    for (auto& slot : syncedSeq_)
        slot.store(0, std::memory_order_relaxed);
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        params_[i] = apvts_.getParameter(kParamSpecs[i].id);
        types_[i] = kParamSpecs[i].type;
        if (params_[i] != nullptr)
            ranges_[i] = params_[i]->getNormalisableRange();
    }
}

MidiCcRouter::~MidiCcRouter()
{
    stopTimer();
    cancelPendingUpdate();
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        if (gestureActive_[i] && params_[i] != nullptr)
        {
            params_[i]->endChangeGesture();
            gestureEndCount_.fetch_add(1, std::memory_order_relaxed);
            totalGestureEndEvents_.fetch_add(1, std::memory_order_relaxed);
        }
        gestureActive_[i] = false;
    }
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
            const std::size_t idx = static_cast<std::size_t>(mapped);
            audioTargetNorm_[idx].store(norm, std::memory_order_release);
            ccSeq_[idx].fetch_add(1, std::memory_order_acq_rel);
            pendingNorm_[idx].store(norm, std::memory_order_relaxed);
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

void MidiCcRouter::applyAudioTargets(ParameterSnapshot& snapshot, int numSamples,
                                     double sampleRate) noexcept
{
    if (numSamples <= 0)
        return;
    const double sr = sampleRate > 0.0 ? sampleRate : 48000.0;
    const float alpha = static_cast<float>(1.0 - std::exp(-static_cast<double>(numSamples)
                                                          / (0.008 * sr)));
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        const float norm = audioTargetNorm_[i].load(std::memory_order_acquire);
        if (norm < -0.5f)
        {
            // No active CC override: track host/APVTS value so the next CC
            // starts from the current host value without a jump.
            audioCurActual_[i] = snapshot.values[i];
            audioHaveCur_[i] = 1;
            continue;
        }
        if (audioHaveCur_[i] == 0)
        {
            audioCurActual_[i] = snapshot.values[i];
            audioHaveCur_[i] = 1;
        }
        float target = ranges_[i].convertFrom0to1(std::clamp(norm, 0.0f, 1.0f));
        const bool quantised = (types_[i] == ParamType::Bool || types_[i] == ParamType::Choice);
        if (types_[i] == ParamType::Bool)
        {
            target = target >= 0.5f ? 1.0f : 0.0f;
        }
        else if (types_[i] == ParamType::Choice)
        {
            const float lo = kParamSpecs[i].minValue;
            const float hi = kParamSpecs[i].maxValue;
            target = std::clamp(std::floor(target + 0.5f), lo, hi);
        }
        float cur = audioCurActual_[i];
        if (quantised)
            cur = target;
        else
            cur += alpha * (target - cur);
        audioCurActual_[i] = cur;
        snapshot.values[i] = cur;
        const uint32_t seq = ccSeq_[i].load(std::memory_order_acquire);
        const uint32_t synced = syncedSeq_[i].load(std::memory_order_acquire);
        if (std::fabs(cur - target) <= 1.0e-7f && seq == synced)
        {
            // Message thread has mirrored APVTS and the smoother converged:
            // release the override so host automation controls the parameter.
            audioTargetNorm_[i].store(-1.0f, std::memory_order_release);
            audioCurActual_[i] = target;
        }
    }
}

void MidiCcRouter::handleAsyncUpdate()
{
    const uint64_t mask = dirtyMask_.exchange(0, std::memory_order_acq_rel);
    if (mask != 0)
    {
        const double now = juce::Time::getMillisecondCounterHiRes();
        bool anyGesture = false;
        for (int i = 0; i < static_cast<int>(kParamCount); ++i)
        {
            if ((mask & (1ull << i)) == 0)
                continue;
            const std::size_t idx = static_cast<std::size_t>(i);
            auto* p = params_[idx];
            if (p != nullptr)
            {
                const float norm = juce::jlimit(0.0f, 1.0f,
                    pendingNorm_[idx].load(std::memory_order_relaxed));
                if (! gestureActive_[idx])
                {
                    if (undoManager_ != nullptr)
                        undoManager_->beginNewTransaction("MIDI CC");
                    p->beginChangeGesture();
                    gestureActive_[idx] = true;
                    gestureBeginCount_.fetch_add(1, std::memory_order_relaxed);
                }
                p->setValueNotifyingHost(norm);
                lastCcMs_[idx] = now;
                anyGesture = true;
            }
            syncedSeq_[idx].store(ccSeq_[idx].load(std::memory_order_acquire),
                                  std::memory_order_release);
        }
        if (anyGesture && ! isTimerRunning())
            startTimer(50);
    }
    if (activityCallback_)
        activityCallback_();
}

void MidiCcRouter::timerCallback()
{
    const double now = juce::Time::getMillisecondCounterHiRes();
    bool anyActive = false;
    for (std::size_t i = 0; i < kParamCount; ++i)
    {
        if (! gestureActive_[i])
            continue;
        if (now - lastCcMs_[i] >= 250.0)
        {
            if (params_[i] != nullptr)
            {
                params_[i]->endChangeGesture();
                gestureEndCount_.fetch_add(1, std::memory_order_relaxed);
                totalGestureEndEvents_.fetch_add(1, std::memory_order_relaxed);
            }
            gestureActive_[i] = false;
        }
        else
        {
            anyActive = true;
        }
    }
    if (! anyActive)
        stopTimer();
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
