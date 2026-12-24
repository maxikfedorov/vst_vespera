#pragma once

#include <juce_audio_processors/juce_audio_processors.h>

#include "parameter_registry.h"
#include "preset_manager.h"
#include "sprite_mip_cache.h"
#include "ui_layout.h"

#include <array>
#include <functional>

namespace vespera
{
class VesperaAudioProcessor;

class ConsoleBackground final : public juce::Component
{
public:
    ConsoleBackground(const SpriteMipCache& cache, const UiLayout& layout);
    void paint(juce::Graphics& g) override;

private:
    const SpriteMipCache& cache_;
    const UiLayout& layout_;
};

class PedalFaceplate final : public juce::Component
{
public:
    PedalFaceplate(const SpriteMipCache& cache, const UiLayout& layout);
    void paint(juce::Graphics& g) override;

    void setStagePosition(float stagePos) noexcept { stagePos_ = stagePos; }
    float stagePosition() const noexcept { return stagePos_; }
    void setReactive(bool reactive) noexcept { reactive_ = reactive; }

private:
    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    float stagePos_ = 0.0f;
    bool reactive_ = true;
};

class LedSegmentMeter final : public juce::Component
{
public:
    LedSegmentMeter(const UiLayout& layout, bool isOutput);
    void paint(juce::Graphics& g) override;

