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

/** Lightweight dirty-rect audit for the headless perf bench. */
struct UiDirtyAudit
{
    std::array<juce::Rectangle<int>, 4> rects {};
    int count = 0;

    void clear() noexcept { count = 0; }
    void add(juce::Rectangle<int> r) noexcept
    {
        if (r.isEmpty())
            return;
        for (int i = 0; i < count; ++i)
            if (rects[static_cast<size_t>(i)].contains(r))
                return;
        if (count < static_cast<int>(rects.size()))
            rects[static_cast<size_t>(count++)] = r;
    }
    int area() const noexcept
    {
        if (count == 0)
            return 0;
        std::array<int, 8> xs {}, ys {};
        int nx = 0, ny = 0;
        for (int i = 0; i < count; ++i)
        {
            const auto r = rects[static_cast<size_t>(i)];
            xs[static_cast<size_t>(nx++)] = r.getX();
            xs[static_cast<size_t>(nx++)] = r.getRight();
            ys[static_cast<size_t>(ny++)] = r.getY();
            ys[static_cast<size_t>(ny++)] = r.getBottom();
        }
        long long total = 0;
        for (int xi = 0; xi + 1 < nx; ++xi)
            for (int yi = 0; yi + 1 < ny; ++yi)
            {
                const int x0 = xs[static_cast<size_t>(xi)], x1 = xs[static_cast<size_t>(xi + 1)];
                const int y0 = ys[static_cast<size_t>(yi)], y1 = ys[static_cast<size_t>(yi + 1)];
                if (x1 <= x0 || y1 <= y0)
                    continue;
                bool covered = false;
                for (int i = 0; i < count && ! covered; ++i)
                    covered = rects[static_cast<size_t>(i)].contains(x0, y0)
                              && rects[static_cast<size_t>(i)].contains(x1 - 1, y1 - 1);
                if (covered)
                    total += static_cast<long long>(x1 - x0) * static_cast<long long>(y1 - y0);
            }
        return static_cast<int>(total);
    }
};

class ConsoleBackground final : public juce::Component
{
public:
    ConsoleBackground(SpriteMipCache& cache, const UiLayout& layout);
    void paint(juce::Graphics& g) override;

private:
    SpriteMipCache& cache_;
    const UiLayout& layout_;
};

class PedalFaceplate final : public juce::Component
{
public:
    PedalFaceplate(SpriteMipCache& cache, const UiLayout& layout);
    void paint(juce::Graphics& g) override;

    void setStagePosition(float stagePos) noexcept { stagePos_ = stagePos; }
    float stagePosition() const noexcept { return stagePos_; }
    void setReactive(bool reactive) noexcept { reactive_ = reactive; }
    void repaintTracked(juce::Rectangle<int> area);
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }

private:
    SpriteMipCache& cache_;
    const UiLayout& layout_;
    UiDirtyAudit lastDirty_;
    juce::Image frameCache_;
    float cachePos_ = -1.0f;
    float stagePos_ = 0.0f;
    bool reactive_ = true;
};

class LedSegmentMeter final : public juce::Component
{
public:
    LedSegmentMeter(const UiLayout& layout, bool isOutput);
    void paint(juce::Graphics& g) override;

    void updateLevels(float dbL, float dbR, float dtSeconds);
    bool updateLevelsAndDirty(float dbL, float dbR, float dtSeconds);
    void repaintLastDirty();
    void setSnapshotLevels(float dbL, float dbR);
    bool isSettled() const noexcept;
    void reset();
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }

private:
    const UiLayout& layout_;
    UiDirtyAudit lastDirty_;
    bool isOutput_;
    std::array<float, 2> levelDb_ { -160.0f, -160.0f };
    std::array<float, 2> peakDb_ { -160.0f, -160.0f };
    std::array<float, 2> peakHoldSec_ { 0.0f, 0.0f };
    float lastPaintL_ = -999.0f;
    float lastPaintR_ = -999.0f;
};

