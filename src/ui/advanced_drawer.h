#pragma once

#include "ml_harmony_brain.h"
#include "vespera_console_ui.h"

#include <array>
#include <cmath>
#include <functional>

namespace vespera
{
class VesperaAudioProcessor;

/** Formats a parameter value for the Advanced drawer readouts:
    "8.0 s", "65%", "4500 Hz", "-3.0 dB", "1.00x (multiplication glyph)". */
juce::String formatAdvancedValue(const UiAdvancedControl& control, float value);

/** Numeric geometry of a small Choice composite (text stack + groove). */
struct ChoiceGeometryAudit
{
    float centerX = 0.0f;
    float maxLabelW = 0.0f;
    float gap = 0.0f;
    float grooveW = 0.0f;
    float totalW = 0.0f;
    float blockLeft = 0.0f;
    float centroidX = 0.0f;
    float fontPx = 0.0f;
    float rowHeight = 0.0f;
    float beadDiameter = 0.0f;
};

/** Single cell of the Advanced drawer: brass mini-knob (float), recessed
    vertical choice list (choice) or capsule selector (SYS_MIDI_CHANNEL).
*/
class AdvancedControlCell final : public juce::Component,
                                  public juce::SettableTooltipClient
{
public:
    AdvancedControlCell(const SpriteMipCache& cache, const UiLayout& layout,
                        const UiAdvancedControl& control,
                        juce::AudioProcessorValueTreeState& apvts,
                        VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseDrag(const juce::MouseEvent& e) override;
    void mouseUp(const juce::MouseEvent& e) override;
    void mouseDoubleClick(const juce::MouseEvent& e) override;
    void mouseEnter(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    bool hitTest(int x, int y) override;
    juce::String getTooltip() override;

    void refreshValue();
    bool isDragging() const noexcept { return dragging_; }
    const UiAdvancedControl& control() const noexcept { return control_; }
    juce::Rectangle<float> cellCanvasRect() const noexcept;
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }
    ChoiceGeometryAudit choiceGeometryForTest() const;
    std::array<juce::Point<float>, 6> midiArrowVerticesForTest() const;

    std::function<void(int, juce::Component*, juce::Rectangle<int>)> onParamContextMenu;
    std::function<void()> onWake;

private:
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    void markDirtyCell();
    juce::RangedAudioParameter* param() const noexcept;
    float normalised() const noexcept;
    void setNormalised(float norm);
    void beginGesture();
    void endGesture();
    void setChoice(int index);
    void cycleChoice(int delta);
    void resetToDefault();
    void showChannelMenu();
    void drawFloat(juce::Graphics& g) const;
    void drawChoice(juce::Graphics& g) const;
    void drawMidiChannel(juce::Graphics& g) const;
    float choiceMaxLabelWidth() const;
    juce::Rectangle<float> choiceTextRect(float rowHeight) const;
    juce::Rectangle<float> choiceListRect(float rowHeight) const;
    juce::Rectangle<float> choiceGrooveRect(float rowHeight) const;
    int choiceIndexAt(juce::Point<float> p, float rowHeight) const noexcept;

    const SpriteMipCache& cache_;
    const UiLayout& layout_;
    UiAdvancedControl control_;
    juce::AudioProcessorValueTreeState& apvts_;
    VesperaAudioProcessor& processor_;
    UiDirtyAudit lastDirty_;
    bool dragging_ = false;
    bool hover_ = false;
    bool choiceDragging_ = false;
    float dragStartNorm_ = 0.0f;
    float dragStartY_ = 0.0f;
    float lastSeenNorm_ = -2.0f;
};

/** Live 12-note brass astrolabe (tab IV right panel).
    Static frame/title/compass is cached once in a physical-DPI buffer and blitted
    1:1; the live chroma/key/entropy layer renders inside the panel dirty rect with
    no transparency layers.
*/
class ChromaAstrolabe final : public juce::Component
{
public:
    ChromaAstrolabe(const UiLayout& layout, VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    bool hitTest(int, int) override { return false; }

    /** Reads lock-free telemetry; returns true and repaints the panel on change. */
    bool updateAndRepaint(bool idleMode);
    void setTelemetryOverrideForTest(const HarmonyTelemetry& tel, bool enabled);
    void resetTelemetryForTest();
    const HarmonyTelemetry& telemetryForTest() const noexcept { return telemetry_; }
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }
    bool hasStaticCacheForTest() const noexcept { return staticCache_.isValid(); }
    juce::Rectangle<float> cacheCanvasRectForTest() const noexcept;

private:
    juce::Rectangle<float> cacheCanvasRect() const noexcept;
    void ensureStaticCache(juce::Graphics& g, float dpiScale);
    void drawStatic(juce::Graphics& g) const;
    void paintLive(juce::Graphics& g) const;
    juce::Rectangle<int> panelPxRect() const noexcept;

    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    juce::Image staticCache_;
    float cachedDpiScale_ = 0.0f;
    int cachedPhysX_ = 0;
    int cachedPhysY_ = 0;
    int cachedViewW_ = 0;
    int cachedViewH_ = 0;
    HarmonyTelemetry telemetry_ {};
    HarmonyTelemetry processed_ {};
    bool hasProcessed_ = false;
    bool overrideEnabled_ = false;
    HarmonyTelemetry overrideTelemetry_ {};
    UiDirtyAudit lastDirty_;
};

/** Interactive MIDI CC Learn Map (tab V right panel). */
class MidiCcMapPanel final : public juce::Component,
                             public juce::SettableTooltipClient
{
public:
    MidiCcMapPanel(const UiLayout& layout, VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    bool hitTest(int x, int y) override;
    bool refreshFromRouter();
    bool refreshFromRouter(bool forceRepaint);
    int selectedCcForTest() const noexcept { return selectedCc_; }
    int visibleRowsForTest() const;
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }

private:
    struct Row { int cc = -1; int param = -1; };
    int collectRows(Row* rows, int maxRows) const noexcept;
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    void repaintPanel();

    const UiLayout& layout_;
    VesperaAudioProcessor& processor_;
    int selectedCc_ = -1;
    uint64_t lastSignature_ = 0;
    UiDirtyAudit lastDirty_;
};

/** Feathered spotlight dimming the upper console while the Advanced drawer is
    open and highlighting the relevant pedal knobs for the active tab.
*/
class SpotlightOverlay final : public juce::Component
{
public:
    explicit SpotlightOverlay(const UiLayout& layout);
    void paint(juce::Graphics& g) override;
    bool hitTest(int, int) override { return false; }
    void setState(float progress, const juce::StringArray& targets, bool visible);
    float progressForTest() const noexcept { return progress_; }
    const juce::StringArray& targetsForTest() const noexcept { return targets_; }

private:
    const UiLayout& layout_;
    UiDirtyAudit lastDirty_;
    float progress_ = 0.0f;
    juce::StringArray targets_;
    bool stateVisible_ = false;
};

/** Sliding Advanced drawer (y=360..720, 5 tabs, 36 APVTS controls).
    170 ms smoothstep slide uses one physical-DPI snapshot blitted 1:1 with
    drawImageAt; live child cells/panels are enabled after the slide finishes.
*/
class AdvancedDrawer final : public juce::Component,
                            public juce::SettableTooltipClient,
                            private juce::Timer
{
public:
    AdvancedDrawer(const SpriteMipCache& cache, UiLayout& layout,
                   juce::AudioProcessorValueTreeState& apvts,
                   VesperaAudioProcessor& processor);
    void paint(juce::Graphics& g) override;
    void mouseDown(const juce::MouseEvent& e) override;
    void mouseMove(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    bool hitTest(int x, int y) override;
    juce::String getTooltip() override;
    void resized() override;

    bool isOpen() const noexcept { return openTarget_; }
    bool isAnimating() const noexcept { return animating_; }
    float slideProgress() const noexcept { return progress_; }
    int activeTab() const noexcept { return activeTab_; }
    void setActiveTab(int tab);
    void open(bool instant = false);
    void close(bool instant = false);
    void toggle(bool instant = false);
    void openInstantForTest(int tab);
    void closeInstantForTest();
    void beginSlideOpenForTest();
    float advanceSlideForTest(float dtSeconds);
    void refreshValues();
    void refreshMidiPanel();
    bool tickTelemetry(bool idleMode);
    bool tickMidiPanel(bool idleMode);
    bool isDragging() const noexcept;
    void prepareIdleAuditForTest();
    ChromaAstrolabe& astrolabeForTest() noexcept { return astrolabe_; }
    MidiCcMapPanel& midiPanelForTest() noexcept { return midiPanel_; }
    AdvancedControlCell& cellForTest(int index) noexcept
    {
        return *cells_[static_cast<std::size_t>(juce::jlimit(0, 35, index))];
    }
    const UiDirtyAudit& lastDirtyAuditForTest() const noexcept { return lastDirty_; }
    int slideSnapshotBuildCountForTest() const noexcept { return snapshotBuilds_; }
    float prevSlideTopPxForTest() const noexcept { return prevSlideTopPx_; }
    float lastSlideTopPxForTest() const noexcept { return lastSlideTopPx_; }
    juce::Rectangle<float> collapseHitRectForTest() const noexcept;
    juce::Rectangle<float> chevronBoundsForTest() const noexcept;
    juce::Rectangle<float> chevronGlowDirtyRectForTest() const noexcept;
    bool isCollapseHoverForTest() const noexcept { return chevronHoverTarget_; }
    float chevronHoverAlphaForTest() const noexcept { return chevronHoverAlpha_; }
    bool chevronTimerRunningForTest() const noexcept { return isTimerRunning(); }
    void setChevronHoverForTest(bool hover) { setChevronHover(hover); }
    float advanceChevronForTest(float dtSeconds);

    std::function<void(float, const juce::StringArray&, bool)> onSlideState;
    std::function<void(int, juce::Component*, juce::Rectangle<int>)> onParamContextMenu;
    std::function<void()> onWake;

private:
    void timerCallback() override;
    juce::Point<float> toBase(juce::Point<float> p) const noexcept;
    juce::Rectangle<int> canvasToPx(juce::Rectangle<float> r) const noexcept;
    void updateChildVisibility();
    void paintChrome(juce::Graphics& g);
    void drawCollapseButton(juce::Graphics& g);
    void buildSlideSnapshot(float dpiScale);
    void advanceAnimation(float dtSeconds);
    void advanceChevron(float dtSeconds);
    void setChevronHover(bool hover);
    void repaintChevronDirty();
    bool chevronAnimating() const noexcept
    {
        const float target = chevronHoverTarget_ ? 1.0f : 0.0f;
        return std::abs(chevronHoverAlpha_ - target) > 1e-4f;
    }
    float currentTopLogicalView() const noexcept;
    void notifySlideState();
    bool isTabActive(int tab) const noexcept;

    const SpriteMipCache& cache_;
    UiLayout& layout_;
    juce::AudioProcessorValueTreeState& apvts_;
    VesperaAudioProcessor& processor_;
    std::array<std::unique_ptr<AdvancedControlCell>, 36> cells_;
    ChromaAstrolabe astrolabe_;
    MidiCcMapPanel midiPanel_;
    UiDirtyAudit lastDirty_;
    juce::Image slideSnapshot_;
    float snapshotDpiScale_ = 0.0f;
    int snapshotPhysW_ = 0;
    int snapshotPhysH_ = 0;
    int activeTab_ = 0;
    bool openTarget_ = false;
    bool animating_ = false;
    float chevronHoverAlpha_ = 0.0f;
    bool chevronHoverTarget_ = false;
    bool slidingOpen_ = true;
    float progress_ = 0.0f;
    float prevSlideTopPx_ = 720.0f;
    float lastSlideTopPx_ = 720.0f;
    double lastTickMs_ = 0.0;
    int snapshotBuilds_ = 0;
};
} // namespace vespera