    void updateLevels(float dbL, float dbR, float dtSeconds);
    void setSnapshotLevels(float dbL, float dbR);
    bool isSettled() const noexcept;
    void reset();

private:
    const UiLayout& layout_;
    bool isOutput_;
    std::array<float, 2> levelDb_ { -160.0f, -160.0f };
    std::array<float, 2> peakDb_ { -160.0f, -160.0f };
    std::array<float, 2> peakHoldSec_ { 0.0f, 0.0f };
    float lastPaintL_ = -999.0f;
    float lastPaintR_ = -999.0f;
};

class TopConsoleBar final : public juce::Component,
                            public juce::SettableTooltipClient
{
public:
    TopConsoleBar(const SpriteMipCache& cache, const UiLayout& layout,
                  VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    juce::String getTooltip() override;

    void setPresetName(const juce::String& name, bool dirty)
    {
        presetName_ = name;
        dirty_ = dirty;
        repaint();
    }
    void setUndoRedoState(bool canUndo, bool canRedo)
    {
        if (canUndo_ != canUndo || canRedo_ != canRedo)
        {
            canUndo_ = canUndo;
            canRedo_ = canRedo;
            repaint();
        }
    }
    void setAbSlot(int slot)
    {
        if (abSlot_ != slot)
        {
            abSlot_ = slot;
            repaint();
        }
    }
    void setReactive(bool reactive) noexcept { reactive_ = reactive; }

    std::function<void()> onAbout, onPrevious, onNext, onPresetMenu, onSave;
    std::function<void()> onUndo, onRedo, onGear, onToggleAb, onWake;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    juce::String presetName_ = "Init";
    bool dirty_ = false;
    bool canUndo_ = false;
    bool canRedo_ = false;
    int abSlot_ = 0;
    bool reactive_ = true;
    juce::Point<float> mouseBase_ { -1000.0f, -1000.0f };
};

class PedalControls final : public juce::Component,
                            public juce::SettableTooltipClient,
                            private juce::Timer
{
public:
    PedalControls(const SpriteMipCache& cache, const UiLayout& layout,
                  juce::AudioProcessorValueTreeState& apvts,
                  VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseDrag(const juce::MouseEvent& e) override;
    void mouseUp(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    void mouseDoubleClick(const juce::MouseEvent& e) override;
    bool hitTest(int x, int y) override;
    juce::String getTooltip() override;

    void setLedBrightness(float chamber, float aether) noexcept
    {
        chamberLed_ = chamber;
        aetherLed_ = aether;
    }
    void setReactive(bool reactive) noexcept { reactive_ = reactive; }
    void syncHarmonyState();
    std::function<void()> onWake;

private:
    void timerCallback() override;
    void startHarmonyTransition(int from, int to);
    int harmonyIndexFromPoint(juce::Point<float> p) const noexcept;
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    bool inKnobHit(int index, juce::Point<float> p) const noexcept;
    bool inHarmonyHit(juce::Point<float> p) const noexcept;
    bool inVoicingHit(juce::Point<float> p) const noexcept;
    bool inFootswitchHit(int index, juce::Point<float> p) const noexcept;
    int knobAt(juce::Point<float> p) const noexcept;
    int footswitchAt(juce::Point<float> p) const noexcept;
    juce::RangedAudioParameter* param(const juce::String& id) const noexcept;
    float normalised(const juce::String& id) const noexcept;
    void setNormalised(const juce::String& id, float norm);
    void beginGesture(const juce::String& id);
    void endGesture(const juce::String& id);
    void cycleChoice(const juce::String& id, int delta);
    void setChoice(const juce::String& id, int choice);
    void drawReadout(juce::Graphics& g, int knobIndex) const;

    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    juce::AudioProcessorValueTreeState& apvts_;
    VesperaAudioProcessor& processor_;
    int hoverKnob_ = -1;
    int dragKnob_ = -1;
    float dragStartNorm_ = 0.0f;
    float dragStartY_ = 0.0f;
    int harmonyIndex_ = 1;
    int harmonyVisualFrom_ = 1;
    int harmonyVisualTo_ = 1;
    float harmonyTransitionT_ = 1.0f;
    bool harmonyTransitioning_ = false;
    bool draggingVoicing_ = false;
    float choiceDragAccum_ = 0.0f;
    int pressedFootswitch_ = -1;
    float chamberLed_ = 0.0f;
    float aetherLed_ = 0.0f;
    bool reactive_ = true;
    juce::Point<float> mouseBase_ { -1000.0f, -1000.0f };
};

class BottomConsoleBar final : public juce::Component,
                               public juce::SettableTooltipClient
{
public:
    BottomConsoleBar(const SpriteMipCache& cache, const UiLayout& layout,
                     juce::AudioProcessorValueTreeState& apvts,
                     VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseDrag(const juce::MouseEvent& e) override;
    void mouseUp(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    void mouseDoubleClick(const juce::MouseEvent& e) override;
    bool hitTest(int x, int y) override;
    juce::String getTooltip() override;

    std::function<void()> onWake;
    std::function<void()> onAdvancedClicked;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    int jackAt(juce::Point<float> p) const noexcept;
    bool inMixLock(juce::Point<float> p) const noexcept;
    bool inAdvanced(juce::Point<float> p) const noexcept;
    juce::RangedAudioParameter* param(const juce::String& id) const noexcept;
    float normalised(const juce::String& id) const noexcept;
    void setNormalised(const juce::String& id, float norm);
    void beginGesture(const juce::String& id);
    void endGesture(const juce::String& id);
    void drawReadout(juce::Graphics& g, int jackIndex) const;

    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    juce::AudioProcessorValueTreeState& apvts_;
    VesperaAudioProcessor& processor_;
    int hoverJack_ = -1;
    int dragJack_ = -1;
    float dragStartNorm_ = 0.0f;
    float dragStartY_ = 0.0f;
    bool mixLockHover_ = false;
    bool advancedHover_ = false;
    bool advancedPressed_ = false;
    juce::Point<float> mouseBase_ { -1000.0f, -1000.0f };
};

class AboutOverlay final : public juce::Component
{
public:
    AboutOverlay(const UiLayout& layout);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    bool keyPressed(const juce::KeyPress& key) override;
    std::function<void()> onClose;

private:
    const UiLayout& layout_;
};

void drawFormattedValue(juce::Graphics& g, const ParamSpec& spec, float value,
                        juce::Rectangle<float> area, juce::Colour colour, float fontHeight);
juce::String formatParamValue(const ParamSpec& spec, float value);
} // namespace vespera