class TopConsoleBar final : public juce::Component,
                            public juce::SettableTooltipClient,
                            private juce::Timer
{
public:
    TopConsoleBar(const SpriteMipCache& cache, const UiLayout& layout,
                  VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    juce::String getTooltip() override;

    void setPresetName(const juce::String& name, bool dirty);
    void setUndoRedoState(bool canUndo, bool canRedo);
    void setAbSlot(int slot);
    void setReactive(bool reactive) noexcept { reactive_ = reactive; }

    void startCopyFlash();
    bool isCopyFlashTimerRunningForTest() const noexcept { return isTimerRunning(); }
    float copyFlashForTest() const noexcept { return copyFlash_; }
    void advanceCopyFlashForTest(double deltaMs);
    bool isAboutHoverForTest() const noexcept { return aboutHover_; }

    std::function<void()> onAbout, onPrevious, onNext, onPresetMenu, onSave;
    std::function<void()> onUndo, onRedo, onGear, onToggleAb, onAbCopy, onWake, onEmptyClick;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    juce::Rectangle<int> toPx(juce::Rectangle<float> r) const noexcept;
    juce::Rectangle<int> copyDirtyPx() const noexcept;
    juce::Rectangle<int> aboutDirtyPx() const noexcept;
    void timerCallback() override;
    void updateCopyFlash(double deltaMs);
    bool copyPointContains(juce::Point<float> p) const noexcept;
    bool aboutPointContains(juce::Point<float> p) const noexcept;
    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    juce::String presetName_ = "Init";
    bool dirty_ = false;
    bool canUndo_ = false;
    bool canRedo_ = false;
    int abSlot_ = 0;
    bool reactive_ = true;
    bool copyHover_ = false;
    bool aboutHover_ = false;
    float copyFlash_ = 0.0f;
    double copyFlashElapsedMs_ = 0.0;
    double copyFlashLastMs_ = 0.0;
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
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }
    juce::Rectangle<float> voicingShadowRectForTest() const noexcept;
    bool isVoicingHoverForTest() const noexcept { return voicingHover_; }
    bool isDragging() const noexcept
    {
        return dragKnob_ >= 0 || draggingVoicing_ || pressedFootswitch_ >= 0;
    }
    std::function<void()> onWake;
    std::function<void(int, juce::Component*, juce::Rectangle<int>)> onParamContextMenu;

private:
    void markDirty(juce::Rectangle<int> area);
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    juce::Rectangle<int> knobDirtyPx(int knobIndex, bool withReadout) const noexcept;
    juce::Rectangle<int> voicingDirtyPx() const noexcept;
    juce::Rectangle<float> voicingShadowDest() const noexcept;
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
    UiDirtyAudit lastDirty_;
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
    bool voicingHover_ = false;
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
    std::function<void(int, juce::Component*, juce::Rectangle<int>)> onParamContextMenu;
    void setAdvancedPanelOpen(bool open) noexcept;
    void setMouseBaseForTest(juce::Point<float> p) noexcept { mouseBase_ = p; }
    void setAdvancedPanelOpenForTest(bool open) noexcept { setAdvancedPanelOpen(open); }
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }
    bool isDragging() const noexcept { return dragJack_ >= 0; }

private:
    void markDirty(juce::Rectangle<int> area);
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    juce::Rectangle<int> jackDirtyPx(int jackIndex, bool withReadout) const noexcept;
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
    UiDirtyAudit lastDirty_;
    int hoverJack_ = -1;
    int dragJack_ = -1;
    float dragStartNorm_ = 0.0f;
    float dragStartY_ = 0.0f;
    bool mixLockHover_ = false;
    bool advancedHover_ = false;
    bool advancedPressed_ = false;
    bool advancedPanelOpen_ = false;
    juce::Point<float> mouseBase_ { -1000.0f, -1000.0f };
};

class PresetBrowserPopover final : public juce::Component
{
public:
    PresetBrowserPopover(const UiLayout& layout, VesperaAudioProcessor& processor,
                         PresetManager& presetManager);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    void mouseWheelMove(const juce::MouseEvent& e,
                        const juce::MouseWheelDetails& wheel) override;
    bool keyPressed(const juce::KeyPress& key) override;

    void open();
    void close();
    bool isOpen() const noexcept { return open_; }
    static juce::String categoryLabel(int index);
    static juce::String categoryFilterKey(int index);
    juce::Rectangle<float> cardRect() const noexcept;
    juce::Rectangle<float> listRect() const noexcept;
    juce::Rectangle<float> categoryRect(int index) const noexcept;
    juce::Rectangle<float> rowRect(int visibleRow) const noexcept;
    juce::Rectangle<float> deleteButtonRect(int visibleRow) const noexcept;
    int selectedCategory() const noexcept { return selectedCategory_; }
    void setCategory(int index);
    int visiblePresetIndices(int* out, int maxOut) const noexcept;
    int visibleCount() const noexcept;
    int visiblePresetIndex(int row) const noexcept;
    int userPresetCount() const noexcept;
    int maxScrollRows() const noexcept;
    int scrollRowOffsetForTest() const noexcept { return scrollRow_; }
    bool isDeleteHoverForTest() const noexcept { return hoverDelete_; }
    int hoverRowForTest() const noexcept { return hoverRow_; }
    juce::String categoryLabelForTest(int index) const { return categoryLabel(index); }
    bool presetMatchesForTest(int presetIndex, int categoryIndex) const noexcept
    {
        return presetMatches(presetIndex, categoryIndex);
    }

