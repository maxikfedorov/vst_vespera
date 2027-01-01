#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include <array>
#include <vector>

namespace vespera
{
class VesperaAudioProcessor;

struct FactoryPreset
{
    juce::String id;
    juce::String name;
    juce::String category;
    juce::String description;
    std::array<float, 48> values {};
    bool isUser = false;
    juce::File userFile;
};

class PresetManager
{
public:
    PresetManager(VesperaAudioProcessor& processor, juce::AudioProcessorValueTreeState& apvts,
                  juce::UndoManager& undoManager);

    int count() const noexcept { return static_cast<int>(presets_.size()); }
    int factoryCount() const noexcept { return factoryCount_; }
    const FactoryPreset& get(int index) const noexcept;
    int findByName(const juce::String& name) const noexcept;
    int currentIndex() const noexcept;
    const FactoryPreset& current() const noexcept { return get(currentIndex()); }
    bool isDirty() const noexcept;

    void loadPreset(int index);
    void loadPresetByName(const juce::String& name);
    void loadNext();
    void loadPrevious();
    void resetToInit();

    std::array<float, 48> captureCurrentValues() const;
    void applyValues(const std::array<float, 48>& values, const juce::String& undoLabel,
                     bool preserveMixLock);

    int saveUserPreset(const juce::String& requestedName);
    int saveCurrentAsUser();
    juce::String suggestName() const;
    bool deleteUserPreset(int index);
    juce::File userPresetDirectory() const;

    void setParameterValue(int paramIndex, float actualValue);
    float getParameterValue(int paramIndex) const;
    void notifyParameterGesture(int paramIndex, bool begin);

    static juce::String sanitizeFileName(const juce::String& name);

private:
    void loadFactoryPresets();
    void loadUserPresets();

    VesperaAudioProcessor& processor_;
    juce::AudioProcessorValueTreeState& apvts_;
    juce::UndoManager& undoManager_;
    std::vector<FactoryPreset> presets_;
    int factoryCount_ = 0;
};
} // namespace vespera