    std::function<void()> onClose;
    std::function<void(int)> onPresetLoaded;
    std::function<void()> onPresetDeleted;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    bool presetMatches(int presetIndex, int categoryIndex) const noexcept;
    int categoryAt(juce::Point<float> p) const noexcept;
    int rowAt(juce::Point<float> p) const noexcept;
    void updateHover(juce::Point<float> p);
    void drawShadow(juce::Graphics& g, juce::Rectangle<float> r) const;
    void drawCheck(juce::Graphics& g, juce::Point<float> c, float size,
                   juce::Colour colour) const;
    void drawCross(juce::Graphics& g, juce::Rectangle<float> r,
                   juce::Colour colour) const;

    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    PresetManager& presetManager_;
    bool open_ = false;
    int selectedCategory_ = 0;
    int scrollRow_ = 0;
    int hoverCategory_ = -1;
    int hoverRow_ = -1;
    bool hoverDelete_ = false;
};

class SettingsPopover final : public juce::Component
{
public:
    SettingsPopover(const UiLayout& layout, VesperaAudioProcessor& processor,
                    PresetManager& presetManager);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    bool keyPressed(const juce::KeyPress& key) override;

    void open();
    void close();
    bool isOpen() const noexcept { return open_; }
    juce::Rectangle<float> cardRect() const noexcept;
    juce::Rectangle<float> scalePillRect(int index) const noexcept;
    juce::Rectangle<float> toggleRowRect(int index) const noexcept;
    juce::Rectangle<float> actionRowRect(int index) const noexcept;
    bool clearMidiEnabled() const noexcept;
    int mappingCountForTest() const noexcept;
    bool isTooltipsOnForTest() const noexcept;
    bool isReactiveOnForTest() const noexcept;
    bool isShadowsOnForTest() const noexcept;
    bool isMixLockOnForTest() const noexcept;

    std::function<void()> onClose;
    std::function<void(int)> onScaleSelected;
    std::function<void(bool)> onTooltipsChanged;
    std::function<void(bool)> onReactiveChanged;
    std::function<void(bool)> onShadowsChanged;
    std::function<void(bool)> onMixLockChanged;
    std::function<void()> onClearMidi;
    std::function<void()> onOpenUserPresets;
    std::function<void()> onResetInit;
    std::function<void()> onAbout;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    void drawShadow(juce::Graphics& g, juce::Rectangle<float> r) const;
    void drawToggle(juce::Graphics& g, int rowIndex, bool on) const;
    void drawActionRow(juce::Graphics& g, int actionIndex, const juce::String& label,
                       bool enabled, const juce::String& suffix = {}) const;

    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    PresetManager& presetManager_;
    bool open_ = false;
    int hoverScale_ = -1;
    int hoverToggle_ = -1;
    int hoverAction_ = -1;
};

class SavePresetOverlay final : public juce::Component
{
public:
    explicit SavePresetOverlay(const UiLayout& layout);
    void paint(juce::Graphics& g) override;
    void resized() override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    bool keyPressed(const juce::KeyPress& key) override;

    void prepareForShow(const juce::String& defaultName);
    juce::String textForTest() const;
    void setTextForTest(const juce::String& text);
    void triggerSaveForTest() { commitSave(); }
    void triggerCancelForTest() { cancel(); }
    juce::Rectangle<float> cardRectForTest() const noexcept { return cardRect(); }
    juce::Rectangle<float> saveButtonRectForTest() const noexcept { return saveButtonRect(); }
    juce::Rectangle<float> cancelButtonRectForTest() const noexcept { return cancelButtonRect(); }

    std::function<void()> onCancel;
    std::function<void(const juce::String&)> onSave;

private:
    juce::Rectangle<float> cardRect() const noexcept;
    juce::Rectangle<float> editorRect() const noexcept;
    juce::Rectangle<float> cancelButtonRect() const noexcept;
    juce::Rectangle<float> saveButtonRect() const noexcept;
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    void commitSave();
    void cancel();

    const UiLayout& layout_;
    juce::TextEditor editor_;
    bool cancelHover_ = false;
    bool saveHover_ = false;
};

class AboutOverlay final : public juce::Component
{
public:
    AboutOverlay(const UiLayout& layout);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    bool keyPressed(const juce::KeyPress& key) override;
    juce::String textForTest() const;
    std::function<void()> onClose;

private:
    const UiLayout& layout_;
};

void setHaloIntensityScale(float scale);
float haloIntensityScale();
void setBrassHaloIntensityScale(float scale);
float brassHaloIntensityScale();
void drawSoftKnobHalo(juce::Graphics& g, juce::Point<float> center, float spriteRadius,
                      float intensity, float outerRadius, juce::Colour honey,
                      juce::Colour champagne, bool brass = false);
void drawFormattedValue(juce::Graphics& g, const ParamSpec& spec, float value,
                        juce::Rectangle<float> area, juce::Colour colour, float fontHeight);
juce::String formatParamValue(const ParamSpec& spec, float value);
} // namespace vespera
